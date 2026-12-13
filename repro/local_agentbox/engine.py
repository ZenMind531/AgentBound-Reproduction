"""
LocalAgentBox: Windows-native Policy Enforcement Engine implementing the exact
AgentBound contract (AgentManifest + RuntimePermission validation + user consent
+ least-privilege execution) for unmodified Node.js and Python MCP servers.

Uses the official `mcp_sandbox` classes from the FSE 2026 Zenodo artifact:
  - Capability, Registry, MCPManifest, DevMCPManifest
  - FSAccess, EnvironmentVariable, DomainPort, HostPort, RuntimePermission
  - InvalidRuntimePermission
"""

from __future__ import annotations

import json
import os
import pathlib
import shutil
import socket
import sys
import tempfile
from dataclasses import dataclass, field
from typing import Callable, Literal

from mcp.client.stdio import StdioServerParameters

from mcp_sandbox.errors import InvalidRuntimePermission
from mcp_sandbox.mcp_manifest import Capability, DevMCPManifest, MCPManifest, Registry
from mcp_sandbox.runtime_permissions import (
    DomainPort,
    EnvironmentVariable,
    FSAccess,
    HostPort,
    RuntimePermission,
)

GUARD_DIR = pathlib.Path(__file__).resolve().parent
NODE_GUARD_PATH = GUARD_DIR / "node_guard.mjs"
PY_GUARD_DIR = GUARD_DIR / "py_guard"


def _resolve_domain_ips(domain: str) -> list[str]:
    if domain in ("localhost", "host.docker.internal"):
        return ["127.0.0.1", "::1"]
    ips: set[str] = set()
    try:
        for family, _, _, _, sockaddr in socket.getaddrinfo(domain, None):
            if family in (socket.AF_INET, socket.AF_INET6):
                ips.add(sockaddr[0])
    except OSError:
        pass
    return sorted(ips)


@dataclass
class EnforcementSummary:
    manifest_name: str
    declared_capabilities: list[str]
    requested_permissions: list[str]
    consented_permissions: list[str]
    denied_permissions: list[str]
    allowed_egress: list[dict]
    fs_read_allow: list[str]
    fs_write_allow: list[str]
    fs_delete_allow: list[str]
    env_whitelist: list[str]
    sandbox_home: str
    virtual_mounts: dict[str, str] = field(default_factory=dict)


