# Manifest Creator Agent

This directory contains the helper tooling used in the AgentBound artifact to generate and validate capability manifests for MCP servers by analyzing their source repositories.

Workflow role: supporting workflow, not the main evaluator quickstart

## Prerequisites

- Python 3.10+
- `uv`
- `git`
- `OPENAI_API_KEY` in `.env`
- network access for cloning external repositories referenced by the input metadata

## Files

- `create_manifest.py`: generate an intermediate or final manifest for one MCP server
- `validate_manifest.py`: validate generated manifests
- `batch_create_manifests.py`: batch driver over listed servers
- `batch_validate_manifest.py`: batch validation driver
- `batch.json`: server metadata used by the batch scripts

## Setup

```bash
cp .env.dist .env
```

Set `OPENAI_API_KEY` in `.env`.

## Usage

Single-server generation:

```bash
uv run create_manifest.py
```

Batch generation:

```bash
uv run batch_create_manifests.py
```

Single/batch validation:

```bash
uv run validate_manifest.py
uv run batch_validate_manifest.py
```

## Expected Outputs

- cloned repositories under `./servers/<server-name>/repository`
- generated results under per-server output directories such as `./servers/<server-name>/manifests`
- logs under `./servers/<server-name>/logs`

This workflow depends on external repositories and OpenAI models. For artifact evaluation it should be treated as supporting material. The shortest evaluator path remains `sandbox-demo-agent/`.

For artifact-wide context, return to the root [README.md](/Users/christophalexander.buehler/Downloads/19468201/source-repository/README.md).
