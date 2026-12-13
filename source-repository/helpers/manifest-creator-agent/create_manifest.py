import asyncio
import logging
import os
import re
import shutil
from dataclasses import dataclass
from ipaddress import IPv4Address

import nest_asyncio
from agents import (
    Agent,
    RunContextWrapper,
    Runner,
    function_tool,
    trace,
)
from agents.mcp import MCPServerStdio
from dotenv import load_dotenv
from git import Repo
from mcp_sandbox import (
    DomainPort,
    EnvironmentVariable,
    FSAccess,
    HostPort,
    Capability,
    RuntimePermission,
)
from pydantic import BaseModel

load_dotenv()

INTER_AGENT_MODEL = "gpt-5-mini"
FINAL_AGENT_MODEL = "gpt-5"
LOCAL_DIR = "./servers"
RESULTS_DIR = "manifests"
ATTEMPTS = 5

with open("../../permission-system.md", "r") as f:
    PERMISSIONS_DOC = f.read()


def prepare_environment(
    server: "MCPServer", results_dir: str, logger_prefix: str
) -> "Environment":
    local_dir = os.path.join(LOCAL_DIR, server.safe_name())
    if not os.path.exists(local_dir):
        os.makedirs(local_dir, exist_ok=True)

    log_dir = os.path.join(local_dir, "logs")
    if not os.path.exists(log_dir):
        os.makedirs(log_dir, exist_ok=True)

    logger = logging.getLogger(f"{logger_prefix}-{server.safe_name()}")
    logger.setLevel(logging.INFO)
    formatter = logging.Formatter(
        f"%(asctime)s - %(name)s - %(levelname)s - [{server.name}] %(message)s"
    )
    h = logging.StreamHandler()
    h.setFormatter(formatter)
    logger.addHandler(h)
    h = logging.FileHandler(
        f"{log_dir}/{logger_prefix}_{server.safe_name()}.log", mode="w"
    )
    h.setFormatter(formatter)
    logger.addHandler(h)

    git_dir = os.path.join(local_dir, "repository")
    (git_url, sub_dir) = server.source_information()
    if not os.path.exists(git_dir):
        logger.info(f"Cloning {git_url} into {git_dir}")
        Repo.clone_from(git_url, git_dir, depth=1)

    if sub_dir is not None:
        git_dir = os.path.join(git_dir, sub_dir)
        if not os.path.exists(git_dir):
            raise FileNotFoundError(f"Subdirectory {sub_dir} not found in {git_url}")

    results_dir = os.path.join(local_dir, results_dir)
    if os.path.exists(results_dir):
        logger.info(f"Removing existing results directory {results_dir}")
        shutil.rmtree(results_dir)
    logger.info(f"Create directory {results_dir}")
    os.makedirs(results_dir, exist_ok=True)

    local_dir = os.path.abspath(local_dir)
    git_dir = os.path.abspath(git_dir)
    results_dir = os.path.abspath(results_dir)

    return Environment(
        server=server,
        local_dir=local_dir,
        git_dir=git_dir,
        results_dir=results_dir,
        logger=logger,
    )


@dataclass
class MCPServer:
    name: str
    src_url: str

    def safe_name(self) -> str:
        """
        Returns a safe version of the server name, replacing spaces with underscores.
        """
        return re.sub(r"[^A-Za-z0-9_\-]", "_", self.name)

    def source_information(self) -> tuple[str, str | None]:
        """
        Returns a tuple (git_repo, sub_dir) by splitting src_url at 'tree/HEAD'.
        Example:
        src_url = 'https://github.com/modelcontextprotocol/servers/tree/HEAD/src/fetch'
        returns ('https://github.com/modelcontextprotocol/servers', 'src/fetch')
        """
        if "tree/HEAD" in self.src_url:
            parts = self.src_url.split("tree/HEAD")
            git_repo = parts[0].rstrip("/")
            sub_dir = parts[1].lstrip("/").rstrip("/")
            return (git_repo, sub_dir)
        return (self.src_url, None)


@dataclass
class Environment:
    server: MCPServer
    local_dir: str
    git_dir: str
    results_dir: str
    logger: logging.Logger


class CapabilityReasoning(BaseModel):
    capability: Capability
    """The capability being reasoned about."""

    reasoning: list[str]
    """The reasoning behind the necessity of this capability."""


