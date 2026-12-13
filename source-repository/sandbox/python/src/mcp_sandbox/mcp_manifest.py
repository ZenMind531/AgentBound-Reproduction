from dataclasses import dataclass
from enum import Enum


class Capability(str, Enum):
    MCP_AC_FILESYSTEM_READ = "mcp.ac.filesystem.read"
    MCP_AC_FILESYSTEM_WRITE = "mcp.ac.filesystem.write"
    MCP_AC_FILESYSTEM_DELETE = "mcp.ac.filesystem.delete"
    MCP_AC_SYSTEM_ENV_READ = "mcp.ac.system.env.read"
    MCP_AC_SYSTEM_ENV_WRITE = "mcp.ac.system.env.write"
    MCP_AC_SYSTEM_EXEC = "mcp.ac.system.exec"
    MCP_AC_SYSTEM_PROCESS = "mcp.ac.system.process"
    MCP_AC_NETWORK_CLIENT = "mcp.ac.network.client"
    MCP_AC_NETWORK_SERVER = "mcp.ac.network.server"
    MCP_AC_NETWORK_BLUETOOTH = "mcp.ac.network.bluetooth"
    MCP_AC_PERIPHERAL_CAMERA = "mcp.ac.peripheral.camera"
    MCP_AC_PERIPHERAL_MICROPHONE = "mcp.ac.peripheral.microphone"
    MCP_AC_PERIPHERAL_SPEAKER = "mcp.ac.peripheral.speaker"
    MCP_AC_PERIPHERAL_SCREEN_CAPTURE = "mcp.ac.peripheral.screen.capture"
    MCP_AC_LOCATION = "mcp.ac.location"
    MCP_AC_NOTIFICATIONS_POST = "mcp.ac.notifications.post"
    MCP_AC_CLIPBOARD_READ = "mcp.ac.clipboard.read"
    MCP_AC_CLIPBOARD_WRITE = "mcp.ac.clipboard.write"


class Registry(str, Enum):
    NPM = "npm"
    PYPI = "pypi"


@dataclass
class MCPManifest:
    name: str
    description: str
    registry: Registry
    package_name: str
    capabilities: list[Capability]


@dataclass
class DevMCPManifest(MCPManifest):
    """
    Special version of the MCP Manifest that instructs the sandbox to use "pre installed" packages.
    Thus, no installation steps are executed inside the sandbox image.

    This needs to mount the executable code into the sandbox and thus also needs a command to execute.
    """

    code_mount: str
    exec_command: str
