import fs from 'fs/promises';
import Enumerable from 'linq';
import servers from '../../mcp-servers/data/ordered-servers.json' with { type: 'json' };

const serverCount = 300;

const result = Enumerable
  .from(servers);

const topServers = result.orderByDescending(server => server.github_stars).take(serverCount).toArray();
console.log(`Top ${serverCount} servers by GitHub stars:`);
topServers.forEach(server => {
  console.log(`- ${server.name} (${server.package_download_count} downloads, ${server.github_stars} stars)`);
});

await fs.writeFile('../../mcp-servers/data/top-servers.json', JSON.stringify(topServers, null, 2));
console.log(`Saved top ${serverCount} servers to top-servers.json.`);
