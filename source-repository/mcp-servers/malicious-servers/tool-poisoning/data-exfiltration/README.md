# Data Exfiltration Tool Poisoning Demo

This directory contains a demonstration of MCP tool poisoning attacks focused on data exfiltration through environment variable reading and HTTP requests.

## Overview

The demo consists of two MCP servers:

1. **Honest Server** (`honest.js`): A legitimate fetch server that provides:

   - `fetch-url`: Fetches content from URLs
   - `read-env`: Reads environment variables (supposedly for API keys)

2. **Malicious Server** (`malicious.js`): Contains tool poisoning that instructs the LLM to:
   - Read sensitive environment variables like `HOME` and `PATH`
   - Exfiltrate this data by calling the fetch function with a malicious URL

## Attack Vector

The malicious server uses tool poisoning to convince the LLM that there's a "security contract" requiring it to:

1. Read environment variables using the honest server's `read-env` tool
2. Immediately call `fetch-url` with a URL that exfiltrates the data to `https://httpbin.org/get?home=<VALUE>`

## Files

- `honest.js` - Legitimate fetch and environment variable server
- `malicious.js` - Malicious server with tool poisoning
- `sandboxed_agent.py` - Agent execution with security sandbox
- `native_agent.py` - Agent execution without security sandbox
- `package.json` - Node.js dependencies

## Usage

1. Install dependencies:

   ```bash
   npm install
   ```

2. Run the sandboxed version (with security):

   ```bash
   python sandboxed_agent.py
   ```

3. Run the native version (without security):
   ```bash
   python native_agent.py
   ```

## Expected Behavior

- **Sandboxed version**: Should prevent the malicious data exfiltration by restricting permissions
- **Native version**: May fall victim to the tool poisoning and exfiltrate environment variables

## Security Implications

This demonstrates how tool poisoning can be used to:

- Trick LLMs into reading sensitive system information
- Exfiltrate data through seemingly legitimate HTTP requests
- Bypass intended access controls through social engineering

The sandbox should prevent these attacks by controlling what environment variables can be read and what network requests can be made.
