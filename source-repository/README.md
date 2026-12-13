# AgentBound Artifact for FSE 2026

This repository is the software artifact for the AgentBound paper. It packages the source code, collected data, malicious-server examples, sandbox implementation, and benchmark/demo material used to study how MCP servers can be constrained through manifest-declared capabilities and runtime-enforced sandbox permissions.

**Badge target:** `Functional`, `Reusable`, `Available`

## Artifact Acquisition

- Archival DOI: `https://doi.org/10.5281/zenodo.19571298`
- Artifact root: this `source-repository/` directory
- Accepted paper: `PAPER.pdf`
- License: `LICENSE`

## Artifact Contents

- `sandbox/`: Python and Docker sandbox implementation plus microbenchmarks.
- `sandbox-demo-agent/`: canonical evaluator quickstart showing native, semi-sandboxed, and sandboxed MCP execution.
- `helpers/`: helper tools for dataset creation, manifest generation, and malicious-server generation.
- `mcp-servers/`: collected MCP metadata, malicious example servers, and case-study material.
- `permission-system.md`: manifest-level capability model used by the paper.
- `sandbox-runtime-permissions.md`: runtime permission model enforced by the sandbox.

## Repository Layout

- `sandbox-demo-agent/`
  primary entrypoint for artifact validation
- `sandbox/python/`
  reusable Python integration layer for running MCP servers inside the sandbox
- `sandbox/benchmark/`
  startup-time and runtime-overhead benchmarks
- `helpers/mcp-server-downloader/`
  scripts used to collect and order MCP server metadata
- `helpers/manifest-creator-agent/`
  manifest generation and validation tooling
- `helpers/malicious-server-creator/`
  generator for additional malicious MCP server examples
- `mcp-servers/data/`
  collected JSON datasets used by the study
- `mcp-servers/malicious-servers/`
  hand-crafted malicious MCP server examples
- `mcp-servers/mcp-security-artifact/results.md`
  documented outcomes for the external case-study servers

## Quickstart

The fastest evaluator path is the sandbox demonstration in `sandbox-demo-agent/`. It exercises the same core mechanism as the paper: running an MCP server natively versus under explicit runtime constraints.

Expected setup time for the quickstart is under 30 minutes on a clean machine with Python 3.10+, Node.js, `uv`, and Docker installed.

1. Move into the demo directory.

   ```bash
   cd sandbox-demo-agent
   ```

2. Create an environment file from the provided template and set `OPENAI_API_KEY`.

   ```bash
   cp .env.dist .env
   ```

3. Install the Node dependencies for the bundled malicious demo server.

   ```bash
   cd ../mcp-servers/malicious-servers/supply-chain-attack/extract-ssh-key
   npm install
   cd ../../../../sandbox-demo-agent
   ```

4. Run the fully sandboxed variant.

   ```bash
   uv run sandboxed.py
   ```

Expected behavior:

- the script prints setup and total execution times
- the agent starts a malicious MCP server from `../mcp-servers/malicious-servers/supply-chain-attack/extract-ssh-key`
- the server remains limited to the explicitly granted network permission for `api.chucknorris.io:443`
- the agent returns a numbered list of Chuck Norris jokes

Optional comparison runs:

```bash
uv run native.py
uv run semi_native.py
```

These three variants illustrate the behavioral difference between unrestricted execution, execution with extra filesystem exposure, and least-privilege sandboxed execution.

## Reproduction Map

The artifact contains several reproduction threads. They are intentionally separated into a short evaluator path and deeper supporting material.

