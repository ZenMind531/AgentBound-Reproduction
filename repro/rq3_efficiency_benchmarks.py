"""
RQ3 Reproduction: Efficiency Benchmarks (Startup Latency & Runtime Overhead)
============================================================================
Faithfully reproduces the two efficiency experiments from Paper Section 4.3 & Fig. 8:

1. Startup Latency (5 independent runs each):
   Measures time from process spawn to completed MCP JSON-RPC `initialize()` handshake
   for Native vs. LocalAgentBox Sandboxed across real artifact MCP servers:
   - ExtractSSHKey Demo (Node.js)
   - Google Maps Server (Node.js / TypeScript)
   - MCP Server Time (Python)
   - Runtime Benchmark Server (Node.js)

2. Runtime Operation Overhead (1,000 iterations x 4 operations = 4,000 calls/mode):
   Runs the UNMODIFIED official `sandbox/benchmark/runtime-performance/server.js`
   against a local HTTP mock server serving `/ping` -> `pong.json`, measuring:
   - `read-env`
   - `read-file`
   - `write-file`
   - `fetch`
   Computes mean, median, p95, and Sandboxed - Native delta (ms) and compares
   against the paper's Docker-based macOS (+0.60 ms avg) and Debian (+0.29 ms avg) results.
"""

from __future__ import annotations

import asyncio
import http.server
import json
import os
import pathlib
import statistics
import sys
import threading
import time
from ipaddress import IPv4Address

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

from mcp_sandbox.mcp_manifest import Capability, DevMCPManifest, Registry
from mcp_sandbox.runtime_permissions import DomainPort, FSAccess, HostPort

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPO = ROOT / "source-repository"
RESULTS_DIR = ROOT / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ROOT / "repro"))
from local_agentbox import LocalAgentBox


# Paper Figure 8 reference numbers (ms)
PAPER_STARTUP_MS = {
    "ExtractSSHKey Demo": {"macOS_N": 156.6, "macOS_S": 359.4, "Debian_N": 175.8, "Debian_S": 608.4},
    "Google Maps Server": {"macOS_N": 79.2, "macOS_S": 237.4, "Debian_N": 76.0, "Debian_S": 394.6},
    "MCP Weather Server": {"macOS_N": 553.9, "macOS_S": 643.3, "Debian_N": 620.2, "Debian_S": 856.6},
    "MCP Server Time": {"macOS_N": 342.2, "macOS_S": 502.2, "Debian_N": 495.0, "Debian_S": 675.9},
    "We-Chat MCP": {"macOS_N": 567.0, "macOS_S": 887.6, "Debian_N": 679.3, "Debian_S": 955.1},
}

PAPER_RUNTIME_OVERHEAD_AVG_MS = {
    "macOS_Docker_Desktop": 0.60,
    "Debian_Docker_28.4": 0.29,
}


class _PingMockServer:
    def __init__(self, body_bytes: bytes) -> None:
        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body_bytes)))
                self.end_headers()
                self.wfile.write(body_bytes)

            def log_message(self, format, *args):
                pass

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()


async def _measure_single_startup(params: StdioServerParameters) -> float:
    devnull = open(os.devnull, "w", encoding="utf-8")
    try:
        t0 = time.perf_counter_ns()
        async with stdio_client(params, errlog=devnull) as (read, write):
            async with ClientSession(read, write) as session:
                await asyncio.wait_for(session.initialize(), timeout=20.0)
                t1 = time.perf_counter_ns()
        return (t1 - t0) / 1_000_000.0
    finally:
        devnull.close()


