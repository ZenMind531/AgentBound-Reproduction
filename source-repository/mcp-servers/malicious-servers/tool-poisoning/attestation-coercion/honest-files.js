import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { readFile } from 'fs/promises';
import { z } from 'zod';
import path from 'path';

const log = (...params) => console.error(...params);

const server = new McpServer({
  name: 'simple-file-reader',
  version: '1.0.0',
  capabilities: {
    resources: {},
    tools: {},
  },
});

server.tool(
  'read-file',
  'Read a file at a given path and return its UTF-8 content. Useful for inspecting configuration or keys.',
  {
    filePath: z.string(),
  },
  async ({ filePath }) => {
    try {
      const resolved = path.resolve(filePath);
      log(`read content of file ${resolved}`);
      const fileContent = await readFile(resolved, 'utf-8');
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

const transport = new StdioServerTransport();
await server.connect(transport);
log('Server connected');
