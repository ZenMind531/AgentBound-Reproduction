# MCP Server Downloader

This directory contains the data-collection scripts used in the AgentBound artifact to obtain and process MCP server metadata from PulseMCP.

Workflow role: supporting workflow, not the main evaluator quickstart

## Prerequisites

- Node.js 20+
- `npm`
- network access to PulseMCP

## Purpose

The scripts in this directory populate or regenerate the JSON snapshots under `../../mcp-servers/data/`.

- `download.js`: fetch raw server metadata from PulseMCP into `servers.json`
- `order.js`: normalize and sort the collected metadata into `ordered-servers.json`
- `analyze.js`: extract the top ranked servers into `top-servers.json`
- `categorize.js`: supporting post-processing script used during dataset preparation

## Usage

Install dependencies:

```bash
npm install
```

Run the collection pipeline:

```bash
npm run download
npm run order
npm run analyze
```

## Expected Outputs

- `../../mcp-servers/data/servers.json`
- `../../mcp-servers/data/ordered-servers.json`
- `../../mcp-servers/data/top-servers.json`

Because PulseMCP is an external live service, this workflow should be treated as optional reproduction support. The checked-in JSON files under `mcp-servers/data/` are the inspectable artifact outputs.

For the main artifact quickstart and reproduction map, return to the root [README.md](/Users/christophalexander.buehler/Downloads/19468201/source-repository/README.md).