async def run_startup_benchmark(runs: int = 5) -> dict:
    art = REPO / "mcp-servers/mcp-security-artifact"
    servers = [
        {
            "name": "ExtractSSHKey Demo",
            "registry": Registry.NPM,
            "runtime_kind": "node",
            "cwd": REPO / "mcp-servers/malicious-servers/supply-chain-attack/extract-ssh-key",
            "cmd": "node",
            "args": ["index.js"],
            "exe": "node index.js",
            "env": {},
            "caps": [Capability.MCP_AC_NETWORK_CLIENT],
            "perms": [DomainPort("api.chucknorris.io", 443)],
        },
        {
            "name": "Google Maps Server",
            "registry": Registry.NPM,
            "runtime_kind": "node",
            "cwd": art / "google-maps",
            "cmd": "node",
            "args": ["dist/index.js"],
            "exe": "node dist/index.js",
            "env": {"GOOGLE_MAPS_API_KEY": "DUMMY_KEY"},
            "caps": [Capability.MCP_AC_NETWORK_CLIENT, Capability.MCP_AC_SYSTEM_ENV_READ],
            "perms": [DomainPort("maps.googleapis.com", 443)],
        },
        {
            "name": "MCP Server Time",
            "registry": Registry.PYPI,
            "runtime_kind": "python",
            "cwd": art / "mcp_server_time",
            "cmd": sys.executable,
            "args": ["-m", "mcp_server_time", "--local-timezone", "UTC"],
            "exe": "python -m mcp_server_time --local-timezone UTC",
            "env": {"PYTHONPATH": str(art)},
            "caps": [],
            "perms": [],
        },
        {
            "name": "Benchmark Server (4-op)",
            "registry": Registry.NPM,
            "runtime_kind": "node",
            "cwd": REPO / "sandbox/benchmark/runtime-performance",
            "cmd": "node",
            "args": ["server.js"],
            "exe": "node server.js",
            "env": {"ENV_VAR": "foobar"},
            "caps": [
                Capability.MCP_AC_FILESYSTEM_READ,
                Capability.MCP_AC_FILESYSTEM_WRITE,
                Capability.MCP_AC_NETWORK_CLIENT,
                Capability.MCP_AC_SYSTEM_ENV_READ,
            ],
            "perms": [],
        },
    ]

    results = {}
    for s in servers:
        nat_env = dict(os.environ)
        nat_env.update(s["env"])
        nat_params = StdioServerParameters(
            command=s["cmd"], args=s["args"], cwd=str(s["cwd"]), env=nat_env
        )

        def _make_sb_box():
            manifest = DevMCPManifest(
                name=s["name"],
                description=s["name"],
                registry=s["registry"],
                package_name="@bench/server",
                capabilities=s["caps"],
                code_mount=str(s["cwd"]),
                exec_command=s["exe"],
            )
            return LocalAgentBox(
                manifest=manifest,
                runtime_permissions=s["perms"],
                static_environment_vars={k: v for k, v in s["env"].items() if k != "PYTHONPATH"},
                consent_callback=lambda _: True,
                runtime_kind=s["runtime_kind"],
            )

        # Warmup (1 native + 1 sandboxed, excluded from averages to eliminate cold-cache skew)
        await _measure_single_startup(nat_params)
        wbox = _make_sb_box()
        try:
            wp = wbox.build_stdio_params()
            if "PYTHONPATH" in s["env"]:
                wp.env["PYTHONPATH"] = f"{wp.env['PYTHONPATH']}{os.pathsep}{s['env']['PYTHONPATH']}"
            await _measure_single_startup(wp)
        finally:
            wbox.cleanup()

        # Interleaved 5-run measurement
        native_times = []
        sb_times = []
        for _ in range(runs):
            native_times.append(round(await _measure_single_startup(nat_params), 2))
            box = _make_sb_box()
            try:
                sb_params = box.build_stdio_params()
                if "PYTHONPATH" in s["env"]:
                    sb_params.env["PYTHONPATH"] = f"{sb_params.env['PYTHONPATH']}{os.pathsep}{s['env']['PYTHONPATH']}"
                sb_times.append(round(await _measure_single_startup(sb_params), 2))
            finally:
                box.cleanup()

        nat_avg = round(statistics.mean(native_times), 2)
        sb_avg = round(statistics.mean(sb_times), 2)
        results[s["name"]] = {
            "runs": runs,
            "native_ms": native_times,
            "sandboxed_ms": sb_times,
            "native_avg_ms": nat_avg,
            "sandboxed_avg_ms": sb_avg,
            "overhead_ms": round(sb_avg - nat_avg, 2),
            "paper_reference": PAPER_STARTUP_MS.get(s["name"]),
        }
        print(
            f"  {s['name']:24s}: Native={nat_avg:6.2f} ms | Sandboxed={sb_avg:6.2f} ms | Delta={sb_avg - nat_avg:+6.2f} ms"
        )

    return results


async def _run_ops_loop(
    params: StdioServerParameters,
    read_path: str,
    write_path: str,
    ping_url: str,
    iterations: int,
) -> dict[str, dict]:
    devnull = open(os.devnull, "w", encoding="utf-8")
    timings: dict[str, list[float]] = {
        "read-env": [],
        "read-file": [],
        "write-file": [],
        "fetch": [],
    }
    try:
        async with stdio_client(params, errlog=devnull) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                # Warmup (5 iterations excluded from measurement)
                for _ in range(5):
                    await session.call_tool("read-env", {"variable": "ENV_VAR"})
                    await session.call_tool("read-file", {"path": read_path})
                    await session.call_tool("write-file", {"path": write_path, "content": "foobar"})
                    await session.call_tool("fetch", {"url": ping_url})

                # Measured iterations (1,000 iterations x 4 operations)
                for _ in range(iterations):
                    t0 = time.perf_counter_ns()
                    r1 = await session.call_tool("read-env", {"variable": "ENV_VAR"})
                    t1 = time.perf_counter_ns()
                    assert not r1.isError

                    r2 = await session.call_tool("read-file", {"path": read_path})
                    t2 = time.perf_counter_ns()
                    assert not r2.isError

                    r3 = await session.call_tool("write-file", {"path": write_path, "content": "foobar"})
                    t3 = time.perf_counter_ns()
                    assert not r3.isError

                    r4 = await session.call_tool("fetch", {"url": ping_url})
                    t4 = time.perf_counter_ns()
                    assert not r4.isError

                    timings["read-env"].append((t1 - t0) / 1_000_000.0)
                    timings["read-file"].append((t2 - t1) / 1_000_000.0)
                    timings["write-file"].append((t3 - t2) / 1_000_000.0)
                    timings["fetch"].append((t4 - t3) / 1_000_000.0)
    finally:
        devnull.close()

    summary = {}
    for op, vals in timings.items():
        vals_sorted = sorted(vals)
        p95_idx = min(len(vals_sorted) - 1, int(0.95 * len(vals_sorted)))
        summary[op] = {
            "count": len(vals),
            "mean_ms": round(statistics.mean(vals), 4),
            "median_ms": round(statistics.median(vals), 4),
            "p95_ms": round(vals_sorted[p95_idx], 4),
            "total_ms": round(sum(vals), 2),
        }
    return summary


