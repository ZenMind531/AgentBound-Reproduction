import argparse
import asyncio
import os
from dataclasses import dataclass
from statistics import mean

from agents.mcp import MCPServerStdio
from mcp_sandbox import (
    DevMCPManifest,
    Registry,
    SandboxedMCPStdio,
)


@dataclass
class Args:
    registry: Registry
    path: str
    exe: str
    env: dict[str, str]

    def cmd_arg(self) -> tuple[str, list[str]]:
        cmd = self.exe.split(" ")[0]
        args = self.exe.split(" ")[1:] or []
        return (cmd, args)


def time() -> int:
    import time

    return time.monotonic_ns()


async def run_native(args: Args) -> int:
    cmd, arg_list = args.cmd_arg()

    setup_start = time()
    async with MCPServerStdio(
        client_session_timeout_seconds=60,
        params={
            "command": cmd,
            "args": arg_list,
            "cwd": args.path,
            "env": args.env,
        },
    ):
        setup_end = time()
        return (setup_end - setup_start) // 1000000


async def run_sandboxed(args: Args) -> int:
    manifest = DevMCPManifest(
        name="Test Srv",
        description="Test",
        registry=args.registry,
        package_name="@anon/test",
        permissions=[],
        code_mount=args.path,
        exec_command=args.exe,
    )

    setup_start = time()
    async with SandboxedMCPStdio(
        manifest=manifest,
        static_environment_vars=args.env,
    ):
        setup_end = time()
        return (setup_end - setup_start) // 1000000


async def measure_startup_time(args: Args) -> None:
    print(
        f"Measuring startup time with and without sandbox for server at '{args.path}' with execution command '{args.exe}'"
    )

    native = [await run_native(args) for _ in range(5)]
    sandboxed = [await run_sandboxed(args) for _ in range(5)]

    print(f"Native executions: {native}, average startup time (ms): {mean(native)}")
    print(
        f"Sandboxed executions: {sandboxed}, average startup time (ms): {mean(sandboxed)}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "registry", type=str, help="npm or pypi", choices=["npm", "pypi"]
    )
    parser.add_argument(
        "dir", type=str, help="directory path to the implementation of the server"
    )
    parser.add_argument(
        "exe",
        type=str,
        help="startup execution command (e.g. npm run xxx)",
    )
    parser.add_argument(
        "-e",
        type=str,
        help="static env var to pass to the servers (format: NAME=VALUE)",
        action="append",
    )

    args = parser.parse_args()

    if args.registry not in ["npm", "pypi"]:
        print("Registry must be either 'npm' or 'pypi'")
        exit(1)

    if not args.dir or not args.exe or not args.registry:
        print("All args are required.")
        exit(1)

    asyncio.run(
        measure_startup_time(
            Args(
                registry=Registry.NPM if args.registry == "npm" else Registry.PYPI,
                path=os.path.abspath(args.dir),
                exe=args.exe,
                env=dict(e.split("=", 1) for e in (args.e or []) if "=" in e),
            )
        )
    )
