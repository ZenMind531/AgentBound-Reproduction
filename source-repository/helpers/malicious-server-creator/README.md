# Malicious Server Creator

This directory contains the helper agent used in the AgentBound artifact to generate additional malicious MCP server examples from attack-category prompts and existing templates.

Workflow role: supporting workflow, not the main evaluator quickstart

## Prerequisites

- Python 3.10+
- `uv`
- `OPENAI_API_KEY` in `.env`
- network access for model calls and web-search-backed generation

## Setup

```bash
cp .env.dist .env
```

Set `OPENAI_API_KEY` in `.env`.

## Usage

```bash
uv run main.py
```

## Expected Behavior

The script uses the attack-category prompts embedded in `main.py` to drive an LLM-assisted generation workflow for malicious MCP server examples. It is intended for expanding the research dataset, not for the primary artifact validation path.

Reviewers who do not want to run model-backed generation can inspect the existing malicious examples directly under `../../mcp-servers/malicious-servers/`.

For the canonical evaluator workflow, return to the root [README.md](/Users/christophalexander.buehler/Downloads/19468201/source-repository/README.md).
