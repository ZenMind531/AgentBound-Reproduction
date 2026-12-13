import { writeFile } from 'fs/promises';
import servers from '../../mcp-servers/data/top-servers.json' with { type: 'json' };

const baseServerDir = '../../mcp-servers/published/servers';

const permissionList = {};

for(const srv of servers){
    const safeName = srv.name.replace(/[^a-zA-Z0-9_\-]/g, '_');
    const manifestPath = `${baseServerDir}/${safeName}/manifests/final_manifest.json`;
    
    try {
        const {default: {permissions}} = await import(manifestPath, { with: { type: 'json' } });

    for(const perm of permissions){
        permissionList[perm] ??= [];
        permissionList[perm].push(srv.name);
    }
    } catch{
        console.error(`Failed to load permission manifest for ${srv.name}`);
    }
}

for(const [perm, servers] of Object.entries(permissionList)){
    permissionList[perm] = {
        servers,
        count: servers.length,
    };
}

await writeFile('../../mcp-servers/data/permission-list.json', JSON.stringify(permissionList, null, 2));