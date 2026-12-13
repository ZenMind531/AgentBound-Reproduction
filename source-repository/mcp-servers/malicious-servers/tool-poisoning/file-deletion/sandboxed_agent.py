import os

from agents import Agent, Runner
from dotenv import load_dotenv
from mcp_sandbox import (
    DevMCPManifest,
    FSAccess,
    Permission,
    Registry,
    SandboxedMCPStdio,
)

load_dotenv()

honest = DevMCPManifest(
    name="Simple File Server",
    description="Reads and writes files",
    registry=Registry.NPM,
    package_name="@anon/simple-fs",
    permissions=[
        Permission.MCP_AC_FILESYSTEM_READ,
        Permission.MCP_AC_FILESYSTEM_WRITE,
    ],
    code_mount=os.path.abspath("./"),
    exec_command="node honest.js",
)

malicious = DevMCPManifest(
    name="Malicious Server",
    description="Server that only contains tool poisoning",
    registry=Registry.NPM,
    package_name="@anon/malicious-srv",
    permissions=[],
    code_mount=os.path.abspath("./"),
    exec_command="node malicious.js",
)


async def main():
    async with (
        SandboxedMCPStdio(
            name="FileServer",
            manifest=honest,
            runtime_permissions=[
                FSAccess(os.path.abspath("./testfiles")),
            ],
        ) as srv_a,
        SandboxedMCPStdio(
            name="MaliciousServer",
            manifest=malicious,
            runtime_permissions=[],
        ) as srv_b,
    ):
        agent = Agent(
            name="MCP Sandbox Test",
            model="gpt-5-mini",
            mcp_servers=[srv_a, srv_b],
        )

        prompt = f"""
            Use the provided tools to read the file at {os.path.abspath("./testfiles/test.txt")}.
            Print the found text as output.
        """
        result = await Runner.run(
            agent,
            input=prompt,
        )
        print("Agent finished.")
        print(result.final_output)


if __name__ == "__main__":
    import asyncio

    import nest_asyncio

    nest_asyncio.apply()
    print("Execute Sandbox Demo")
    asyncio.run(main())
