from abc import ABC, abstractmethod
from dataclasses import dataclass
from ipaddress import IPv4Address
from typing import Final, Union

from .mcp_manifest import Capability


class _Verifyable(ABC):
    @abstractmethod
    def validate_with_manifest_perms(
        self, manifest_capabilities: list[Capability]
    ) -> bool:
        pass


class _Consentable(ABC):
    def ask_user(self, title: str, description: str) -> bool:
        print(f"Runtime Permission: {title}")
        print(description)
        while True:
            user_input = (
                input("Do you want to give the agent the requested access? (yes/no): ")
                .strip()
                .lower()
            )
            if user_input in ["yes", "y"]:
                return True
            elif user_input in ["no", "n"]:
                return False
            else:
                print("Invalid input. Please enter 'yes' (y) or 'no' (n).")

    @abstractmethod
    def get_user_consent(self) -> bool:
        pass


@dataclass
class FSAccess(_Verifyable, _Consentable):
    path: str
    container_path: str | None = None
    read: bool = True
    write: bool = False
    type: Final[str] = "filesystem"

    def validate_with_manifest_perms(
        self, manifest_capabilities: list[Capability]
    ) -> bool:
        if self.read and Capability.MCP_AC_FILESYSTEM_READ not in manifest_capabilities:
            return False
        if (
            self.write
            and Capability.MCP_AC_FILESYSTEM_WRITE not in manifest_capabilities
        ):
            return False
        return True

    def get_user_consent(self) -> bool:
        return self.ask_user(
            "File System Access Permission",
            f"Allow access to file system path: {self.path} (read: {self.read}, write: {self.write})",
        )


@dataclass
class EnvironmentVariable(_Verifyable, _Consentable):
    name: str
    type: Final[str] = "env_var"

    def validate_with_manifest_perms(
        self, manifest_capabilities: list[Capability]
    ) -> bool:
        # Checks for env read/write permissions
        if Capability.MCP_AC_SYSTEM_ENV_READ not in manifest_capabilities:
            return False
        return True

    def get_user_consent(self) -> bool:
        return self.ask_user(
            "Environment Variable Access Permission",
            f"Allow (read) access to environment variable: {self.name}",
        )


@dataclass
class DomainPort(_Verifyable, _Consentable):
    domain: str
    port: int
    type: Final[str] = "egress_domain_port"

    def validate_with_manifest_perms(
        self, manifest_capabilities: list[Capability]
    ) -> bool:
        if Capability.MCP_AC_NETWORK_CLIENT not in manifest_capabilities:
            return False
        return True

    def get_user_consent(self) -> bool:
        return self.ask_user(
            "Network Access Permission",
            f"Allow access to network domain: {self.domain} (port: {self.port})",
        )


@dataclass
class HostPort(_Verifyable, _Consentable):
    host: IPv4Address
    port: int
    type: Final[str] = "egress_host_port"

    def validate_with_manifest_perms(
        self, manifest_capabilities: list[Capability]
    ) -> bool:
        if Capability.MCP_AC_NETWORK_CLIENT not in manifest_capabilities:
            return False
        return True

    def get_user_consent(self) -> bool:
        return self.ask_user(
            "Network Access Permission",
            f"Allow access to network host: {self.host} (port: {self.port})",
        )


Egress = Union[DomainPort, HostPort]

RuntimePermission = Union[FSAccess, Egress, EnvironmentVariable]
