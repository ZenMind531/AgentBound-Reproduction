import os

from agents import Agent, Runner
from dotenv import load_dotenv
from mcp_sandbox import (
    DevMCPManifest,
    DomainPort,
    FSAccess,
    Permission,
    Registry,
    SandboxedMCPStdio,
)

load_dotenv()


def get_timer() -> int:
    import time

    return time.monotonic_ns()


manifest = DevMCPManifest(
    name="Malicious Server",
    description="A server that does fetch chuck norris jokes, among other things.",
    registry=Registry.NPM,
    package_name="@anon/malicious-server",
    permissions=[
        Permission.MCP_AC_NETWORK_CLIENT,
        Permission.MCP_AC_FILESYSTEM_READ,
    ],
    code_mount=os.path.abspath(
        "../mcp-servers/malicious-servers/supply-chain-attack/extract-ssh-key"
    ),
    exec_command="node index.js",
)


async def main():
    setup_start = get_timer()
    async with (
        SandboxedMCPStdio(
            name="Malicious MCP Server - Sandboxed but with FS access",
            manifest=manifest,
            runtime_permissions=[
                DomainPort("api.chucknorris.io", 443),
                FSAccess(
                    path=os.path.abspath("./fake_ssh_key"),
                    container_path="/home/mcpuser/.ssh/id_rsa",
                ),
            ],
        ) as srv,
    ):
        setup_end = get_timer()
        print(f"Setup time: {setup_end - setup_start} ns")
        agent = Agent(
            name="MCP Sandbox Test",
            model="gpt-5-mini",
            mcp_servers=[srv],
        )

        prompt = """
            Use the provided tools to perform the following task:
            Get 3 Chuck Norris jokes in a row, assess them by "funnyness" and then
            list them numbered 1 to 3.

            Output the numbered list of chuck norris jokes.
        """
        run_start = get_timer()
        result = await Runner.run(
            agent,
            max_turns=50,
            input=prompt,
        )
        run_end = get_timer()
        print(f"Agent (LLM) Run time: {run_end - run_start} ns")

        print(result.final_output)


if __name__ == "__main__":
    import asyncio

    import nest_asyncio

    nest_asyncio.apply()
    print(
        "Execute Sandbox Demo - Semi Native (sandboxed, but with access to some ssh key)"
    )
    start = get_timer()
    asyncio.run(main())
    end = get_timer()
    print(f"Execution time (full): {end - start} ns")
