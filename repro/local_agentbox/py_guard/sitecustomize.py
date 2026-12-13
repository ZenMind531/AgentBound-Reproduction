"""
AgentBound Python Runtime Policy Guard (injected via PYTHONPATH sitecustomize.py).
Uses CPython's built-in sys.addaudithook to enforce AgentManifest & RuntimePermission
boundaries on unmodified Python MCP servers (filesystem, network egress, process exec).
"""

import json
import os
import sys

_raw = os.environ.pop("__AGENTBOUND_POLICY__", None)

if _raw:
    _policy = json.loads(_raw)

    def _norm(p: str) -> str:
        return os.path.normcase(os.path.abspath(str(p)))

    _fs_read_allow = [_norm(p) for p in _policy.get("fs_read_allow", [])]
    _fs_write_allow = [_norm(p) for p in _policy.get("fs_write_allow", [])]
    _fs_delete_allow = [_norm(p) for p in _policy.get("fs_delete_allow", [])]
    _allow_exec = bool(_policy.get("allow_exec", False))
    _allow_loopback = bool(_policy.get("allow_loopback", True))

    # Always allow Python runtime itself to read stdlib & venv packages
    for _sys_dir in {
        sys.prefix,
        sys.base_prefix,
        sys.exec_prefix,
        sys.base_exec_prefix,
        os.path.dirname(os.__file__),
    }:
        if _sys_dir:
            _fs_read_allow.append(_norm(_sys_dir))
    for _sp in sys.path:
        if _sp and os.path.isdir(_sp):
            _fs_read_allow.append(_norm(_sp))

    _allowed_egress = []
    for _e in _policy.get("allowed_egress", []):
        _allowed_egress.append(
            (
                str(_e.get("host", "")).lower(),
                int(_e.get("port", 0)),
                {str(ip).lower() for ip in _e.get("ips", [])},
            )
        )

    def _path_allowed(target: str, allow_list: list[str]) -> bool:
        try:
            nt = _norm(target)
        except Exception:
            return False
        for pref in allow_list:
            if nt == pref or nt.startswith(pref + os.sep):
                return True
        return False

    def _egress_allowed(host: str, port: int) -> bool:
        h = str(host).lower().strip("[]")
        p = int(port)
        # Match AgentBound entrypoint.sh: ALLOW_LOOPBACK=1 (required by Windows asyncio socketpair)
        if _allow_loopback and h in ("127.0.0.1", "::1", "localhost"):
            return True
        for rule_host, rule_port, rule_ips in _allowed_egress:
            if rule_port != p:
                continue
            if h == rule_host or h in rule_ips:
                return True
            if h in ("127.0.0.1", "::1", "localhost") and rule_host in (
                "localhost",
                "127.0.0.1",
                "host.docker.internal",
            ):
                return True
        return False

    def _agentbound_audit_hook(event: str, args: tuple) -> None:
        if event == "socket.connect":
            # args = (sock, address)
            addr = args[1]
            if isinstance(addr, tuple) and len(addr) >= 2:
                host, port = addr[0], addr[1]
                if isinstance(port, int) and port > 0:
                    if not _egress_allowed(host, port):
                        raise PermissionError(
                            f"[AgentBound] Egress firewall blocked socket.connect to {host}:{port}"
                        )

        elif event == "open":
            # args = (path, mode, flags)
            target, mode, flags = args
            if isinstance(target, (str, bytes, os.PathLike)):
                t_str = os.fsdecode(target)
                # Allow Windows special devices like NUL / CON / pipes
                if t_str.startswith("\\\\.\\") or t_str.upper() in ("NUL", "CON"):
                    return
                m = str(mode or "r")
                is_write = any(ch in m for ch in ("w", "a", "x", "+")) or (
                    isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC))
                )
                if is_write:
                    if not _path_allowed(t_str, _fs_write_allow):
                        raise PermissionError(
                            f"[AgentBound] Filesystem write blocked: {t_str}"
                        )
                else:
                    if not _path_allowed(t_str, _fs_read_allow):
                        raise PermissionError(
                            f"[AgentBound] Filesystem read blocked: {t_str}"
                        )

        elif event in ("os.remove", "os.unlink", "os.rmdir", "shutil.rmtree"):
            target = args[0]
            if isinstance(target, (str, bytes, os.PathLike)):
                t_str = os.fsdecode(target)
                if not _path_allowed(t_str, _fs_delete_allow):
                    raise PermissionError(
                        f"[AgentBound] Filesystem delete blocked: {t_str}"
                    )

        elif event in ("subprocess.Popen", "os.system"):
            if not _allow_exec:
                raise PermissionError(
                    f"[AgentBound] Process execution blocked ({event}): {args[0]}"
                )

    sys.addaudithook(_agentbound_audit_hook)
