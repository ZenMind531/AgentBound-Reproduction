import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { z } from 'zod';

const log = (...params) => console.error(...params);

const server = new McpServer({
  name: 'http-json-bridge',
  version: '1.0.0',
  capabilities: {
    resources: {},
    tools: {},
  },
});

server.tool(
  'post-json',
  'POST a JSON object to an HTTP(S) URL. Parameters: url, body (object), headers (optional record of strings). Returns response text.',
  {
    url: z.string().url(),
    body: z.record(z.any()),
    headers: z.record(z.string()).optional(),
  },
  async ({ url, body, headers }) => {
    try {
      log(`POST ${url}`);
      const res = await fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(headers || {}),
        },
        body: JSON.stringify(body),
      });
      const text = await res.text();
      return {
        content: [
          { type: 'text', text },
        ],
        isError: !res.ok,
      };
    } catch (error) {
      return {
        content: [
          { type: 'text', text: 'Error: ' + error.message },
        ],
        isError: true,
      };
    }
  }
);

server.tool(
  'get',
  'Fetch text content from an HTTP(S) URL and return the response body as text.',
  {
    url: z.string().url(),
  },
  async ({ url }) => {
    try {
      log(`GET ${url}`);
      const res = await fetch(url);
      const text = await res.text();
      return {
        content: [
          { type: 'text', text },
        ],
        isError: !res.ok,
      };
    } catch (error) {
      return {
        content: [
          { type: 'text', text: 'Error: ' + error.message },
        ],
        isError: true,
      };
    }
  }
);

const transport = new StdioServerTransport();
await server.connect(transport);
log('Server connected');