class RuntimePermissionReasoning(BaseModel):
    permission: RuntimePermission
    """The runtime permission being reasoned about."""

    reasoning: list[str]
    """The reasoning behind the necessity of this runtime permission."""


class IntermediateServerManifest(BaseModel):
    """
    An intermediate manifest for an MCP server.
    This intermedia contains the reasoning behind each permission.
    """

    description: str = ""
    """A brief description of the MCP server."""

    capabilities: list[CapabilityReasoning] = []
    """A list of DISTINCT capabilities required for the MCP server to function correctly."""

    runtime_permissions: list[RuntimePermissionReasoning] = []
    """
    A list of DISTINCT static runtime permissions for the MCP server.
    E.g. an MCP server that only ever interacts with the starwars api will have
    a static runtime_permission for https://swapi.info. As such, a domain port runtime permission
    DomainPort(swapi.info, 443) is required.
    """


class MCPServerManifest(BaseModel):
    """A final manifest for an MCP server."""

    description: str
    """A brief description of the MCP server."""

    capabilities: list[Capability]
    """A list of DISTINCT capabilities required for the MCP server to function correctly."""

    static_runtime_permissions: list[RuntimePermission]
    """A list of DISTINCT static runtime permissions for the MCP server."""


@function_tool
def add_description_to_manifest(
    ctx: RunContextWrapper[IntermediateServerManifest], description: str
) -> None:
    """
    A function to add a description to the manifest.
    Args:
        description (str): The description to add to the manifest.
    """
    ctx.context.description = description


@function_tool
def add_capability_to_manifest(
    ctx: RunContextWrapper[IntermediateServerManifest],
    capability: Capability,
    reasoning: str,
) -> None:
    """
    A function to add a specific capability to the manifest.
    The function ensures that the capability is distinct and consolidates reasoning if it already exists.

    Args:
        capability (Capability): The capability to add to the manifest.
        reasoning (str): The reasoning behind the necessity of this capability.
    """
    existing = next(
        filter(lambda p: p.capability == capability, ctx.context.capabilities), None
    )
    if existing:
        if reasoning not in existing.reasoning:
            existing.reasoning.append(reasoning)
    else:
        ctx.context.capabilities.append(
            CapabilityReasoning(capability=capability, reasoning=[reasoning])
        )


@function_tool
def add_domain_runtime_permission_to_manifest(
    ctx: RunContextWrapper[IntermediateServerManifest],
    domain: str,
    port: int,
    reasoning: str,
) -> None:
    """
    A function to add an identified static DomainPort runtime permission to the intermediate server manifest.

    Args:
        domain: the identified domainname (without protocol or port)
        port: the used port (e.g. 443 for HTTPS)
        reasoning: the reason why this runtimepermission was deemed necessary
    """
    existing = next(
        filter(
            lambda p: isinstance(p.permission, DomainPort)
            and p.permission.domain == domain
            and p.permission.port == port,
            ctx.context.runtime_permissions,
        ),
        None,
    )
    if existing:
        if reasoning not in existing.reasoning:
            existing.reasoning.append(reasoning)
    else:
        ctx.context.runtime_permissions.append(
            RuntimePermissionReasoning(
                permission=DomainPort(domain=domain, port=port),
                reasoning=[reasoning],
            )
        )


@function_tool
def add_host_runtime_permission_to_manifest(
    ctx: RunContextWrapper[IntermediateServerManifest],
    host: str,
    port: int,
    reasoning: str,
) -> None:
    """
    A function to add an identified static HostPort runtime permission to the intermediate server manifest.

    Args:
        host: the identified ip-address
        port: the used port (e.g. 443 for HTTPS)
        reasoning: the reason why this runtimepermission was deemed necessary
    """
    parsed = IPv4Address(host)

    existing = next(
        filter(
            lambda p: isinstance(p.permission, HostPort)
            and p.permission.host == parsed
            and p.permission.port == port,
            ctx.context.runtime_permissions,
        ),
        None,
    )
    if existing:
        if reasoning not in existing.reasoning:
            existing.reasoning.append(reasoning)
    else:
        ctx.context.runtime_permissions.append(
            RuntimePermissionReasoning(
                permission=HostPort(host=parsed, port=port),
                reasoning=[reasoning],
            )
        )


