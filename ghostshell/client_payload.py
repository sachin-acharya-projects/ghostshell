import os
import sys

from ghostshell.core.client import Client


def main() -> None:
    host = os.getenv("GHOSTSHELL_HOST", "127.0.0.1")
    port = int(os.getenv("GHOSTSHELL_PORT", "5555"))

    client = Client(host, port, no_stdout=True, verbose=False)

    try:
        client.listen()
    except Exception:
        # Silently fail in background mode
        sys.exit(1)


if __name__ == "__main__":
    main()
