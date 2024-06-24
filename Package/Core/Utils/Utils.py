from typing import List, Tuple

__all__ = [
    "SERVER_ONLY_COMMANDS",
    "CLIENT_SPECIFIC_COMMANDS",
    "APP_SPECIFIC_COMMANDS",
    "UNIVERSAL_COMMANDS",
    
    "autoComplete",
    "MOD_IDENTIFIER",
    "CUSTOM_ALIASES"
]

# ? Commands to manipulate console on server side.
SERVER_ONLY_COMMANDS: Tuple[str] = (
    "echo",
    "clear",
    "cls",
    "clean",
    "help",
    "target endpoint",
)
# ? Commands to sent to client side (Special Commands)
CLIENT_SPECIFIC_COMMANDS: Tuple[str] = ("pwd", "cd")
# ? Custom Command with self-defined functionality to send to client.
APP_SPECIFIC_COMMANDS: Tuple[str] = ("Browser-Password", "List-WiFi", "Get-WiFi")
# ? Commands to execute both side.
UNIVERSAL_COMMANDS: Tuple[str] = ("exit",)


AGGREGRATE_COMMAND: List[str] = [
    *SERVER_ONLY_COMMANDS,
    *CLIENT_SPECIFIC_COMMANDS,
    *APP_SPECIFIC_COMMANDS,
    *UNIVERSAL_COMMANDS,
    *list(
        map(lambda x: "!" + x, SERVER_ONLY_COMMANDS)
    ),  # ? This will only be executed on client side
]


def autoComplete(text, state):
    matches = [option for option in AGGREGRATE_COMMAND if option.startswith(text)]
    return matches[state] if state < len(matches) else None


MOD_IDENTIFIER: dict[str, str] = {
    "success": "x-success",
    "error": "x-error",
    "exited": "x-exited",
}
CUSTOM_ALIASES: list[str] = ["cd", "pwd", "rm", "del", "rmdir", "rmdir -r"]
