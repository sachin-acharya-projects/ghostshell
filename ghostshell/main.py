import argparse

from .config.settings import settings
from .core.client import Client
from .core.logger import log
from .core.server import Server


def main() -> None:
    parser = argparse.ArgumentParser(
        description="GhostShell - A Robust and Interactive Reverse/Bind Shell Emulator",
        epilog="Keep Thinking outside the box, Keep Hacking.",
    )

    parser.add_argument(
        "endpoint",
        nargs="?",
        default=f"{settings.host}:{settings.port}",
        help="Endpoint to the target machine. Example: 192.168.1.65[:5555]",
    )

    parser.add_argument(
        "-c",
        "--client",
        action="store_true",
        help="Run in Client Mode (Reverse Shell). Acts as Server (Bind Shell) if omitted.",
    )

    parser.add_argument(
        "--no-stdout",
        action="store_true",
        help="Disable output to the standard output pipeline (used for Silent Scripting).",
    )

    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Enable verbose client logging (received commands, response sizes, etc.).",
    )

    args = parser.parse_args()

    endpoint = args.endpoint.split(":")
    ip = endpoint[0]
    try:
        port = int(endpoint[1]) if len(endpoint) > 1 else settings.port
    except ValueError:
        log(
            f"Invalid port provided. Using default port {settings.port}.",
            severity="error",
        )
        port = settings.port

    if args.client:
        log(f"Starting Client -> Connecting to {ip}:{port}", severity="success")
        Client(ip, port, no_stdout=args.no_stdout, verbose=args.verbose).listen()
    else:
        log(f"Starting Server -> Listening on {ip}:{port}", severity="success")
        Server(ip, port).listen()


if __name__ == "__main__":
    main()