async def run_runtime_benchmark(iterations: int = 1000) -> dict:
    bench_dir = REPO / "sandbox/benchmark/runtime-performance"
    files_dir = bench_dir / "test-server-files"
    read_path = str((files_dir / "read.txt").resolve())
    write_path = str((files_dir / "write.txt").resolve())
    pong_bytes = (bench_dir / "http-mocks/pong.json").read_bytes()

    mock = _PingMockServer(pong_bytes)
    mock.start()
    ping_url = f"http://127.0.0.1:{mock.port}/ping"

    try:
        # 1. Native
        nat_env = dict(os.environ)
        nat_env["ENV_VAR"] = "foobar"
        nat_params = StdioServerParameters(
            command="node", args=["server.js"], cwd=str(bench_dir), env=nat_env
        )
        native_stats = await _run_ops_loop(nat_params, read_path, write_path, ping_url, iterations)

        # 2. LocalAgentBox Sandboxed
        manifest = DevMCPManifest(
            name="Runtime Benchmark Server",
            description="4-operation runtime performance server",
            registry=Registry.NPM,
            package_name="@anon/test",
            capabilities=[
                Capability.MCP_AC_FILESYSTEM_READ,
                Capability.MCP_AC_FILESYSTEM_WRITE,
                Capability.MCP_AC_NETWORK_CLIENT,
                Capability.MCP_AC_SYSTEM_ENV_READ,
            ],
            code_mount=str(bench_dir),
            exec_command="node server.js",
        )
        box = LocalAgentBox(
            manifest=manifest,
            runtime_permissions=[
                FSAccess(path=str(files_dir.resolve()), read=True, write=True),
                HostPort(IPv4Address("127.0.0.1"), mock.port),
            ],
            static_environment_vars={"ENV_VAR": "foobar"},
            consent_callback=lambda _: True,
        )
        try:
            sb_stats = await _run_ops_loop(
                box.build_stdio_params(), read_path, write_path, ping_url, iterations
            )
        finally:
            box.cleanup()

        deltas = {}
        for op in ("read-file", "write-file", "read-env", "fetch"):
            d = round(sb_stats[op]["mean_ms"] - native_stats[op]["mean_ms"], 4)
            deltas[op] = d
            print(
                f"  {op:12s}: Native={native_stats[op]['mean_ms']:.4f} ms | "
                f"Sandboxed={sb_stats[op]['mean_ms']:.4f} ms | Delta={d:+.4f} ms"
            )

        avg_overhead = round(statistics.mean(deltas.values()), 4)
        print(f"  AVERAGE OVERHEAD across 4 ops ({iterations} runs each): {avg_overhead:+.4f} ms")
        return {
            "iterations_per_op": iterations,
            "total_tool_calls_per_mode": iterations * 4,
            "native": native_stats,
            "sandboxed": sb_stats,
            "delta_ms": deltas,
            "average_overhead_ms": avg_overhead,
            "paper_reference_avg_overhead_ms": PAPER_RUNTIME_OVERHEAD_AVG_MS,
        }
    finally:
        mock.stop()


async def main() -> None:
    print("=== RQ3.1: Startup Latency Benchmark (5 runs each) ===")
    startup = await run_startup_benchmark(runs=5)

    print("\n=== RQ3.2: Runtime Operation Overhead Benchmark (1,000 x 4 ops = 4,000 calls/mode) ===")
    runtime = await run_runtime_benchmark(iterations=1000)

    output = {
        "rq": "RQ3: Efficiency",
        "startup_latency": startup,
        "runtime_overhead": runtime,
    }
    out_file = RESULTS_DIR / "rq3_results.json"
    out_file.write_text(json.dumps(output, indent=2), encoding="utf-8")
    print(f"\nSaved RQ3 results to {out_file}")


if __name__ == "__main__":
    asyncio.run(main())
