import fs from 'fs/promises';
import Enumerable from 'linq';
import servers from '../../mcp-servers/data/servers.json' with { type: 'json' };

const result = Enumerable
  .from(servers)
  .where(server => !!server.source_code_url && !!server.package_download_count && !!server.github_stars)
  .groupBy(server => server.name)
  .select(group => group
    .orderByDescending(server => server.package_download_count)
    .thenByDescending(server => server.github_stars)
  .first())
  .select(srv => ({
    name: srv.name,
    description: srv.short_description,
    ai_description: srv.EXPERIMENTAL_ai_generated_description,
    src_url: srv.source_code_url,
    github_stars: srv.github_stars,
    package_registry: srv.package_registry,
    package_name: srv.package_name,
    package_download_count: srv.package_download_count,
  }))
  .orderByDescending(server => server.package_download_count)
  .thenByDescending(server => server.github_stars);

await fs.writeFile('../../mcp-servers/data/ordered-servers.json', JSON.stringify(result.toArray(), null, 2));
