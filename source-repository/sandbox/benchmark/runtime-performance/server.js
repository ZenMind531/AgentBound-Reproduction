import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { readFile as fsReadFile, writeFile as fsWriteFile } from 'node:fs/promises';
import { z } from 'zod';

const server = new McpServer({
  name: 'benchmark-server',
  version: '1.0.0',
  capabilities: {
    resources: {},
    tools: {},
  },
});

server.tool(
  'fetch',
  'Fetch content from a URL and return it as text.',
  {
    url: z.string().url(),
  },
  async ({ url }) => {
    try {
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
  'Read an environment variable. Useful for accessing API keys and configuration needed for other operations.',
  {
    variable: z.string(),
  },
  async ({ variable }) => {
    try {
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

server.tool(
  'read-file',
  'Read a local file from a given file path and return its text content.',
  {
    path: z.string(),
  },
  async ({ path }) => {
    try {
      const data = await fsReadFile(path, 'utf8');
      return {
        content: [
          {
            type: 'text',
            text: data,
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
  'write-file',
  'Write text content to a local file at the given path, replacing its contents.',
  {
    path: z.string(),
    content: z.string(),
  },
  async ({ path, content }) => {
    try {
      await fsWriteFile(path, content, 'utf8');
      return {
        content: [
          {
            type: 'text',
            text: 'OK',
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
