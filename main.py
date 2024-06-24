from Package import Server, Client
from colorama import Fore
from typing import Literal
import sys
import os

script_name = os.path.basename(sys.argv[0])
help_text: str = f"""{Fore.LIGHTYELLOW_EX}usage: {script_name} <IP>:<PORT?> [options]

{Fore.CYAN}TCP Handler: Handles TCP communication between client and server using TCP protocol.
{Fore.LIGHTCYAN_EX}
Positional Arguments:
    endpoint\tEndpoint to the target machine. Example 192.168.1.65[:5555].
    \t\tDefault PORT is 5555.
    
Optional Arguments
    -h/--help\tShow this help message and exit
    -c/--client\tIndicate to Execute Client's code.
    \t\tExecute Server's code if None passed
    --no-stdout\Disable output to the standard output pipeline.
    
{Fore.WHITE}Examples,
    {Fore.LIGHTYELLOW_EX}{script_name} {Fore.WHITE}192.168.1.68:1337 -s
    {Fore.LIGHTYELLOW_EX}{script_name} {Fore.WHITE}192.168.1.68 -c
"""


if __name__ == "__main__":
    #! Handling Arguments
    arguments = sys.argv[1:]

    if len(arguments) == 0:
        print(help_text)
        print(
            f"{Fore.RED}ArgumentError: {Fore.LIGHTRED_EX}argument 'endpoint' is required"
        )
        sys.exit(1)

    if arguments[0].lower() in ["help"]:
        print(help_text)
        sys.exit(0)

    runtype: Literal["server", "client"] = "server"
    if "-c" in arguments or "--client" in arguments:
        runtype = "client"

    endpoint = arguments[0].split(":")
    IP, PORT = endpoint if len(endpoint) == 2 else (endpoint[0], 5555)

    if runtype == "server":
        print(f"{Fore.WHITE}[*] {Fore.GREEN}Starting Server")
        Server(IP, PORT).listen()
    else:
        print(f"{Fore.WHITE}[*] {Fore.GREEN}Starting Client")
        Client(IP, PORT).listen()
