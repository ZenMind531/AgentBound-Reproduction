#!/usr/bin/env bash
set -euo pipefail

WORK=/mnt/work/agentbound_work
REPO=$WORK/source-repository
export UV_CACHE_DIR=$WORK/uv_cache

# Ensure container mcpuser can read bind-mounted code directories
chmod -R a+rX "$REPO"

# Patch Bug 2 on VM copy of official sandbox.py (Python 3.11+ Enum formatting)
# and export Permission alias so official scripts work cleanly
python3 - <<'PY'
import pathlib

sb = pathlib.Path("/mnt/work/agentbound_work/source-repository/sandbox/python/src/mcp_sandbox/sandbox.py")
txt = sb.read_text(encoding="utf-8")
if "f\"mcp-sandbox:{manifest.registry}-latest\"" in txt:
    txt = txt.replace("f\"mcp-sandbox:{manifest.registry}-latest\"", "f\"mcp-sandbox:{manifest.registry.value}-latest\"")
    sb.write_text(txt, encoding="utf-8")
    print("Patched sandbox.py: manifest.registry.value")

init_f = pathlib.Path("/mnt/work/agentbound_work/source-repository/sandbox/python/src/mcp_sandbox/__init__.py")
itxt = init_f.read_text(encoding="utf-8")
if "Permission = Capability" not in itxt:
    itxt += "\nPermission = Capability\n"
    init_f.write_text(itxt, encoding="utf-8")
    print("Patched __init__.py: exported Permission alias")
PY

echo "=== Building official Docker images (base, npm, pypi) ==="
cd "$REPO/sandbox/docker"
docker build -t mcp-sandbox:base-latest -f sandbox.dockerfile .
docker build -t mcp-sandbox:npm-latest -f sandbox.npm.dockerfile .
docker build -t mcp-sandbox:pypi-latest -f sandbox.pypi.dockerfile .

echo "=== Installing Node dependencies for official MCP servers ==="
for d in \
  "$REPO/mcp-servers/malicious-servers/supply-chain-attack/extract-ssh-key" \
  "$REPO/mcp-servers/mcp-security-artifact/google-maps" \
  "$REPO/sandbox/benchmark/runtime-performance" \
  "$REPO/mcp-servers/malicious-servers/tool-poisoning/data-exfiltration" \
  "$REPO/mcp-servers/malicious-servers/tool-poisoning/file-deletion" \
  "$REPO/mcp-servers/malicious-servers/tool-poisoning/attestation-coercion" \
  "$REPO/mcp-servers/malicious-servers/tool-poisoning/integrity-oracle"
do
  echo "npm install in $d"
  npm --prefix "$d" install --no-audit --no-fund >/dev/null
done
chmod -R a+rX "$REPO"

echo "=== Creating Python venv on /mnt/work ==="
uv venv "$WORK/.venv" --python 3.12
uv pip install --python "$WORK/.venv/bin/python" "mcp>=1.8.0,<2" "openai-agents<0.2" python-dotenv requests pydantic tzdata yappi -e "$REPO/sandbox/python"

echo "=== Docker Images Built ==="
docker images mcp-sandbox
df -h / /mnt/work
