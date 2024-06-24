from abc import ABC, abstractmethod
from typing import Literal
from colorama import Fore, init
import socket
import sys

init(autoreset=True)

__all__ = ["TCPParent", "generalPrint"]


def generalPrint(symbol: str, heading: str, message: str):
    return f"""{Fore.WHITE}[{symbol}] {Fore.LIGHTGREEN_EX}{heading}
{Fore.CYAN}
{message}\n
"""


class TCPParent(ABC):
    programName = "HackSpolit"
    endingStatement = (
        f"\n{Fore.CYAN}{programName} - Keep Thinking outside the Box, Keep Hacking."
    )
    HEADER_LENGTH: int = 10

    def __init__(self, IP: str, PORT: int | str) -> None:
        "Parent Class for TCPPython - Define some common methods and variables"
        self.__IP = IP
        self.__PORT = int(PORT)

        self.__socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.__socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    @abstractmethod
    def listen(self) -> None:
        "Start Listening to the socket events"
        raise NotImplementedError(
            "Abstract Method must be redeclared within the child class."
        )

    @abstractmethod
    def close(self) -> None:
        raise NotImplementedError(
            "Abstract Method must be redeclared within the child class."
        )

    def read(
        self, client: socket.socket, encoding: str = "utf-8", decode: bool = True
    ) -> str | bytes:
        response_header = client.recv(self.HEADER_LENGTH)

        if response_header:
            response_header = int(response_header.decode())
            response = client.recv(response_header)
            return response.decode(encoding) if decode else response
        return "" if decode else b""

    def terminalClean(self, mode: Literal["clean", "clear"]) -> None:
        if mode == "clean":
            print(f"\033c", end="")
        else:
            print(f"\033[2J\033[150000A", end="")

    def getTerminalString(
        self,
        username: str,
        hostname: str,
        currentDir: str = "~",
        name: str = "HackSploit",
    ) -> str:
        "For ServerSide Terminal"
        return f"┌──\033[1;34m({username}@{hostname})\033[1;37m - {name}\n│\033[1;35m ({currentDir})\033[1;37m\n└──$ \033[0;37m"

    def send(
        self,
        client: socket.socket,
        string: str,
        printSuccess: bool = False,
        encoding: str = "utf-8",
    ) -> bool:
        msg_header = f"{len(string):<{self.HEADER_LENGTH}}".encode(encoding)
        message = msg_header + string.encode(encoding)
        bytes_sent = client.send(message)
        if bytes_sent != len(message):
            self._styled_print("Failed to send all the data", message_type="error")
            return False
        if printSuccess:
            self._styled_print("Data sent successfully", message_type="okay")
        return True

    def styled_print(
        self,
        message: str,
        heading: str | None = None,
        message_type: Literal["internal", "info", "okay", "error"] = "internal",
        space: int = 4,
    ) -> None:
        markers = {"internal": "*", "info": "@", "okay": "+", "error": "-"}

        colors = {
            "internal": [Fore.CYAN, Fore.LIGHTCYAN_EX],
            "info": [Fore.WHITE, Fore.LIGHTWHITE_EX],
            "okay": [Fore.GREEN, Fore.LIGHTGREEN_EX],
            "error": [Fore.RED, Fore.LIGHTRED_EX],
        }

        space = " " * space

        if heading:
            heading = f"{heading}{space}"
        else:
            heading = ""

        method = sys.stderr if message_type == "error" else sys.stdout
        if "--set-gui" in sys.argv:
            method = PlainPrint
        marker = markers[message_type]
        head_color, body_color = colors[message_type]
        method.write(
            f"{Fore.WHITE}[{marker}] {head_color}{heading}{body_color}{message}\n"
        )

class PlainPrint:
    def write(arg):
        print(arg)