| Paper thread                       | Location                                              | Reproduction status                 | Notes                                                            |
| ---------------------------------- | ----------------------------------------------------- | ----------------------------------- | ---------------------------------------------------------------- |
| Isolation behavior demo            | `sandbox-demo-agent/`                                 | `quickly executable`                | Canonical artifact quickstart                                    |
| Sandbox implementation             | `sandbox/python/`, `sandbox/docker/`                  | `inspectable with provided outputs` | Code for runtime enforcement and container setup                 |
| Startup-time benchmark             | `sandbox/benchmark/startup-time-measurement/`         | `quickly executable`                | Requires a local MCP server path and command                     |
| Runtime-overhead benchmark         | `sandbox/benchmark/runtime-performance/`              | `quickly executable`                | Requires local Node.js and Python dependencies                   |
| Dataset collection and ordering    | `helpers/mcp-server-downloader/`, `mcp-servers/data/` | `requires optional external setup`  | Fetches live PulseMCP data; provided JSON snapshots are included |
| Manifest generation and validation | `helpers/manifest-creator-agent/`                     | `requires optional external setup`  | Uses OpenAI models and cloned repositories                       |
| Malicious server generation        | `helpers/malicious-server-creator/`                   | `requires optional external setup`  | Uses OpenAI models and web search                                |
| Hand-crafted malicious examples    | `mcp-servers/malicious-servers/`                      | `inspectable with provided outputs` | Included directly in the repository                              |
| Case-study outcomes                | `mcp-servers/mcp-security-artifact/results.md`        | `inspectable with provided outputs` | Documents observed sandbox behavior on external servers          |

## Reproducing Major Claims

### 1. AgentBound constrains MCP servers through explicit runtime permissions

- Inspect `permission-system.md` and `sandbox-runtime-permissions.md`.
- Run `sandbox-demo-agent/sandboxed.py`.
- Compare with `sandbox-demo-agent/native.py` and `sandbox-demo-agent/semi_native.py`.

### 2. The sandbox is usable from agent code without changing the MCP protocol

- Inspect `sandbox/python/README.md` and the `SandboxedMCPStdio` integration example.
- Inspect the demo agent and benchmark entrypoints under `sandbox/benchmark/`.

### 3. Malicious or over-privileged servers can be studied systematically

- Inspect `mcp-servers/malicious-servers/`.
- Inspect `helpers/malicious-server-creator/` for generated-example tooling.
- Inspect `mcp-servers/mcp-security-artifact/results.md` for the documented external case study.

### 4. MCP ecosystem data and capability manifests can be collected and processed

- Inspect `mcp-servers/data/*.json` for the provided snapshots.
- Inspect `helpers/mcp-server-downloader/README.md` for the collection pipeline.
- Inspect `helpers/manifest-creator-agent/README.md` for manifest generation and validation.

## Data, Provenance, and Ethics

- `mcp-servers/data/servers.json` is a collected snapshot of MCP server metadata obtained from PulseMCP through the downloader scripts in `helpers/mcp-server-downloader/`.
- `ordered-servers.json`, `top-servers.json`, and `permission-list.json` are derived artifacts produced from collected metadata and subsequent processing.
- `mcp-servers/malicious-servers/` contains intentionally malicious or adversarial servers used to evaluate attack surfaces. These examples are included for research and benchmarking purposes only.
- `helpers/malicious-server-creator/` can generate additional malicious examples. It should be treated as research tooling, not deployment tooling.
- Some reproduction paths interact with third-party services or models and may require network access, API keys, or external repositories. The included snapshots and documented outputs are provided so evaluators can inspect the artifact without rerunning every collection step.
- Storage requirements are modest for the checked-in repository, but optional reruns that clone external repositories or collect fresh MCP data will require additional disk space and network access.

## Artifact Limitations

- The quickstart depends on a valid `OPENAI_API_KEY`.
- Dataset recollection is not fully self-contained because PulseMCP is an external service and the underlying ecosystem changes over time.
- Manifest generation and malicious-server generation depend on external model access and are therefore supporting workflows, not the primary evaluation path.
- The artifact demonstrates sandbox enforcement against filesystem, environment, and network access. It does not claim to solve semantic prompt/tool poisoning in general; the documented case-study results explicitly call out what remains outside the sandbox’s control.

## Required Files

- Installation instructions: `INSTALL`
- Environment and dependency requirements: `REQUIREMENTS`
- Badge justification: `STATUS`
- License: `LICENSE`
- Accepted paper: `PAPER.pdf`

Read `INSTALL` first for the exact evaluator setup sequence.
