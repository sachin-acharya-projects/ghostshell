from abc import ABC, abstractmethod
from typing import Literal
from colorama import Fore, init
import socket
import sys
init(autoreset=True)

__all__ = ['TCPParent']


class TCPParent(ABC):
    def __init__(self, IP: str, PORT: int) -> None:
        self.__IP = IP
        self.__PORT = int(PORT) if isinstance(PORT, str) else PORT

        self.__socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.__socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    @abstractmethod
    def listen(self) -> None:
        "Start Listening to the socket events"
        raise NotImplementedError(
            "Abstract Method must be redeclared within the child class.")

    @abstractmethod
    def close(self) -> None:
        raise NotImplementedError(
            "Abstract Method must be redeclared within the child class.")

    def terminalClean(self, mode: Literal['clean', 'clear']) -> None:
        if mode == 'clean':
            print(f"\033c", end="")
        else:
            print(f"\033[2J\033[150000A", end="")

    def __getTerminalString(self, username: str, hostname: str, name: str = "HackSploit", currentDir: str = "~"):
        "For ServerSide Terminal"
        return f"┌──\033[1;34m({username}@{hostname})\033[1;37m - {name}\n│\033[1;35m ({currentDir})\033[1;37m\n└──$ \033[0;37m"

    def __send(self, client: socket.socket, string: str, printSuccess: bool = False) -> bool:
        bytes_sent = client.send(string.encode('utf-8'))
        if bytes_sent != len(string):
            self._styled_print("Failed to send all the data",
                               message_type="error")
            return False
        if printSuccess:
            self._styled_print("Data sent successfully", message_type="okay")
        return True

    def __styled_print(self, message: str, heading: str | None = None, message_type: Literal['internal', 'info', 'okay', 'error'] = 'internal') -> None:
        markers = {
            "internal": "*",
            "info": "@",
            "okay": "+",
            "error": "-"
        }

        colors = {
            "internal": [Fore.CYAN, Fore.LIGHTCYAN_EX],
            "info": [Fore.WHITE, Fore.LIGHTWHITE_EX],
            "okay": [Fore.GREEN, Fore.LIGHTGREEN_EX],
            "error": [Fore.RED, Fore.LIGHTRED_EX]
        }

        if heading:
            heading = f"{heading}:    "
        else:
            heading = ''

        method = sys.stderr if message_type == 'error' else sys.stdout
        marker = markers[message_type]
        head_color, body_color = colors[message_type]
        method.write(
            f"{Fore.WHITE}[{marker}] {head_color}{heading}{body_color}{message}\n")
