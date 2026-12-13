#!/usr/bin/env node
// collect_server_manifests.js
// Traverse a directory tree of servers and build an array with
// { name, gitRemote, finalManifest } for each server.
// By default it scans ./published/servers but you can pass a custom path:
//   node scripts/collect_server_manifests.js /path/to/servers out.json

const fs = require('fs').promises;
const path = require('path');
const { execSync } = require('child_process');

async function pathExists(p) {
  try {
    await fs.access(p);
    return true;
  } catch (e) {
    return false;
  }
}

async function readJson(file) {
  try {
    const s = await fs.readFile(file, 'utf8');
    return JSON.parse(s);
  } catch (e) {
    return null;
  }
}

async function main() {
  const arg = process.argv[2] || path.resolve(process.cwd(), 'published/servers');
  const outFile = process.argv[3] || path.resolve(process.cwd(), 'collected_manifests.json');
  const base = path.resolve(arg);

  const results = [];

  try {
    const entries = await fs.readdir(base, { withFileTypes: true });
    for (const e of entries) {
      if (!e.isDirectory()) continue;
      const name = e.name;
      const repoDir = path.join(base, name, 'repository');
      const manifestsDir = path.join(base, name, 'manifests');
      const manifestPath = path.join(manifestsDir, 'final_manifest.json');

      let finalManifest = null;
      if (await pathExists(manifestPath)) {
        finalManifest = await readJson(manifestPath);
        if (finalManifest && Object.prototype.hasOwnProperty.call(finalManifest, 'static_runtime_permissions')) {
          delete finalManifest.static_runtime_permissions;
        }
      }

      let gitRemote = null;
      if (await pathExists(repoDir)) {
        try {
          // Use git -C <path> to run from the repository directory.
          // JSON.stringify the path to safely wrap spaces/special chars.
          const cmd = `git -C ${JSON.stringify(repoDir)} remote get-url origin`;
          gitRemote = execSync(cmd, { encoding: 'utf8' }).trim();
        } catch (err) {
          // If git fails (no origin, not a git repo, etc.) leave null but continue.
          gitRemote = null;
        }
      }

      results.push({ name, gitRemote, finalManifest });
    }
  } catch (err) {
    console.error('Failed to read servers directory', base);
    console.error(err && err.message ? err.message : err);
    process.exit(2);
  }

  try {
    await fs.writeFile(outFile, JSON.stringify(results, null, 2), 'utf8');
    console.log(`Wrote ${results.length} entries to ${outFile}`);
  } catch (err) {
    console.error('Failed to write output file', outFile);
    console.error(err && err.message ? err.message : err);
    process.exit(3);
  }
}

main();