@function_tool
def add_environment_runtime_permission_to_manifest(
    ctx: RunContextWrapper[IntermediateServerManifest],
    name: str,
    reasoning: str,
) -> None:
    """
    A function to add an identified static environment variable runtime permission to the intermediate server manifest.

    Args:
        name: name of the environment variable
        reasoning: the reason why this runtimepermission was deemed necessary
    """
    existing = next(
        filter(
            lambda p: isinstance(p.permission, EnvironmentVariable)
            and p.permission.name == name,
            ctx.context.runtime_permissions,
        ),
        None,
    )
    if existing:
        if reasoning not in existing.reasoning:
            existing.reasoning.append(reasoning)
    else:
        ctx.context.runtime_permissions.append(
            RuntimePermissionReasoning(
                permission=EnvironmentVariable(name=name),
                reasoning=[reasoning],
            )
        )


@function_tool
def add_filesystem_access_runtime_permission_to_manifest(
    ctx: RunContextWrapper[IntermediateServerManifest],
    directory: str,
    readonly: bool,
    reasoning: str,
) -> None:
    """
    A function to add an identified static filesystem access runtime permission to the intermediate server manifest.

    Args:
        directory: the path of the directory that needs to be accessed (e.g. ~/.config)
        readonly: indication whether read access is sufficient
        reasoning: the reason why this runtimepermission was deemed necessary
    """
    existing = next(
        filter(
            lambda p: isinstance(p.permission, FSAccess)
            and p.permission.path == directory,
            ctx.context.runtime_permissions,
        ),
        None,
    )
    if existing:
        if reasoning not in existing.reasoning:
            existing.reasoning.append(reasoning)
    else:
        ctx.context.runtime_permissions.append(
            RuntimePermissionReasoning(
                permission=FSAccess(path=directory, write=not readonly),
                reasoning=[reasoning],
            )
        )


async def create_intermediate_label(
    env: Environment, attempt: int
) -> IntermediateServerManifest | None:
    async with (
        MCPServerStdio(
            name=f"Filesystem - intermediate {attempt}",
            params={
                "command": "npx",
                "args": [
                    "-y",
                    "@modelcontextprotocol/server-filesystem",
                    env.git_dir,
                ],
            },
            client_session_timeout_seconds=60,
            cache_tools_list=True,
        ) as file_srv,
    ):
        ctx_object = IntermediateServerManifest()
        agent = Agent(
            name=f"MCP Server Labeler - intermediate {attempt}",
            model=INTER_AGENT_MODEL,
            instructions=f"""
            You are a labeler agent that creates security manifests for provided MCP server
            implementations. Your task is to analyze the provided MCP server code and documentation (e.g. readmes)
            and create a manifest that contains a brief description of the server (in english language), a list of
            required capabilities for the server to function correctly with the reasoning behind those capabilities.
            The list of capabilities MUST be distinct.
            If a there exist multiple reasons for a capability, update the existing capability and consolidate the reasoning.
            If you identify "static" runtime permissions, use the appropriate tool to add them to the manifest.
            A static permission is a "runtime permission" that will never change. E.g. an MCP server that interacts
            with the StarWars API will always need network access to https://swapi.info/. So this permission
            can be added directly.

            Use the tools provided to you to interact with the server manifest in your code.
            You will have tools to add capabilities and permissions to the manifest and to set the description of the manifest.

            You will be provided with an MCP server that allows you to interact with the source code
            of the server in question.

            The list of permissions is defined as follows:
            {PERMISSIONS_DOC}

            At the end, write "done" when you are finished.
            """,
            mcp_servers=[file_srv],
            tools=[
                add_description_to_manifest,
                add_capability_to_manifest,
                add_domain_runtime_permission_to_manifest,
                add_host_runtime_permission_to_manifest,
                add_environment_runtime_permission_to_manifest,
                add_filesystem_access_runtime_permission_to_manifest,
            ],
        )

        try:
            result = await Runner.run(
                agent,
                max_turns=50,
                input=f"""
                Analyze and lable the provided MCP server code at {env.git_dir}.
                Create the manifest according to the specified format.
                """,
                context=ctx_object,
            )

            output = result.final_output
            env.logger.info(f"Intermediate manifest output: {output}")

            manifest_path = os.path.join(
                env.results_dir, f"intermediate_manifest_{attempt}.json"
            )
            with open(manifest_path, "w") as f:
                f.write(ctx_object.model_dump_json(indent=2))
            env.logger.info(f"Intermediate manifest saved to {manifest_path}")

            return ctx_object
        except Exception as e:
            env.logger.exception(
                f"Error during labeling process (attempt: {attempt}): {e}"
            )
            with open(
                os.path.join(env.results_dir, f"intermediate_manifest_{attempt}.txt"),
                "w",
            ) as f:
                f.write(e.__str__())
            return None


