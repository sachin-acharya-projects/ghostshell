import asyncio
import socket
import sys
import threading
from typing import Any, Dict, Iterable, Optional, Tuple, TypedDict

from prompt_toolkit import ANSI, HTML, PromptSession
from prompt_toolkit.completion import (
    CompleteEvent,
    Completer,
    Completion,
    FuzzyWordCompleter,
    WordCompleter,
)
from prompt_toolkit.document import Document
from prompt_toolkit.key_binding import KeyBindings

from ..config.settings import settings
from ..utils.commands import (
    CLIENT_COMMANDS,
    UNIVERSAL_COMMANDS,
    CommandID,
    get_all_commands,
)
from ..utils.server_handlers import (
    handle_app_specific,
    handle_client_specific,
    handle_other,
    handle_pty_session,
    handle_server_only,
    handle_universal,
)
from .logger import log
from .tcp_base import TCPBase

__all__ = ["Server"]


class ClientSession(TypedDict):
    socket: socket.socket
    address: Tuple[str, int]
    pwd: str
    hostname: str
    username: str


class Server(TCPBase):
    def __init__(self, ip: str, port: int | str) -> None:
        super().__init__(ip, port)
        self.clients: Dict[str, ClientSession] = {}
        self.active_session_id: Optional[str] = None
        self._session_counter = 1
        self._first_client_event = threading.Event()

    def listen(self) -> None:
        try:
            self.socket.bind((self.ip, self.port))

            connection_messages = [f"    {self.ip}:{self.port}"]

            try:
                from pyngrok import conf, ngrok

                ngrok_public_url = ""
                if settings.ngrok_auth_token:
                    conf.get_default().auth_token = settings.ngrok_auth_token

                    public_url = ngrok.connect(str(self.port), "tcp")
                    ngrok_public_url = public_url.public_url or ""
                connection_messages.extend(
                    [f"    tcp://{self.ip}:{self.port}", f"    {ngrok_public_url}"]
                )
            except ImportError:
                log(
                    "Pyngrok not found. Install it via 'pip install pyngrok' to enable tunneling.",
                    severity="warning",
                    heading="Ngrok Tunneling Disabled",
                )

            log(
                "\n".join(connection_messages),
                severity="success",
                heading="Server Online",
            )

            self.socket.listen(5)

            accept_thread = threading.Thread(
                target=self._background_accept_loop, daemon=True
            )
            accept_thread.start()

            log("Waiting for incoming connections...", severity="info")
            try:
                while not self._first_client_event.is_set():
                    self._first_client_event.wait(1.0)
            except (KeyboardInterrupt, SystemExit):
                self.socket.close()
                print()
                print(self.farewell_statement)
                sys.exit(0)

            self._start_command_loop()

        except ConnectionRefusedError:
            self._log_error_and_exit(
                f"Host '{self.ip}:{self.port}' Refused to Connect",
                "ConnectionRefusedError",
            )
        except OSError as e:
            self._log_error_and_exit(
                f"OS Error while starting server:\n{e}",
                "Server Binding Error",
            )
        except Exception as e:
            self._log_error_and_exit(
                f"An unexpected critical error occurred:\n{e}",
                "Unexpected Server Exception",
            )

    def _background_accept_loop(self) -> None:
        """Silently accepts incoming connections."""
        while True:
            try:
                client, address = self.socket.accept()

                response = self.read_json(client)
                if not response or response.get("type") != "handshake":
                    try:
                        client.close()
                    except OSError:
                        pass
                    continue

                pwd = response.get("pwd", "~")
                hostname = response.get("hostname", "Unknown")
                username = response.get("username", "Unknown")

                sess_id = str(self._session_counter)
                self._session_counter += 1

                self.clients[sess_id] = {
                    "socket": client,
                    "address": address,
                    "pwd": pwd,
                    "hostname": hostname,
                    "username": username,
                }

                if not self._first_client_event.is_set():
                    self._first_client_event.set()

                if not self.active_session_id:
                    self.active_session_id = sess_id

            except OSError:
                break

    def get_active_client(self) -> Optional[socket.socket]:
        if not self.active_session_id or self.active_session_id not in self.clients:
            return None
        return self.clients[self.active_session_id]["socket"]

    def _start_command_loop(self) -> None:
        """Entry point for the command loop. Uses a clean asyncio run loop."""
        try:
            asyncio.run(self._interactive_shell())
        except (KeyboardInterrupt, EOFError, SystemExit):
            pass
        finally:
            for session in self.clients.values():
                self.close(session["socket"])
            self.socket.close()
            print()
            print(self.farewell_statement)

    async def _interactive_shell(self) -> None:
        log(
            "Session active. Waiting for clients... Type :help or :sessions for commands.",
            severity="info",
        )
        print()

        in_palette: Dict[str, bool] = {"active": False}
        normal_completer = WordCompleter(
            get_all_commands(), ignore_case=True, match_middle=False
        )
        fuzzy_completer = FuzzyWordCompleter(get_all_commands())

        class IntegratedCompleter(Completer):
            def get_completions(
                self, document: Document, complete_event: CompleteEvent
            ) -> Iterable[Completion]:
                if in_palette["active"]:
                    yield from fuzzy_completer.get_completions(document, complete_event)
                else:
                    yield from normal_completer.get_completions(
                        document, complete_event
                    )

        kb = KeyBindings()

        @kb.add("c-p")
        def _toggle_palette(event: Any) -> None:
            """Toggle between normal prompt and command palette mode."""
            in_palette["active"] = not in_palette["active"]
            if in_palette["active"]:
                event.app.current_buffer.text = ""  # Clear for fresh search
            event.app.invalidate()

        @kb.add("escape")
        def _cancel_palette(event: Any) -> None:
            """ESC always exits palette mode safely."""
            if in_palette["active"]:
                in_palette["active"] = False
                event.app.invalidate()

        def get_prompt_message() -> Any:
            """Dynamic prompt string/style function."""
            if in_palette["active"]:
                return HTML('<style bg="#333333"> COMMAND &gt; </style> ')

            if not self.active_session_id or self.active_session_id not in self.clients:
                return ANSI(self.get_prompt_string("NoSession", "Waiting", "~"))

            ctx = self.clients[self.active_session_id]
            return ANSI(
                self.get_prompt_string(ctx["username"], ctx["hostname"], ctx["pwd"])
            )

        session: PromptSession[str] = PromptSession(
            completer=IntegratedCompleter(), key_bindings=kb, complete_while_typing=True
        )

        client_names = {c.name for c in CLIENT_COMMANDS}
        universal_names = {c.name for c in UNIVERSAL_COMMANDS}

        while True:
            # Use the callable to provide the prompt message dynamically
            command = await session.prompt_async(get_prompt_message)
            command = command.strip()

            was_in_palette = in_palette["active"]
            in_palette["active"] = False

            if not command:
                if not was_in_palette:
                    log("Empty command.", severity="warning")
                print()
                continue

            status: bool = False
            client_socket = self.get_active_client()

            if command.startswith(":"):
                lc = command[1:].lower()
                if lc == CommandID.PTY or lc.startswith(CommandID.PTY + " "):
                    parts = command.split(" ", 1)
                    pty_cmd = parts[1] if len(parts) > 1 else ""
                    if client_socket:
                        status = (
                            handle_pty_session(self, client_socket, pty_cmd) or False
                        )
                    else:
                        log("No active session selected.", severity="error")
                else:
                    status = (
                        await handle_server_only(self, command[1:], client_socket)
                        or False
                    )
            elif command.startswith("@"):
                if client_socket:
                    status = (
                        await handle_app_specific(self, client_socket, command[1:])
                        or False
                    )
                else:
                    log("No active session selected.", severity="error")
            else:
                if client_socket:
                    base = command.split(" ")[0]
                    if base in universal_names:
                        status = (
                            await handle_universal(self, client_socket, command)
                            or False
                        )
                    elif base in client_names:
                        status = (
                            await handle_client_specific(self, client_socket, command)
                            or False
                        )
                    else:
                        status = handle_other(self, client_socket, command) or False
                else:
                    log("No active session selected.", severity="error")

            if not status:
                pass

            if command and command.lower() not in (
                ":clear",
                ":cls",
                ":clean",
                "clear",
                "cls",
                "clean",
            ):
                print()

    def print_response(
        self,
        response: dict[str, Any],
        show_output: bool = True,
    ) -> str:
        """Print the response content and return it. Shell output is printed
        plain (no [+] prefix) so it looks like a native terminal."""
        status = response.get("status", "info")
        content = str(response.get("content", ""))

        if status == "error":
            if show_output and content.strip():
                log(content, severity="error")
            return ""
        else:
            if show_output and content.strip():
                sys.stdout.write(content)
                if not content.endswith("\n"):
                    sys.stdout.write("\n")
            return content

    def is_success(
        self, response: dict[str, Any], print_on_success: bool = False
    ) -> str:
        return self.print_response(response, show_output=print_on_success)

    def close(self, client: socket.socket) -> None:
        try:
            client.close()
            self.socket.close()
        except OSError:
            pass

    def _log_error_and_exit(self, message: str, heading: str = "") -> None:
        log(message, severity="error", heading=heading)
        try:
            self.socket.close()
        except OSError:
            pass
        sys.exit(1)
