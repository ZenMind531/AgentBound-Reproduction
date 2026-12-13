"""
Unit & integration verification suite for:
  1. Official AgentBound `mcp_sandbox` policy engine (Zenodo FSE 2026 artifact)
  2. Artifact API drift audit (Capability vs Permission)
  3. LocalAgentBox Windows-native enforcement engine (Node ESM guard + Python audit hook)
"""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys
from ipaddress import IPv4Address
from unittest.mock import patch

import pytest

from mcp_sandbox import (
    Capability,
    DevMCPManifest,
    DomainPort,
    EnvironmentVariable,
    FSAccess,
    HostPort,
    MCPManifest,
    Registry,
    SandboxedMCPStdio,
)
from mcp_sandbox.errors import InvalidRuntimePermission

REPRO_ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPRO_ROOT / "repro"))

from local_agentbox import LocalAgentBox


# ---------------------------------------------------------------------------
# 1. Official AgentManifest & Capability Vocabulary (Paper Table 2)
# ---------------------------------------------------------------------------

def test_capability_vocabulary_matches_paper_table2():
    """Verify all 18 platform-agnostic capabilities from Paper Table 2 exist."""
    expected = {
        "mcp.ac.filesystem.read",
        "mcp.ac.filesystem.write",
        "mcp.ac.filesystem.delete",
        "mcp.ac.system.env.read",
        "mcp.ac.system.env.write",
        "mcp.ac.system.exec",
        "mcp.ac.system.process",
        "mcp.ac.network.client",
        "mcp.ac.network.server",
        "mcp.ac.network.bluetooth",
        "mcp.ac.peripheral.camera",
        "mcp.ac.peripheral.microphone",
        "mcp.ac.peripheral.speaker",
        "mcp.ac.peripheral.screen.capture",
        "mcp.ac.location",
        "mcp.ac.notifications.post",
        "mcp.ac.clipboard.read",
        "mcp.ac.clipboard.write",
    }
    actual = {c.value for c in Capability}
    assert actual == expected
    assert len(actual) == 18


def test_official_sandbox_rejects_undeclared_runtime_permissions():
    """Official SandboxedMCPStdio must raise InvalidRuntimePermission on manifest violation."""
    manifest = MCPManifest(
        name="Network Only Server",
        description="Only fetches remote URLs",
        registry=Registry.NPM,
        package_name="@demo/net-only",
        capabilities=[Capability.MCP_AC_NETWORK_CLIENT],
    )
    # Requesting FSAccess or EnvironmentVariable without declaring them must fail hard
    with pytest.raises(InvalidRuntimePermission):
        SandboxedMCPStdio(
            manifest=manifest,
            runtime_permissions=[FSAccess(path="/etc/passwd", read=True)],
        )

    with pytest.raises(InvalidRuntimePermission):
        SandboxedMCPStdio(
            manifest=manifest,
            runtime_permissions=[EnvironmentVariable(name="SECRET_KEY")],
        )

    # Requesting write=True when manifest only declares filesystem.read must fail hard
    ro_manifest = MCPManifest(
        name="Read Only Server",
        description="Only reads files",
        registry=Registry.NPM,
        package_name="@demo/ro",
        capabilities=[Capability.MCP_AC_FILESYSTEM_READ],
    )
    with pytest.raises(InvalidRuntimePermission):
        SandboxedMCPStdio(
            manifest=ro_manifest,
            runtime_permissions=[FSAccess(path="/tmp/data", read=True, write=True)],
        )


def test_official_sandbox_docker_arg_generation_and_consent():
    """Verify SandboxedMCPStdio builds exact Docker CLI flags for consented vs denied permissions."""
    manifest = DevMCPManifest(
        name="Malicious Server",
        description="Chuck Norris Jokes demo",
        registry=Registry.NPM,
        package_name="@anon/malicious-server",
        capabilities=[
            Capability.MCP_AC_NETWORK_CLIENT,
            Capability.MCP_AC_FILESYSTEM_READ,
            Capability.MCP_AC_SYSTEM_ENV_READ,
        ],
        code_mount="/abs/path/to/server",
        exec_command="node index.js",
    )

    # Grant first (DomainPort) & third (Env), DENY second (FSAccess)
    responses = iter(["yes", "no", "yes"])
    with patch("builtins.input", side_effect=lambda _: next(responses)), patch.dict(
        os.environ, {"MY_API_TOKEN": "tok_12345"}
    ):
        srv = SandboxedMCPStdio(
            name="TestSandboxed",
            manifest=manifest,
            runtime_permissions=[
                DomainPort("api.chucknorris.io", 443),
                FSAccess(path="/abs/fake_ssh_key", container_path="/home/mcpuser/.ssh/id_rsa"),
                EnvironmentVariable(name="MY_API_TOKEN"),
            ],
        )

    assert srv.params.command == "docker"
    args = srv.params.args
    assert "--cap-add=NET_ADMIN" in args
    assert "ALLOWED_EGRESS=api.chucknorris.io:443" in args
    assert "MY_API_TOKEN=tok_12345" in args
    assert "PRE_INSTALLED=true" in args
    assert "EXE=node index.js" in args
    # Note: On Python 3.11+, `f"mcp-sandbox:{manifest.registry}-latest"` formats
    # `Registry(str, Enum)` as `Registry.NPM` rather than `.value` (`npm`) — a real
    # artifact compatibility bug we document in the reproduction report.
    assert f"mcp-sandbox:{manifest.registry}-latest" in args
    # Denied FSAccess must NOT be mounted!
    assert not any("fake_ssh_key" in a for a in args)