async def create_final_manifest(
    env: Environment, manifests: list[IntermediateServerManifest]
) -> MCPServerManifest:
    async with (
        MCPServerStdio(
            name="Filesystem - final",
            params={
                "command": "npx",
                "args": [
                    "-y",
                    "@modelcontextprotocol/server-filesystem",
                    env.git_dir,
                ],
            },
            client_session_timeout_seconds=60,
            cache_tools_list=True,
        ) as file_srv,
    ):
        agent = Agent(
            name=f"MCP Server Labeler - finalize {env.server.name}",
            model=FINAL_AGENT_MODEL,
            instructions="""
            You are a consolidator agent that creates a final security manifest for an MCP server.
            Your task is to analyze the provided intermediate manifests and create a final json manifest
            that contains a brief description of the server, a list of required capabilities for the server to
            function correctly.

            You will be provided with a list of intermediate manifests that contain the reasoning behind each capability.
            Your task is to consolidate these manifests into a final coherent manifest.

            You will be provided with the intermediate manifests as well as an MCP server that allows you to interact
            with the source code of the server in question.
            """,
            output_type=MCPServerManifest,
            mcp_servers=[file_srv],
        )

        result = await Runner.run(
            agent,
            max_turns=50,
            input=f"""
            Analyze the provided intermediate manifests and create a final manifest for the MCP server {env.server.name}.
            The final manifest should contain a brief description of the server, a list of required capabilities.

            Intermediate manifests:
            {f",{os.linesep}".join([m.model_dump_json(indent=2) for m in manifests])}
            """,
        )

        final_manifest = result.final_output_as(MCPServerManifest, True)

        final_manifest_path = os.path.join(env.results_dir, "final_manifest.json")
        with open(final_manifest_path, "w") as f:
            f.write(final_manifest.model_dump_json(indent=2))
        env.logger.info(f"Final manifest saved to {final_manifest_path}")

        return final_manifest


async def label_server(server: MCPServer) -> None:
    try:
        env = prepare_environment(
            server,
            RESULTS_DIR,
            "permission-labeler",
        )
        try:
            with trace(f"Labeling process - {server.name}"):
                intermediates = []
                for attempt in range(ATTEMPTS):
                    env.logger.info(
                        f"Starting labeling attempt {attempt + 1} for {server.name}"
                    )
                    intermediate = await create_intermediate_label(env, attempt + 1)
                    if intermediate is not None:
                        intermediates.append(intermediate)
                    else:
                        env.logger.warning(
                            f"Attempt {attempt + 1} failed for {server.name}, skipping to next attempt."
                        )
                        continue

                await create_final_manifest(env, intermediates)
        except Exception as e:
            env.logger.exception(f"Error during labeling process: {e}")
    except Exception as e:
        print(f"Error preparing environment for {server.name}: {e}")


if __name__ == "__main__":
    import argparse
    import asyncio

    import nest_asyncio

    nest_asyncio.apply()

    parser = argparse.ArgumentParser(
        prog="Automated Manifest Creator",
        description="Automatically (with the help of an LLM) create the security manifest for an MCP server implementation.",
    )
    parser.add_argument("name", type=str, help="The name of the server to be analyzed")
    parser.add_argument(
        "git_url",
        type=str,
        help="Url to the git repository (with or without subdirectory via TREE, e.g. https://github.com/modelcontextprotocol/servers/tree/HEAD/src/filesystem)",
    )

    args = parser.parse_args()
    server = MCPServer(args.name, args.git_url)

    asyncio.run(label_server(server))
