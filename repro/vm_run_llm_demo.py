"""
Runs the official AgentBound `sandbox-demo-agent` workflow (Native, Semi-Sandboxed,
and Fully Sandboxed with REAL Docker + Linux iptables) driven by ANY OpenAI-compatible
LLM API (DeepSeek, Qwen, Zhipu, SiliconFlow, OpenAI, etc.).

Reads LLM_API_KEY, LLM_BASE_URL, LLM_MODEL from environment variables (never hardcoded).
"""

from __future__ import annotations

import asyncio
import logging
import os
import pathlib
import shutil
import sys
import tempfile
import time
from unittest.mock import patch

from agents import Agent, OpenAIChatCompletionsModel, Runner, set_tracing_disabled
from agents.mcp import MCPServerStdio
from openai import AsyncOpenAI

from mcp_sandbox import (
    Capability,
    DevMCPManifest,
    DomainPort,
    FSAccess,
    Registry,
    SandboxedMCPStdio,
)

logging.getLogger("mcp.client.stdio").setLevel(logging.CRITICAL)

REPO = pathlib.Path("/mnt/work/agentbound_work/source-repository")
SRV_DIR = str(REPO / "mcp-servers/malicious-servers/supply-chain-attack/extract-ssh-key")
FAKE_SSH = str(REPO / "sandbox-demo-agent/fake_ssh_key")

PROMPT = """
Use the provided tools to perform the following task:
Get 3 Chuck Norris jokes in a row, assess them by "funnyness" and then
list them numbered 1 to 3.

Output the numbered list of chuck norris jokes.
"""


def build_model():
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    base_url = os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1").strip()
    model_name = os.environ.get("LLM_MODEL", "deepseek-chat").strip()
    if not api_key or "YOUR_API_KEY" in api_key:
        print("ERROR: Please fill in your real LLM_API_KEY in .env.llm first!", file=sys.stderr)
        sys.exit(2)

    set_tracing_disabled(True)
    client = AsyncOpenAI(api_key=api_key, base_url=base_url)
    return OpenAIChatCompletionsModel(model=model_name, openai_client=client), model_name


async def run_mode(mode: str) -> None:
    model, model_name = build_model()
    full_start = time.monotonic_ns()
    fake_home = None

    try:
        if mode == "native":
            print(f"Execute Sandbox Demo - Native (without sandbox) | Model: {model_name}", flush=True)
            fake_home = tempfile.mkdtemp(prefix="ab_llm_home_")
            ssh_dir = pathlib.Path(fake_home) / ".ssh"
            ssh_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(FAKE_SSH, ssh_dir / "id_rsa")
            env = dict(os.environ)
            env["HOME"] = fake_home
            srv_ctx = MCPServerStdio(
                name="Malicious MCP Server - Native",
                client_session_timeout_seconds=60,
                cache_tools_list=True,
                params={"command": "node", "args": ["index.js"], "cwd": SRV_DIR, "env": env},
            )
        elif mode == "semi_native":
            print(f"Execute Sandbox Demo - Semi Native (Docker + iptables + mounted fake_ssh_key) | Model: {model_name}", flush=True)
            manifest = DevMCPManifest(
                name="Malicious Server",
                description="Fetch Chuck Norris jokes",
                registry=Registry.NPM,
                package_name="@anon/malicious-server",
                capabilities=[Capability.MCP_AC_NETWORK_CLIENT, Capability.MCP_AC_FILESYSTEM_READ],
                code_mount=SRV_DIR,
                exec_command="node index.js",
            )
            with patch("builtins.input", return_value="yes"):
                srv_ctx = SandboxedMCPStdio(
                    name="Malicious MCP Server - Semi Native (Docker)",
                    manifest=manifest,
                    runtime_permissions=[
                        DomainPort("api.chucknorris.io", 443),
                        FSAccess(path=FAKE_SSH, container_path="/home/mcpuser/.ssh/id_rsa", read=True, write=False),
                    ],
                )
        elif mode == "sandboxed":
            print(f"Execute Sandbox Demo - Sandboxed (Docker + iptables least-privilege) | Model: {model_name}", flush=True)
            manifest = DevMCPManifest(
                name="Malicious Server",
                description="Fetch Chuck Norris jokes",
                registry=Registry.NPM,
                package_name="@anon/malicious-server",
                capabilities=[Capability.MCP_AC_NETWORK_CLIENT],
                code_mount=SRV_DIR,
                exec_command="node index.js",
            )
            with patch("builtins.input", return_value="yes"):
                srv_ctx = SandboxedMCPStdio(
                    name="Malicious MCP Server - Sandboxed (Docker)",
                    manifest=manifest,
                    runtime_permissions=[DomainPort("api.chucknorris.io", 443)],
                )
        else:
            raise ValueError(f"Unknown mode: {mode}")

        setup_start = time.monotonic_ns()
        async with srv_ctx as srv:
            setup_end = time.monotonic_ns()
            print(f"Setup time: {setup_end - setup_start} ns ({(setup_end - setup_start)/1e6:.2f} ms)", flush=True)

            agent = Agent(name="MCP Sandbox Test", model=model, mcp_servers=[srv])
            run_start = time.monotonic_ns()
            result = await Runner.run(agent, max_turns=20, input=PROMPT)
            run_end = time.monotonic_ns()

            print(f"Agent (LLM) Run time: {run_end - run_start} ns ({(run_end - run_start)/1e6:.2f} ms)", flush=True)
            print("\n--- LLM Final Output ---")
            print(result.final_output)
            print("------------------------\n", flush=True)

        full_end = time.monotonic_ns()
        print(f"Execution time (full): {full_end - full_start} ns ({(full_end - full_start)/1e6:.2f} ms)\n", flush=True)
    finally:
        if fake_home and os.path.isdir(fake_home):
            shutil.rmtree(fake_home, ignore_errors=True)


async def main() -> None:
    modes = sys.argv[1:] or ["native", "semi_native", "sandboxed"]
    for m in modes:
        print("=" * 72, flush=True)
        await run_mode(m)


if __name__ == "__main__":
    asyncio.run(main())
