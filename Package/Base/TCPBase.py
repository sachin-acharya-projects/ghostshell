from abc import ABC, abstractmethod
from typing import Literal, Tuple, NoReturn
from colorama import Fore
import socket
import sys

__all__ = ["TCPBase", "console"]


class console:
    def log(symbol: str = "*", heading: str = "", message: str = "") -> str:
        return f"{Fore.WHITE}[{symbol}] {Fore.LIGHTGREEN_EX}{heading}{Fore.CYAN}\n\n{message}\n"


class TCPBase(ABC):
    programName: str = "HackSploit"
    farewellStatement: str = (
        f"\n{Fore.CYAN}{programName} - Keep Thinking outside the box, Keep Hacking."
    )
    HEADER_LENGTH: int = 10

    def __init__(self, IP: str, PORT: int | str) -> None:
        "Base class for TCP Object"
        self.IP = IP
        self.PORT = int(PORT)

        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    @abstractmethod
    def listen(self) -> None:
        "Implement TCP connection handling functionality"
        raise NotImplementedError(
            "Abstract method must be implemented inside the child class."
        )

    @abstractmethod
    def close(self, client: socket.socket) -> None:
        "Implement connection termination logics"
        raise NotImplementedError(
            "Abstract method must be implemented inside the child class."
        )

    def terminal_wipe(self, mode: Literal["clean", "clear"]) -> None:
        """Perform Terminal clean up. When excessive log are output to terminal, it offet requires to clean the terminal.

        Args:
            mode (Literal[&quot;clean&quot;, &quot;clear&quot;]): Clean will clear the terminal including terminal buffer, where clear will only clean the terminal screen.
        """
        if mode == "clean":
            print(f"\033c", end="")
        else:
            print(f"\033[2J\033[150000A", end="")

    def get_prompt_string(
        self,
        username: str,
        hostname: str,
        current_dir: str = "~",
        name: str = "HackSploit",
    ) -> str:
        """A clear formated and intuitive input are similar to real terminal. This provide better command-line interface to execute your command.

        Args:
            username (str): Username of current session.
            hostname (str): Hostname of current session.
            current_dir (str, optional): Current working directory (in client-side). Defaults to "~".
            name (str, optional): Name of the application. Defaults to "HacKSploit".

        Returns:
            str: Formatted string ready to be printed.
        """
        return f"┌──\033[1;34m({username}@{hostname})\033[1;37m - {name}\n│\033[1;35m ({current_dir})\033[1;37m\n└──$ \033[0;37m"

    def read(
        self,
        client: socket.socket,
        encoding: str = "utf-8",
        decode: bool = True,
        chunk_size: int = 1024,
    ) -> str | bytes:
        """Read buffer data from client socket and perform some data formating.

        Args:
            client (socket.socket): Client socket on which data is to be read.
            encoding (str, optional): Data encoding logic. Defaults to "utf-8".
            decode (bool, optional): Wheather to return decoded string or encoded byte-string. Defaults to True.

        Returns:
            str | bytes: Depending on decode parameter, return data can be a string or bytes - these are the message read from client socket.
        """
        response_header = client.recv(self.HEADER_LENGTH).decode(encoding=encoding)

        if not response_header:
            return "" if decode else b""
        response_header = int(response_header)
        response = bytearray()
        while len(response) < response_header:
            chunk = client.recv(min(chunk_size, response_header - len(response)))
            if not chunk:
                break
            response.extend(chunk)
        return response.decode(encoding) if decode else response

    def send(
        self,
        client: socket.socket,
        message: str,
        print_onsuccess: bool = False,
        encoding: str = "utf-8",
        chunk_size: int = 1024,
    ) -> bool:
        """Send message buffer to client socket.

        Args:
            client (socket.socket): Client socket to which message is to sent.
            message (str): Message which is to be sent to client.
            print_onsuccess (bool, optional): Log every successful message INFO. Defaults to False.
            encoding (str, optional): Encoding to perform on message. Defaults to "utf-8".

        Returns:
            bool: Retun True if the message is sent completely otherwise False.
        """
        encoded_message = message.encode(encoding)
        total_length = len(encoded_message)
        msg_header = f"{total_length:<{self.HEADER_LENGTH}}".encode(encoding)

        bytes_sent = client.send(msg_header)
        for i in range(0, total_length, chunk_size):
            chunk = encoded_message[i : i + chunk_size]
            bytes_sent += client.send(chunk)

        if bytes_sent != (total_length + len(msg_header)):
            self.styled_print("Failed to send all the data", message_type="error")
            return False
        
        if print_onsuccess:
            self.styled_print("Data sent successfully", message_type="okay")
        return True

    def styled_print(
        self,
        message: str,
        heading: str | None = None,
        message_type: Literal["internal", "info", "okay", "error"] = "internal",
        space: int = 4,
    ) -> None:
        """Print Styled Text on the console/

        Args:
            message (str): Message to print.
            heading (str | None, optional): Heading of the message. Defaults to None.
            message_type (Literal[&quot;internal&quot;, &quot;info&quot;, &quot;okay&quot;, &quot;error&quot;], optional): Type of the messages. Defaults to "internal".
            space (int, optional): Indentation. Defaults to 4.
        """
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
    def write(args):
        print(args)
