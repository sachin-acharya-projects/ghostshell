import sys
from typing import Literal

from colorama import Fore, Style, init

init(autoreset=True)

Severity = Literal["info", "success", "error", "warning", "debug"]

SEVERITY_MAPPING = {
    "info": (f"{Fore.CYAN}[*]{Style.RESET_ALL}", Fore.WHITE),
    "success": (f"{Fore.GREEN}[+]{Style.RESET_ALL}", Fore.LIGHTGREEN_EX),
    "error": (f"{Fore.RED}[-]{Style.RESET_ALL}", Fore.LIGHTRED_EX),
    "warning": (f"{Fore.YELLOW}[!]{Style.RESET_ALL}", Fore.LIGHTYELLOW_EX),
    "debug": (f"{Fore.MAGENTA}[#]{Style.RESET_ALL}", Fore.LIGHTMAGENTA_EX),
}


def log(message: str, severity: Severity = "info", heading: str = "") -> None:
    """
    Centralized logging function.

    Args:
        message (str): The message payload.
        severity (Severity): Type of message which dictates icon and color.
        heading (str): Optional bold heading.
    """
    is_gui = "--set-gui" in sys.argv
    symbol, body_color = SEVERITY_MAPPING.get(severity, SEVERITY_MAPPING["info"])

    heading_text = f"{Style.BRIGHT}{heading}{Style.RESET_ALL} " if heading else ""

    if is_gui:
        # GUI environments might not support ANSI colors parsing safely or might need stripping.
        # Assuming plain output or supported ansi.
        print(f"{symbol} {heading_text}{message}")
    else:
        # standard terminal output
        stream = sys.stderr if severity == "error" else sys.stdout
        stream.write(f"{symbol} {heading_text}{body_color}{message}{Style.RESET_ALL}\n")