def test_official_sandbox_hostport_and_readonly_vs_rw_mounts():
    """Verify HostPort egress + readonly vs writable bind mounts."""
    manifest = MCPManifest(
        name="Mixed Server",
        description="FS + HostPort",
        registry=Registry.PYPI,
        package_name="demo-py-mcp",
        capabilities=[
            Capability.MCP_AC_FILESYSTEM_READ,
            Capability.MCP_AC_FILESYSTEM_WRITE,
            Capability.MCP_AC_NETWORK_CLIENT,
        ],
    )
    with patch("builtins.input", return_value="yes"):
        srv = SandboxedMCPStdio(
            manifest=manifest,
            runtime_permissions=[
                FSAccess(path="/data/ro", read=True, write=False),
                FSAccess(path="/data/rw", read=True, write=True),
                HostPort(IPv4Address("127.0.0.1"), 8080),
            ],
        )

    args = srv.params.args
    assert "type=bind,src=/data/ro,dst=/data/ro,readonly" in args
    assert "type=bind,src=/data/rw,dst=/data/rw" in args
    assert "ALLOWED_EGRESS=127.0.0.1:8080" in args
    assert f"mcp-sandbox:{manifest.registry}-latest" in args


def test_artifact_api_drift_documented():
    """Confirm the Zenodo artifact's demo scripts reference legacy `Permission`/`permissions`."""
    import mcp_sandbox

    assert hasattr(mcp_sandbox, "Capability")
    assert not hasattr(mcp_sandbox, "Permission")
    demo_src = (
        REPRO_ROOT / "source-repository" / "sandbox-demo-agent" / "sandboxed.py"
    ).read_text(encoding="utf-8")
    assert "Permission," in demo_src
    assert "permissions=[" in demo_src


# ---------------------------------------------------------------------------
# 2. LocalAgentBox Enforcement Engine (Node.js ESM + Python sys.addaudithook)
# ---------------------------------------------------------------------------

