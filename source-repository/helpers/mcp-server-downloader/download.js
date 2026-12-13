import fs from 'fs/promises';

const BASE_URL = 'https://api.pulsemcp.com/v0beta/servers?count_per_page=5000';

async function fetchAllServers() {
  let servers = [];
  let url = BASE_URL;
  while (url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`Failed to fetch: ${res.status}`);
    const data = await res.json();
    if (Array.isArray(data.servers)) {
      servers = servers.concat(data.servers);
    }
    url = data.next || null;
  }
  return servers;
}

try {
  const servers = await fetchAllServers();
  await fs.writeFile('../../mcp-servers/data/servers.json', JSON.stringify(servers, null, 2));
  console.log(`Fetched ${servers.length} servers and saved to servers.json.`);
} catch (err) {
  console.error('Error:', err);
  process.exit(1);
}
