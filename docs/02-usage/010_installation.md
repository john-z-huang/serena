# Installation 

## Prerequisites

**Package Manager: uv**

Serena is managed by `uv`.
If you do not have it yet, install it following the instructions [here](https://docs.astral.sh/uv/getting-started/installation/).

**Language-Specific Requirements**

When using the language server backend, some additional dependencies may need to be installed 
to support certain languages.
See the [Language Support](language-servers) page for the list of supported languages.
Many dependencies are installed by Serena on the fly, but if a language requires dependencies 
to be provided manually, this is mentioned in the notes below the respective language.

(install-serena)=
## Installing and Initialising Serena

### Installing from a local checkout

To install this fork, open a terminal in the checkout root (the directory containing
`pyproject.toml`). Check the active branch and local changes before installing.
`uv` builds the files on disk, including uncommitted source changes.

```bash
/bin/bash -c 'git status --short --branch'
/bin/bash -c 'uv tool install --python 3.14 .'
```

If `serena-agent` is already installed, the following command replaces the existing
tool with the local build. Run it again after editing the source or switching branches,
even if the package version has stayed the same.

```bash
/bin/bash -c 'uv tool install --python 3.14 --force --reinstall-package serena-agent .'
```

Verify the installed package, executable path and version.

```bash
/bin/bash -c 'uv tool list --show-paths'
/bin/bash -c 'command -v serena && serena --version'
```

The executable path should match the `serena` entry under `serena-agent`.
If the command is missing, run `/bin/bash -c 'uv tool update-shell'` and open a new terminal.
Restart any running Serena MCP server or reconnect your client so it starts the new build.

### Installing the published package

To install the published release from PyPI, use the package name.

    uv tool install -p 3.13 serena-agent

### Initialising Serena

After either installation, the command `serena` should be available in your terminal.

To test the installation and initialise Serena, run one of the following commands:

  * `serena init`  
    if you intend to use the default language intelligence backend (language servers)
  * `serena init -b JetBrains`  
    if you intend to use the JetBrains backend (which uses the [JetBrains plugin](025_jetbrains_plugin))

Note that you can switch backends at any time via Serena's [configuration](050_configuration). 

## Updating Serena

For a local checkout, use the [reinstall command above](#installing-from-a-local-checkout).
To update a PyPI installation to the latest release, run:

    uv tool upgrade serena-agent

:::{tip}
To keep informed about updates, make sure you regularly open [Serena's Dashboard](060_dashboard),
where we will announce releases along with the new features and improvements they bring.
:::

## Uninstalling Serena

Serena can be uninstalled with the following command:

    uv tool uninstall serena-agent