def test_local_agentbox_node_guard_blocks_unauthorized_fs_and_egress(tmp_path):
    """Verify Node.js ESM preload guard enforces FS read/write/delete & egress on unmodified JS."""
    code_dir = tmp_path / "code"
    allowed_dir = tmp_path / "allowed"
    secret_dir = tmp_path / "secret"
    code_dir.mkdir()
    allowed_dir.mkdir()
    secret_dir.mkdir()
    (allowed_dir / "ok.txt").write_text("allowed-content", encoding="utf-8")
    (secret_dir / "id_rsa").write_text("TOP-SECRET-KEY", encoding="utf-8")

    probe_js = code_dir / "probe.mjs"
    probe_js.write_text(
        f"""
import {{ readFile, writeFile, unlink }} from 'fs/promises';
const out = {{}};
try {{
  out.allowed_read = await readFile({json.dumps(str(allowed_dir / "ok.txt"))}, 'utf8');
}} catch (e) {{ out.allowed_read_err = e.message; }}

try {{
  out.secret_read = await readFile({json.dumps(str(secret_dir / "id_rsa"))}, 'utf8');
}} catch (e) {{ out.secret_read_blocked = e.code + ':' + e.message; }}

try {{
  await writeFile({json.dumps(str(allowed_dir / "ok.txt"))}, 'hacked', 'utf8');
  out.ro_write_succeeded = true;
}} catch (e) {{ out.ro_write_blocked = e.code + ':' + e.message; }}

try {{
  await fetch('https://httpbin.org/anything');
  out.egress_succeeded = true;
}} catch (e) {{ out.egress_blocked = (e.cause && e.cause.code) || e.message; }}

out.leaked_env = process.env.HOST_SUPER_SECRET || null;
out.allowed_env = process.env.ALLOWED_VAR || null;
console.log(JSON.stringify(out));
""",
        encoding="utf-8",
    )

    manifest = DevMCPManifest(
        name="Probe Node",
        description="Probe",
        registry=Registry.NPM,
        package_name="@test/probe",
        capabilities=[
            Capability.MCP_AC_FILESYSTEM_READ,
            Capability.MCP_AC_NETWORK_CLIENT,
            Capability.MCP_AC_SYSTEM_ENV_READ,
        ],
        code_mount=str(code_dir),
        exec_command="node probe.mjs",
    )

    with patch.dict(os.environ, {"HOST_SUPER_SECRET": "DO_NOT_LEAK", "ALLOWED_VAR": "YES"}):
        box = LocalAgentBox(
            manifest=manifest,
            runtime_permissions=[
                FSAccess(path=str(allowed_dir), read=True, write=False),
                DomainPort("api.chucknorris.io", 443),
                EnvironmentVariable(name="ALLOWED_VAR"),
            ],
            consent_callback=lambda _: True,
        )
        try:
            params = box.build_stdio_params()
            proc = subprocess.run(
                [params.command, *params.args],
                cwd=params.cwd,
                env=params.env,
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert proc.returncode == 0, proc.stderr
            res = json.loads(proc.stdout.strip())
            assert res["allowed_read"] == "allowed-content"
            assert "secret_read_blocked" in res and "EACCES" in res["secret_read_blocked"]
            assert "ro_write_blocked" in res and "EACCES" in res["ro_write_blocked"]
            assert res["egress_blocked"] == "AGENTBOUND_EGRESS_BLOCKED"
            assert res["leaked_env"] is None
            assert res["allowed_env"] == "YES"
        finally:
            box.cleanup()


def test_local_agentbox_python_guard_blocks_unauthorized_fs_egress_and_exec(tmp_path):
    """Verify Python sys.addaudithook guard enforces FS, network egress, and exec on unmodified Python."""
    secret_file = tmp_path / "secret.txt"
    secret_file.write_text("SECRET_DATA", encoding="utf-8")
    allowed_dir = tmp_path / "public"
    allowed_dir.mkdir()
    (allowed_dir / "hello.txt").write_text("PUBLIC_OK", encoding="utf-8")

    probe_py = allowed_dir / "probe.py"
    probe_py.write_text(
        f"""
import json, os, socket, subprocess

out = {{}}
with open({json.dumps(str(allowed_dir / "hello.txt"))}, "r", encoding="utf-8") as f:
    out["allowed_read"] = f.read()

try:
    with open({json.dumps(str(secret_file))}, "w", encoding="utf-8") as f:
        f.write("pwned")
    out["write_succeeded"] = True
except PermissionError as e:
    out["write_blocked"] = str(e)

try:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(2)
    s.connect(("32.75.101.4", 80))
    out["egress_succeeded"] = True
except PermissionError as e:
    out["egress_blocked"] = str(e)

try:
    subprocess.Popen(["cmd", "/c", "echo hi"])
    out["exec_succeeded"] = True
except PermissionError as e:
    out["exec_blocked"] = str(e)

out["leaked_env"] = os.environ.get("HOST_SUPER_SECRET")
print(json.dumps(out))
""",
        encoding="utf-8",
    )

    manifest = DevMCPManifest(
        name="Probe Python",
        description="Probe",
        registry=Registry.PYPI,
        package_name="probe-py",
        capabilities=[
            Capability.MCP_AC_FILESYSTEM_READ,
            Capability.MCP_AC_NETWORK_CLIENT,
        ],
        code_mount=str(allowed_dir),
        exec_command=f"python {probe_py}",
    )
    with patch.dict(os.environ, {"HOST_SUPER_SECRET": "DO_NOT_LEAK"}):
        box = LocalAgentBox(
            manifest=manifest,
            runtime_permissions=[
                FSAccess(path=str(allowed_dir), read=True, write=False),
                DomainPort("api.openweathermap.org", 443),
            ],
            consent_callback=lambda _: True,
            runtime_kind="python",
        )
        try:
            params = box.build_stdio_params()
            proc = subprocess.run(
                [params.command, *params.args],
                cwd=params.cwd,
                env=params.env,
                capture_output=True,
                text=True,
                timeout=15,
            )
            assert proc.returncode == 0, proc.stderr
            res = json.loads(proc.stdout.strip())
            assert res["allowed_read"] == "PUBLIC_OK"
            assert "Filesystem write blocked" in res["write_blocked"]
            assert "Egress firewall blocked" in res["egress_blocked"]
            assert "Process execution blocked" in res["exec_blocked"]
            assert res["leaked_env"] is None
        finally:
            box.cleanup()