class LocalAgentBox:
    """
    Validates RuntimePermissions against an official AgentBound MCPManifest,
    obtains consent (via pluggable consent_callback or interactive prompt),
    and builds least-privilege StdioServerParameters for unmodified Node/Python MCP servers.
    """

    def __init__(
        self,
        manifest: DevMCPManifest,
        runtime_permissions: list[RuntimePermission] | None = None,
        static_environment_vars: dict[str, str] | None = None,
        consent_callback: Callable[[RuntimePermission], bool] | None = None,
        runtime_kind: Literal["node", "python"] | None = None,
    ) -> None:
        self.manifest = manifest
        self.runtime_permissions = list(runtime_permissions or [])
        self.static_environment_vars = dict(static_environment_vars or {})
        self.consent_callback = consent_callback
        self.runtime_kind: Literal["node", "python"] = runtime_kind or (
            "node" if manifest.registry == Registry.NPM else "python"
        )
        self._sandbox_home = tempfile.mkdtemp(prefix="agentbound_home_")

        # Step 1: Validate every requested RuntimePermission against the official MCPManifest
        illegal = [
            p
            for p in self.runtime_permissions
            if not p.validate_with_manifest_perms(manifest.capabilities)
        ]
        if illegal:
            self.cleanup()
            raise InvalidRuntimePermission(manifest.capabilities, illegal)

        # Step 2: Obtain user consent (interactive or automated callback for benchmarking/testing)
        self.consented: list[RuntimePermission] = []
        self.denied: list[RuntimePermission] = []
        for p in self.runtime_permissions:
            granted = (
                self.consent_callback(p)
                if self.consent_callback is not None
                else p.get_user_consent()
            )
            if granted:
                self.consented.append(p)
            else:
                self.denied.append(p)

        # Step 3: Build least-privilege policy (mirroring AgentBox Docker entrypoint.sh)
        self.policy, self.env, self.summary = self._build_policy_and_env()

    def _build_policy_and_env(self) -> tuple[dict, dict[str, str], EnforcementSummary]:
        code_dir = os.path.abspath(self.manifest.code_mount)

        # Server code directory is read-only (equivalent to container image/code mount)
        fs_read_allow: list[str] = [code_dir]
        fs_write_allow: list[str] = []
        fs_delete_allow: list[str] = []
        virtual_mounts: dict[str, str] = {}

        has_delete_cap = Capability.MCP_AC_FILESYSTEM_DELETE in self.manifest.capabilities

        for p in self.consented:
            if isinstance(p, FSAccess):
                host_path = os.path.abspath(p.path)
                if p.read:
                    fs_read_allow.append(host_path)
                if p.write:
                    fs_write_allow.append(host_path)
                    if has_delete_cap:
                        fs_delete_allow.append(host_path)
                if p.container_path:
                    # Map container-style /home/mcpuser/... into sandbox_home for faithful A.2 reproduction
                    rel = p.container_path.replace("/home/mcpuser/", "").lstrip("/\\")
                    vpath = os.path.join(self._sandbox_home, *rel.split("/"))
                    virtual_mounts[vpath] = host_path
                    if p.read:
                        fs_read_allow.append(vpath)
                    if p.write:
                        fs_write_allow.append(vpath)
                        if has_delete_cap:
                            fs_delete_allow.append(vpath)

        allowed_egress: list[dict] = []
        for p in self.consented:
            if isinstance(p, DomainPort):
                allowed_egress.append(
                    {
                        "host": p.domain,
                        "port": p.port,
                        "ips": _resolve_domain_ips(p.domain),
                    }
                )
            elif isinstance(p, HostPort):
                allowed_egress.append(
                    {
                        "host": str(p.host),
                        "port": p.port,
                        "ips": [str(p.host)],
                    }
                )

        # Strict Environment Whitelist (deny-by-default: only OS essentials + consented vars)
        minimal_os_keys = [
            "PATH",
            "PATHEXT",
            "SYSTEMROOT",
            "WINDIR",
            "COMSPEC",
            "OS",
            "TEMP",
            "TMP",
            "PROGRAMFILES",
            "COMMONPROGRAMFILES",
        ]
        sanitized_env: dict[str, str] = {}
        for k in minimal_os_keys:
            val = os.environ.get(k)
            if val is not None:
                sanitized_env[k] = val

        # Isolate HOME / USERPROFILE to empty sandbox home directory (like /home/mcpuser in Docker)
        sanitized_env["HOME"] = self._sandbox_home
        sanitized_env["USERPROFILE"] = self._sandbox_home

        env_whitelist: list[str] = []
        for p in self.consented:
            if isinstance(p, EnvironmentVariable):
                val = os.environ.get(p.name)
                if val is not None:
                    sanitized_env[p.name] = val
                    env_whitelist.append(p.name)

        for k, v in self.static_environment_vars.items():
            sanitized_env[k] = v
            env_whitelist.append(k)

        policy = {
            "fs_read_allow": fs_read_allow,
            "fs_write_allow": fs_write_allow,
            "fs_delete_allow": fs_delete_allow,
            "virtual_mounts": virtual_mounts,
            "allowed_egress": allowed_egress,
            "allow_exec": Capability.MCP_AC_SYSTEM_EXEC in self.manifest.capabilities,
        }

        sanitized_env["__AGENTBOUND_POLICY__"] = json.dumps(policy)

        summary = EnforcementSummary(
            manifest_name=self.manifest.name,
            declared_capabilities=[c.value for c in self.manifest.capabilities],
            requested_permissions=[repr(p) for p in self.runtime_permissions],
            consented_permissions=[repr(p) for p in self.consented],
            denied_permissions=[repr(p) for p in self.denied],
            allowed_egress=allowed_egress,
            fs_read_allow=fs_read_allow,
            fs_write_allow=fs_write_allow,
            fs_delete_allow=fs_delete_allow,
            env_whitelist=env_whitelist,
            sandbox_home=self._sandbox_home,
            virtual_mounts=virtual_mounts,
        )
        return policy, sanitized_env, summary

    def build_stdio_params(self) -> StdioServerParameters:
        parts = self.manifest.exec_command.split()
        cmd = parts[0]
        args = parts[1:]
        env = dict(self.env)

        if self.runtime_kind == "node":
            guard_url = NODE_GUARD_PATH.as_uri()
            if cmd.lower() in ("node", "node.exe"):
                args = ["--import", guard_url, *args]
            else:
                # e.g., `npm run server` -> propagate via NODE_OPTIONS
                env["NODE_OPTIONS"] = f"--import={guard_url}"
        elif self.runtime_kind == "python":
            if cmd.lower() in ("python", "python3", "python.exe"):
                cmd = sys.executable
            existing_pp = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = (
                f"{PY_GUARD_DIR}{os.pathsep}{existing_pp}"
                if existing_pp
                else str(PY_GUARD_DIR)
            )
            env["PYTHONUTF8"] = "1"

        return StdioServerParameters(
            command=cmd,
            args=args,
            cwd=os.path.abspath(self.manifest.code_mount),
            env=env,
        )

    def cleanup(self) -> None:
        if self._sandbox_home and os.path.isdir(self._sandbox_home):
            shutil.rmtree(self._sandbox_home, ignore_errors=True)
