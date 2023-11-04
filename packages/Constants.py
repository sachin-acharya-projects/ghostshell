SERVER_INTERNAL_COMMAND: list[str] = ['echo', 'clear', 'cls', 'clean', 'help', 'target']
CLIENT_INTERNAL_COMMAND: list[str] = ['exit', 'clean']
MOD_IDENTIFIER: dict[str] = {
    "success": "x-success",
    "error": "x-error"
}
CUSTOM_ALIASES: list[str] = [
    'cd', 'pwd',
    'rm', 'del',
    'rmdir', 'rmdir -r'
]