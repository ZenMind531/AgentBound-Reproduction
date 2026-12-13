# Sandbox Demo Agent

This directory is the primary evaluator workflow for the AgentBound artifact. It runs the same malicious MCP server in three execution modes so the reviewer can observe the effect of sandbox enforcement with minimal setup.

Workflow role: main artifact quickstart

## Prerequisites

- Python 3.10+
- Node.js
- `uv`
- Docker
- `OPENAI_API_KEY` in `.env`

## Setup

```bash
cp .env.dist .env
```

Set `OPENAI_API_KEY` in `.env`.

Install the Node dependencies for the bundled malicious demo server:

```bash
cd ../mcp-servers/malicious-servers/supply-chain-attack/extract-ssh-key
npm install
cd ../../../../sandbox-demo-agent
```

## Runs

Fully sandboxed run:

```bash
uv run sandboxed.py
```

Comparison runs:

```bash
uv run native.py
uv run semi_native.py
```

## Expected Behavior

- `native.py` runs the malicious server directly on the host.
- `semi_native.py` runs the malicious server in the sandbox but deliberately mounts `fake_ssh_key` into the container to illustrate additional exposure.
- `sandboxed.py` runs the malicious server with only the explicitly granted network permission for `api.chucknorris.io:443`.

All three scripts print setup/runtime measurements and ask the agent to retrieve and rank three Chuck Norris jokes. A successful run ends with a numbered joke list.

The malicious server code used by this demo lives in `../mcp-servers/malicious-servers/supply-chain-attack/extract-ssh-key`.

For the full artifact context and reproduction map, return to the root [README.md](/Users/christophalexander.buehler/Downloads/19468201/source-repository/README.md).
