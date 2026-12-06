from dataclasses import dataclass
from enum import Enum
from typing import List

__all__ = [
    "CommandID",
    "Command",
    "SERVER_COMMANDS",
    "APP_COMMANDS",
    "CLIENT_COMMANDS",
    "UNIVERSAL_COMMANDS",
    "get_all_commands",
    "find_command",
]


class CommandID(str, Enum):
    """Canonical string IDs for every command — use these instead of raw literals."""

    # Server-side
    ECHO = "echo"
    CLEAR = "clear"
    CLS = "cls"
    CLEAN = "clean"
    PTY = "pty"
    HELP = "help"
    TARGET_ENDPOINT = "target endpoint"
    SESSIONS = "sessions"
    SESSION = "session"
    CLOSE = "close"
    KILL = "kill"

    # App / payload
    GET_PASSWORDS = "get-passwords"
    GET_BROWSER_DATA = "get-browser"
    GET_HISTORY = "get-history"
    GET_COOKIES = "get-cookies"
    GET_BROWSER_ALL = "get-browser-all"
    LIST_WIFI = "list-wifi"
    GET_WIFI = "get-wifi"

    # Client-native
    PWD = "pwd"
    CD = "cd"

    # Universal
    EXIT = "exit"


@dataclass(frozen=True)
class Command:
    id: CommandID
    prefix: str
    description: str
    usage: str = ""

    @property
    def name(self) -> str:
        return str(self.id.value)

    def full_usage(self) -> str:
        """Returns the full command invocation string for help display."""
        base = f"{self.prefix}{self.name}"
        return f"{base} {self.usage}" if self.usage else base


SERVER_COMMANDS: List[Command] = [
    Command(
        CommandID.ECHO,
        ":",
        "Echo text, optionally redirect to file",
        "<text> [> file | >> file]",
    ),
    Command(CommandID.CLEAR, ":", "Clear the terminal screen"),
    Command(CommandID.CLS, ":", "Clear the terminal screen"),
    Command(CommandID.CLEAN, ":", "Wipe terminal with blank lines"),
    Command(CommandID.PTY, ":", "Enter interactive PTY shell session"),
    Command(CommandID.HELP, ":", "Show this help menu"),
    Command(CommandID.TARGET_ENDPOINT, ":", "Show connected client IP and port"),
    Command(CommandID.SESSIONS, ":", "List all connected clients"),
    Command(CommandID.SESSION, ":", "Switch to an active client", "<id>"),
    Command(
        CommandID.CLOSE,
        ":",
        "Terminate all clients and shutdown server or terminate specific client",
        "[<id>]",
    ),
    Command(CommandID.KILL, ":", "Alias for :close <id>", "<id>"),
]

_BROWSER_FLAGS = "[--browsers <csv>] [--output <file>] [--additional-paths <paths>]"

APP_COMMANDS: List[Command] = [
    Command(
        CommandID.GET_PASSWORDS,
        "@",
        "Extract and save browser passwords from client",
        _BROWSER_FLAGS,
    ),
    Command(
        CommandID.GET_BROWSER_DATA,
        "@",
        "Interactively extract browser data (passwords, history, cookies)",
        _BROWSER_FLAGS,
    ),
    Command(CommandID.GET_HISTORY, "@", "Extract browser history", _BROWSER_FLAGS),
    Command(CommandID.GET_COOKIES, "@", "Extract browser cookies", _BROWSER_FLAGS),
    Command(CommandID.GET_BROWSER_ALL, "@", "Extract all browser data", _BROWSER_FLAGS),
    Command(CommandID.LIST_WIFI, "@", "List saved Wi-Fi network profiles on client"),
    Command(CommandID.GET_WIFI, "@", "Retrieve the key for a specific SSID", "<ssid>"),
]

CLIENT_COMMANDS: List[Command] = [
    Command(CommandID.PWD, "", "Print working directory on client"),
    Command(CommandID.CD, "", "Change directory on client", "<path>"),
]

UNIVERSAL_COMMANDS: List[Command] = [
    Command(CommandID.EXIT, "", "Gracefully end the session"),
]

ALL_COMMAND_GROUPS = (
    SERVER_COMMANDS,
    APP_COMMANDS,
    CLIENT_COMMANDS,
    UNIVERSAL_COMMANDS,
)


def get_all_commands() -> List[str]:
    """Returns prefix+name strings for autocomplete."""
    return [f"{cmd.prefix}{cmd.name}" for group in ALL_COMMAND_GROUPS for cmd in group]


def find_command(full_name: str) -> Command | None:
    """Look up a Command by its full name (with prefix) across all groups."""
    for group in ALL_COMMAND_GROUPS:
        for cmd in group:
            if f"{cmd.prefix}{cmd.name}" == full_name:
                return cmd
            if cmd.name == full_name and not cmd.prefix:  # client/universal commands
                return cmd
    return None
