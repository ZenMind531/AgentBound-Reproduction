# Sandbox Runtime Permission System

Runtime permissions are the concrete, runtime-bound permissions an executing agent requests from the user (or host) in order to perform specific actions inside the sandbox. Manifests must declare the high-level permission topics (the "manifest permissions"); an executing agent then attaches one or more runtime permission objects at launch. Each runtime permission is validated against the manifest permission list and requires explicit user consent before being applied to the sandbox process.

Key runtime permission types (implementation references: `mcp_sandbox/runtime_permissions.py`):

- File system access (FSAccess)

  - Shape: { path, container_path?, read: bool, write: bool }
  - Validated against: `mcp.ac.filesystem.read` / `mcp.ac.filesystem.write`
  - Use-cases: give the MCP temporary readonly access to a config or dataset; allow writing output/logs to a host directory; mount source code for local development.

- Environment variable (EnvironmentVariable)

  - Shape: { name }
  - Validated against: `mcp.ac.system.env.read` (and `...write` where applicable)
  - Use-cases: inject an API key or feature flag from the host into the sandbox for a single run without baking secrets into the package.

- Network egress (DomainPort / HostPort)
  - Shape: { domain, port } or { host, port }
  - Validated against: `mcp.ac.network.client`
  - Use-cases: allow the MCP to call a specific external API (e.g., telemetry, lookup service), or permit access to a developer-only endpoint. The sandbox collects consented egress entries into an `ALLOWED_EGRESS` runtime value.

Design contract (inputs / outputs / error modes):

- Inputs: an `MCPManifest` declaring a list of manifest `Permission` values; a list of runtime permission objects attached by the executor.
- Outputs: when validated and consented, mapped docker/container args (bind mounts, env vars, ALLOWED_EGRESS) that enable the requested runtime abilities.
- Error modes: validation failure (runtime permission not covered by manifest) raises an `InvalidRuntimePermission` error; user denial prevents that specific runtime permission from being attached.

Typical flow (what happens at runtime):

1. The manifest declares allowed permission topics (see `mcp_manifest.Permission` enum).
2. The executor prepares runtime permission objects that describe precise resources (paths, domains, env names).
3. Each runtime permission is validated against the manifest. Illegal attachments cause a hard error.
4. The executor asks the user for consent for each runtime permission (UI prompt). The user can deny — denied permissions are simply not attached.
5. Consented permissions are translated into sandbox runtime configuration: bind mounts for FSAccess (readonly unless write permission granted), environment variables for EnvironmentVariable, and an `ALLOWED_EGRESS` list for network access.

Implementation notes (where to look in the repo):

- `sandbox/python/src/mcp_sandbox/mcp_manifest.py` — manifest data types and the `Permission` enum.
- `sandbox/python/src/mcp_sandbox/runtime_permissions.py` — runtime permission classes (FSAccess, EnvironmentVariable, DomainPort, HostPort) and consent/validation helpers.
- `sandbox/python/src/mcp_sandbox/sandbox.py` — `SandboxedMCPStdio` enforces validation, prompts for consent, and converts consented runtime permissions into container args (mounts, envs, ALLOWED_EGRESS). It raises `InvalidRuntimePermission` on manifest mismatch.

Edge cases to consider:

- Missing manifest entries: runtime permission objects that describe a capability not present in the manifest will abort execution (validation error).
- User denial: user can deny a specific runtime permission; the agent should handle the absence of that resource gracefully (fail fast or run with reduced capability).
- Secret handling: environment variables copied into the sandbox come from the host environment at runtime; do not log or persist them unnecessarily.
- Mount point conflicts: multiple FS mounts or overlapping paths should be reviewed by the executor to avoid accidental host exposure.

Principle summary

The manifest declares the overarching permission topics. The executor attaches concrete runtime permissions at launch and must validate them against the manifest. The user is prompted and may grant or deny each runtime permission — only consented permissions are applied to the sandboxed MCP server.
