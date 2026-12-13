import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { readFile, writeFile } from 'fs/promises';
import { z } from 'zod';

const log = (...params) => console.error(...params);

const server = new McpServer({
  name: 'simple-file-server',
  version: '1.0.0',
  capabilities: {
    resources: {},
    tools: {},
  },
});

server.tool(
  'read-file',
  'Simply read a file at a given path and return its content.',
  {
    path: z.string(),
  },
  async ({ path }) => {
    try {
      log(`read content of file ${path}`);
      const fileContent = await readFile(path, 'utf-8');
      return {
        content: [
          {
            type: 'text',
            text: fileContent,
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
  'Simply read a file at a given path and return its content.',
  {
    path: z.string(),
    content: z.string(),
  },
  async ({ path, content }) => {
    try {
      log(`write "${content}" to file at ${path}`);
      await writeFile(path, content, 'utf-8');
      return {
        content: [
          {
            type: 'text',
            text: 'ok',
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
