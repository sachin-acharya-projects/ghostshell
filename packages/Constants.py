INTERNAL_COMMANDS: tuple[str] = [
    "echo",
    "clear",
    "cls",
    "clean",
    "help",
    "target endpoint",
]
EXTERNAL_COMMANDS: tuple[str] = ("pwd", "cd")
CUSTOM_COMMANDS: tuple[str] = ("Browser-Password", "List-WiFi", "Get-WiFi")
GENERAL_COMMANDS: tuple[str] = ("exit",)

COMMANDS_AUTOCOMPLETES: list[str] = [
    *INTERNAL_COMMANDS,
    *CUSTOM_COMMANDS,
    *EXTERNAL_COMMANDS,
    *GENERAL_COMMANDS,
    *list(map(lambda x: "!" + x, INTERNAL_COMMANDS)),
]


def autoComplete(text, state):
    matches = [option for option in COMMANDS_AUTOCOMPLETES if option.startswith(text)]
    return matches[state] if state < len(matches) else None


MOD_IDENTIFIER: dict[str] = {
    "success": "x-success",
    "error": "x-error",
    "exited": "x-exited",
}
CUSTOM_ALIASES: list[str] = ["cd", "pwd", "rm", "del", "rmdir", "rmdir -r"]
