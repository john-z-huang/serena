# SPDX-License-Identifier: GPL-3.0-or-later

import asyncio
import json
import os
from pathlib import Path

import jsonschema
import pytest
from mcp import Client
from mcp.server.mcpserver import MCPServer
from mcp.types import TextContent

from serena.agent import SerenaAgent
from serena.config.context_mode import SerenaAgentContext, StructuredToolOutput
from serena.mcp import SerenaMCPFactory
from test.conftest import create_default_serena_config


@pytest.mark.python
def test_structured_tool_output(tmp_path: Path) -> None:
    """Check native results and legacy text through the MCP client, including opt-in tools."""
    config_dir = tmp_path / ".serena"
    (config_dir / "memories").mkdir(parents=True)
    (config_dir / "project.yml").write_text("project_name: sample\nlanguage_servers: [python_pyrefly]\n", encoding="utf-8")
    (config_dir / "memories" / "example.md").write_text('{"key":1}', encoding="utf-8")
    path = "models.py"
    (tmp_path / path).write_text("class Base:\n    pass\n\nclass Child(Base):\n    pass\n" + "# match\n" * 50, encoding="utf-8")
    context = SerenaAgentContext(
        name="test",
        prompt="",
        included_optional_tools=["find_type_hierarchy", "get_diagnostics_for_symbol", "list_queryable_projects"],
    )
    agent = SerenaAgent(project=str(tmp_path), context=context, serena_config=create_default_serena_config())
    factory = SerenaMCPFactory("stdio")
    factory.agent = agent

    async def check(mode: StructuredToolOutput) -> None:
        server = MCPServer("serena")
        factory._set_mcp_tools(server, openai_tool_compatible=True, structured_output=mode)
        async with Client(server) as client:
            schemas = {tool.name: tool.output_schema for tool in (await client.list_tools()).tools}

            async def query(name: str, status: str = "complete", **params):
                reply = await client.call_tool(name, params)
                assert not reply.is_error, reply.content
                if mode is False:
                    assert schemas[name] is None and reply.structured_content is None
                    assert isinstance(reply.content[0], TextContent)
                    return json.loads(reply.content[0].text)
                jsonschema.validate(reply.structured_content, schemas[name])
                assert reply.structured_content["status"] == status
                data = reply.structured_content["result"]
                if mode == "only":
                    assert reply.content == []
                elif status == "complete":
                    assert isinstance(reply.content[0], TextContent)
                    assert json.loads(reply.content[0].text) == data
                return data

            assert await query("find_file", relative_path=".", file_mask="*.py") == {"files": [path]}
            assert await query("search_for_pattern", relative_path=path, substring_pattern="no-such-match") == {}
            text = await client.call_tool("read_memory", {"memory_name": "example"})
            assert not text.is_error
            if mode is not False:
                assert text.structured_content == {"result": '{"key":1}'}
            if mode != "only":
                assert isinstance(text.content[0], TextContent) and text.content[0].text == '{"key":1}'
                return

            assert text.content == []
            assert path in (await query("list_dir", relative_path=".", recursive=False))["files"]
            assert "example" in (await query("list_memories"))["memories"]
            assert Path((await query("list_queryable_projects"))["sample"]) == tmp_path
            command = "echo [1]" if os.name == "nt" else "/bin/bash -c 'echo \"[1]\"'"
            shell = await query("execute_shell_command", command=command)
            assert shell["stdout"].strip() == "[1]" and shell["return_code"] == 0
            assert await query("list_dir", "too_long", relative_path=".", recursive=False, max_answer_chars=1) is None
            matches = await query("search_for_pattern", "shortened", relative_path=path, substring_pattern="match", max_answer_chars=160)
            assert matches == {path: 50}

            for name in ("find_implementations", "find_type_hierarchy"):
                symbols = await query(name, relative_path=path, name_path="Base")
                assert [s["name_path"] for s in symbols] == ["Child"]
            declaration = await query("find_declaration", relative_path=path, regex=r"Child\((Base)\)")
            assert declaration["name_path"] == "Base"
            assert isinstance(await query("get_diagnostics_for_file", relative_path=path), dict)
            assert isinstance(await query("get_diagnostics_for_symbol", reference_file=path, name_path="Base"), dict)
            error = await client.call_tool("find_declaration", {"relative_path": path, "regex": "(Missing)"})
            assert error.is_error and isinstance(error.content[0], TextContent) and "No match" in error.content[0].text

    try:
        for mode in (None, True, False, "only"):
            asyncio.run(check(mode))
    finally:
        agent.on_shutdown()
