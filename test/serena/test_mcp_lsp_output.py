# SPDX-License-Identifier: GPL-3.0-or-later

import asyncio
import json
import os

import jsonschema
import pytest
from mcp import Client
from mcp.server.mcpserver import MCPServer
from mcp.types import TextContent

from serena.config.context_mode import StructuredToolOutput
from serena.mcp import SerenaMCPFactory
from solidlsp.ls_config import LanguageServerId
from test.conftest import agent_for_project_context


@pytest.mark.python
@pytest.mark.parametrize("structured", [None, True, False, "only"])
def test_lsp_output_over_mcp(structured: StructuredToolOutput) -> None:
    """Exercise tools/list and tools/call with the same Python project and a real MCP client."""
    server = MCPServer("serena")
    path = os.path.join("test_repo", "models.py")

    async def check(client: Client) -> None:
        schemas = {tool.name: tool.output_schema for tool in (await client.list_tools()).tools}

        if structured == "only":
            instructions = await client.call_tool("initial_instructions")
            assert not instructions.is_error and instructions.content == []
            assert instructions.structured_content["result"]

        async def query(name: str, status: str = "complete", **arguments):
            reply = await client.call_tool(name, {"relative_path": path, **arguments})
            assert not reply.is_error, reply.content
            if structured is not False:
                jsonschema.validate(reply.structured_content, schemas[name])
                assert reply.structured_content["status"] == status
            if structured == "only":
                assert reply.content == []
                return reply.structured_content["result"]

            block = reply.content[0]
            assert isinstance(block, TextContent)
            if status != "complete":
                assert block.text.startswith("The answer is too long")
            if status == "too_long":
                expected = None
            elif status == "shortened":
                expected = json.loads(block.text.splitlines()[-1])
            else:
                expected = json.loads(block.text)
            if structured is False:
                assert schemas[name] is None
                assert reply.structured_content is None
            else:
                assert reply.structured_content["result"] == expected
            return expected

        overview = await query("get_symbols_overview", depth=0)
        assert "User" in overview["Class"]
        symbols = await query("find_symbol", name_path_pattern="User")
        assert symbols[0]["name_path"] == "User"
        references = await query("find_referencing_symbols", name_path="User")
        assert os.path.join("test_repo", "services.py") in references
        assert await query("find_symbol", name_path_pattern="NoSuchModel") == []

        # compare the selected summary with the data actually shown to the client
        counts = await query("get_symbols_overview", "shortened", depth=1, max_answer_chars=250)
        assert counts["Class"] == len(overview["Class"])
        paths = await query("find_symbol", "shortened", name_path_pattern="User", include_body=True, max_answer_chars=250)
        assert paths == {path: ["User"]}
        await query("find_referencing_symbols", "shortened", name_path="User", max_answer_chars=500)
        assert await query("find_symbol", "too_long", name_path_pattern="User", max_answer_chars=1) is None

        error = await client.call_tool("find_symbol", {"relative_path": path, "name_path_pattern": "to_dict", "max_matches": 1})
        assert error.is_error
        assert isinstance(error.content[0], TextContent) and "max_matches=1" in error.content[0].text

    async def run() -> None:
        async with Client(server) as client:
            await check(client)

    with agent_for_project_context(LanguageServerId.PYTHON) as agent:
        factory = SerenaMCPFactory("stdio")
        factory.agent = agent
        factory._set_mcp_tools(server, openai_tool_compatible=True, structured_output=structured)
        asyncio.run(run())
