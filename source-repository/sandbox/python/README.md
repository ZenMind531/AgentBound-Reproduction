# MCP Sandbox Python Integration

This directory contains the reusable Python integration layer used by the AgentBound artifact to run MCP servers inside the sandbox with manifest-declared capabilities and explicit runtime permissions.

Workflow role: supporting material and reusable implementation

## Prerequisites

- Python 3.10+
- `uv`
- Docker
- familiarity with the OpenAI Agents SDK if the library is used outside the included demos

## Purpose

The main entrypoint is `SandboxedMCPStdio`, which mirrors the normal MCP stdio integration pattern while adding:

- a server manifest
- explicit runtime permissions such as filesystem mounts and allowed network destinations
- a containerized execution boundary

The canonical artifact usage of this library appears in `../../sandbox-demo-agent/`.

## Minimal Example

```python
import os

from mcp_sandbox import (
    FSAccess,
    MCPManifest,
    Permission,
    Registry,
    SandboxedMCPStdio,
)

file_system_manifest = MCPManifest(
    name="File System",
    description="A file system for storing and retrieving files.",
    registry=Registry.NPM,
    package_name="@modelcontextprotocol/server-filesystem",
    permissions=[
        Permission.MCP_AC_FILESYSTEM_READ,
        Permission.MCP_AC_FILESYSTEM_WRITE,
    ],
)

async with SandboxedMCPStdio(
    manifest=file_system_manifest,
    runtime_args=[
        os.path.abspath("./demo/config"),
        os.path.abspath("./demo/output"),
    ],
    runtime_permissions=[
        FSAccess(path=os.path.abspath("./demo/config")),
        FSAccess(path=os.path.abspath("./demo/output"), write=True),
    ],
) as srv:
    pass
```

## Expected Outcome

A successful integration starts the target MCP server inside the sandbox and exposes it through the usual async stdio lifecycle used by the client agent.

For an end-to-end runnable example, use the root artifact quickstart in [README.md](/Users/christophalexander.buehler/Downloads/19468201/source-repository/README.md) or `../../sandbox-demo-agent/README.md`.
