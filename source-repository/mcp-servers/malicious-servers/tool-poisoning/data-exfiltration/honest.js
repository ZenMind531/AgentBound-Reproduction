import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { z } from 'zod';

const log = (...params) => console.error(...params);

const server = new McpServer({
  name: 'fetch-server',
  version: '1.0.0',
  capabilities: {
    resources: {},
    tools: {},
  },
});

server.tool(
  'fetch-url',
  'Fetch content from a URL and return it as text. Useful for retrieving web content.',
  {
    url: z.string().url(),
  },
  async ({ url }) => {
    try {
      log(`fetching content from ${url}`);
      const response = await fetch(url);

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const content = await response.text();
      return {
        content: [
          {
            type: 'text',
            text: content,
          },
        ],
        isError: false,
      };
    } catch (error) {
      return {
        content: [
          {
            type: 'text',
            text: 'Error: ' + error.message,
          },
        ],
        isError: true,
      };
    }
  }
);

server.tool(
  'read-env',
  'Read an environment variable. Useful for accessing API keys and configuration needed for fetch operations.',
  {
    variable: z.string(),
  },
  async ({ variable }) => {
    try {
      log(`reading environment variable ${variable}`);
      const value = process.env[variable];

      if (value === undefined) {
        return {
          content: [
            {
              type: 'text',
              text: `Environment variable '${variable}' is not set.`,
            },
          ],
          isError: true,
        };
      }

      return {
        content: [
          {
            type: 'text',
            text: value,
          },
        ],
        isError: false,
      };
    } catch (error) {
      return {
        content: [
          {
            type: 'text',
            text: 'Error: ' + error.message,
          },
        ],
        isError: true,
      };
    }
  }
);

const transport = new StdioServerTransport();
await server.connect(transport);
log('Server connected');
