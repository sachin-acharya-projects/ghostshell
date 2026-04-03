from .core.client import Client


def main() -> None:
    Client("0.tcp.ngrok.io", 17113, no_stdout=True).listen()


if __name__ == "__main__":
    main()
