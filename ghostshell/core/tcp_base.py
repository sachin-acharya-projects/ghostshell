import json
import socket
import threading
from abc import ABC, abstractmethod
from typing import Any, Dict, Literal, Union

from .logger import log

__all__ = ["TCPBase"]


class TCPBase(ABC):
    program_name: str = "GhostShell"
    farewell_statement: str = (
        f"\n{program_name} - Keep Thinking outside the box, Keep Hacking."
    )
    HEADER_LENGTH: int = 15

    def __init__(self, ip: str, port: Union[int, str]) -> None:
        """Base class for TCP Object"""
        self.ip: str = ip
        self.port: int = int(port)

        self.socket: socket.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._lock = threading.Lock()

    @abstractmethod
    def listen(self) -> None:
        """Implement TCP connection handling functionality"""
        raise NotImplementedError(
            "Abstract method must be implemented inside the child class."
        )

    @abstractmethod
    def close(self, client: socket.socket) -> None:
        """Implement connection termination logics"""
        raise NotImplementedError(
            "Abstract method must be implemented inside the child class."
        )

    def terminal_wipe(self, mode: Literal["clean", "clear"]) -> None:
        """
        Perform Terminal clean up. When excessive logs are output to terminal,
        it often requires to clean the terminal.

        Args:
            mode: 'clean' clears terminal buffer, 'clear' clears screen.
        """
        if mode == "clean":
            print("\033c", end="")
        else:
            print("\033[2J\033[150000A", end="")

    def get_prompt_string(
        self,
        username: str,
        hostname: str,
        current_dir: str = "~",
        name: str = "GhostShell",
    ) -> str:
        """
        Returns a formatted string ready to be printed.
        """
        return (
            f"┌──\033[1;34m({username}@{hostname})\033[1;37m - {name}\n"
            f"│\033[1;35m ({current_dir})\033[1;37m\n"
            f"└──$ \033[0;37m"
        )

    def read_json(
        self,
        client: socket.socket,
        encoding: str = "utf-8",
        chunk_size: int = 1024,
    ) -> Dict[str, Any]:
        """Read buffer data from client socket and parse it as JSON."""
        try:
            response_header = client.recv(self.HEADER_LENGTH).decode(
                encoding=encoding, errors="ignore"
            )

            if not response_header.strip():
                return {}

            expected_length = int(response_header)

            response = bytearray()
            while len(response) < expected_length:
                chunk = client.recv(min(chunk_size, expected_length - len(response)))
                if not chunk:
                    break
                response.extend(chunk)

            decoded_response = response.decode(encoding, errors="ignore")
            return dict(json.loads(decoded_response))
        except (ValueError, json.JSONDecodeError, OSError):
            return {}

    def send_json(
        self,
        client: socket.socket,
        payload: Dict[str, Any],
        print_on_success: bool = False,
        encoding: str = "utf-8",
        chunk_size: int = 1024,
    ) -> bool:
        """Serialize dictionary to JSON and send it over socket."""
        try:
            message = json.dumps(payload)
        except TypeError:
            log("Failed to serialize payload to JSON.", severity="error")
            return False

        encoded_message = message.encode(encoding)
        total_length = len(encoded_message)
        msg_header = f"{total_length:<{self.HEADER_LENGTH}}".encode(encoding)

        with self._lock:
            try:
                bytes_sent = client.send(msg_header)
                for i in range(0, total_length, chunk_size):
                    chunk = encoded_message[i : i + chunk_size]
                    bytes_sent += client.send(chunk)
            except OSError as e:
                log(f"Socket send failed: {e}", severity="error")
                return False

        if bytes_sent != (total_length + len(msg_header)):
            log("Failed to send all the data", severity="error")
            return False

        if print_on_success:
            log("Data sent successfully", severity="success")
        return True
