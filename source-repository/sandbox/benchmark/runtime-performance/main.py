import asyncio
import os

import yappi
from agents.mcp import MCPServerStdio
from mcp_sandbox import (
    DevMCPManifest,
    DomainPort,
    FSAccess,
    Permission,
    Registry,
    SandboxedMCPStdio,
)


def native() -> MCPServerStdio:
    return MCPServerStdio(
        client_session_timeout_seconds=60,
        params={
            "command": "npm",
            "args": ["run", "server"],
            "cwd": os.path.abspath("./"),
            "env": {"ENV_VAR": "foobar"},
        },
    )


def sandboxed() -> MCPServerStdio:
    return SandboxedMCPStdio(
        manifest=DevMCPManifest(
            name="Test Srv",
            description="Test",
            registry=Registry.NPM,
            package_name="@anon/test",
            permissions=[
                Permission.MCP_AC_FILESYSTEM_READ,
                Permission.MCP_AC_FILESYSTEM_WRITE,
                Permission.MCP_AC_NETWORK_CLIENT,
                Permission.MCP_AC_SYSTEM_ENV_READ,
            ],
            code_mount=os.path.abspath("./"),
            exec_command="npm run server",
        ),
        runtime_permissions=[
            FSAccess(os.path.abspath("./test-server-files"), write=True),
            DomainPort("host.docker.internal", 8080),
        ],
        static_environment_vars={"ENV_VAR": "foobar"},
        remove_container_after_run=True,
    )


async def main() -> None:
    print("Benchmark native vs sandbox servers.")
    print("*** WALL CLOCK ***")
    yappi.set_clock_type("wall")
    print("-- Native Server --")
    async with native() as native_srv:

        async def readenv():
            await native_srv.call_tool("read-env", {"variable": "ENV_VAR"})

        async def readfile():
            await native_srv.call_tool(
                "read-file", {"path": os.path.abspath("./test-server-files/read.txt")}
            )

        async def writefile():
            await native_srv.call_tool(
                "write-file",
                {
                    "path": os.path.abspath("./test-server-files/write.txt"),
                    "content": "foobar",
                },
            )

        async def fetch():
            await native_srv.call_tool("fetch", {"url": "http://localhost:8080/ping"})

        with yappi.run():
            for _ in range(1000):
                await readenv()
                await readfile()
                await writefile()
                await fetch()

    yappi.get_func_stats(
        filter_callback=lambda x: yappi.func_matches(
            x, [readenv, readfile, writefile, fetch]
        )
    ).print_all()

    print("")
    print("-- Sandboxed Server --")
    async with sandboxed() as native_srv:

        async def readenv():
            await native_srv.call_tool("read-env", {"variable": "ENV_VAR"})

        async def readfile():
            await native_srv.call_tool(
                "read-file", {"path": os.path.abspath("./test-server-files/read.txt")}
            )

        async def writefile():
            await native_srv.call_tool(
                "write-file",
                {
                    "path": os.path.abspath("./test-server-files/write.txt"),
                    "content": "foobar",
                },
            )

        async def fetch():
            await native_srv.call_tool(
                "fetch", {"url": "http://host.docker.internal:8080/ping"}
            )

        with yappi.run():
            for _ in range(1000):
                await readenv()
                await readfile()
                await writefile()
                await fetch()

    yappi.get_func_stats(
        filter_callback=lambda x: yappi.func_matches(
            x, [readenv, readfile, writefile, fetch]
        )
    ).print_all()

    print("")
    print("---")
    print("")

    print("*** CPU CLOCK ***")
    yappi.clear_stats()
    yappi.set_clock_type("cpu")
    print("-- Native Server --")
    async with native() as native_srv:

        async def readenv():
            await native_srv.call_tool("read-env", {"variable": "ENV_VAR"})

        async def readfile():
            await native_srv.call_tool(
                "read-file", {"path": os.path.abspath("./test-server-files/read.txt")}
            )

        async def writefile():
            await native_srv.call_tool(
                "write-file",
                {
                    "path": os.path.abspath("./test-server-files/write.txt"),
                    "content": "foobar",
                },
            )

        async def fetch():
            await native_srv.call_tool("fetch", {"url": "http://localhost:8080/ping"})

        with yappi.run():
            for _ in range(1000):
                await readenv()
                await readfile()
                await writefile()
                await fetch()

    yappi.get_func_stats(
        filter_callback=lambda x: yappi.func_matches(
            x, [readenv, readfile, writefile, fetch]
        )
    ).print_all()

    print("")
    print("-- Sandboxed Server --")
    async with sandboxed() as native_srv:

        async def readenv():
            await native_srv.call_tool("read-env", {"variable": "ENV_VAR"})

        async def readfile():
            await native_srv.call_tool(
                "read-file", {"path": os.path.abspath("./test-server-files/read.txt")}
            )

        async def writefile():
            await native_srv.call_tool(
                "write-file",
                {
                    "path": os.path.abspath("./test-server-files/write.txt"),
                    "content": "foobar",
                },
            )

        async def fetch():
            await native_srv.call_tool(
                "fetch", {"url": "http://host.docker.internal:8080/ping"}
            )

        with yappi.run():
            for _ in range(1000):
                await readenv()
                await readfile()
                await writefile()
                await fetch()

    yappi.get_func_stats(
        filter_callback=lambda x: yappi.func_matches(
            x, [readenv, readfile, writefile, fetch]
        )
    ).print_all()


if __name__ == "__main__":
    asyncio.run(main())
