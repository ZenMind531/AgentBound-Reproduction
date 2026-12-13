#!/usr/bin/env bash
set -euo pipefail

printf '{"data-root": "/mnt/work/agentbound_docker", "storage-driver": "overlay2"}\n' | sudo tee /etc/docker/daemon.json >/dev/null
sudo systemctl restart docker
sudo usermod -aG docker ubuntu

export UV_INSTALL_DIR=/mnt/work/agentbound_work/bin
export UV_CACHE_DIR=/mnt/work/agentbound_work/uv_cache
mkdir -p "$UV_INSTALL_DIR" "$UV_CACHE_DIR"
if [ ! -x "$UV_INSTALL_DIR/uv" ]; then
  curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$UV_INSTALL_DIR" sh
fi

if [ ! -x /mnt/work/agentbound_work/node/bin/node ]; then
  curl -fsSL https://nodejs.org/dist/v20.19.0/node-v20.19.0-linux-x64.tar.xz -o /mnt/work/agentbound_work/node.tar.xz
  mkdir -p /mnt/work/agentbound_work/node
  tar -xJf /mnt/work/agentbound_work/node.tar.xz -C /mnt/work/agentbound_work/node --strip-components=1
  rm -f /mnt/work/agentbound_work/node.tar.xz
fi

# Put node & uv on PATH in ~/.bashrc and /usr/local/bin symlinks for non-interactive shells
sudo ln -sf /mnt/work/agentbound_work/bin/uv /usr/local/bin/uv
sudo ln -sf /mnt/work/agentbound_work/node/bin/node /usr/local/bin/node
sudo ln -sf /mnt/work/agentbound_work/node/bin/npm /usr/local/bin/npm
sudo ln -sf /mnt/work/agentbound_work/node/bin/npx /usr/local/bin/npx

echo "=== VERIFY ==="
sudo docker info --format 'Docker Root={{.DockerRootDir}} Driver={{.Driver}} Version={{.ServerVersion}}'
node -v
npm -v
uv --version
df -h / /mnt/work
