"""
Single source script to start Server or Client. Use (--help) to see details
"""
from packages import TCPServer, TCPClient
from colorama import Fore, init
from typing import Literal
import sys
import os
import time

init(autoreset=True)

SCRIPT: str = os.path.basename(sys.argv[0])
help_text = f"""{Fore.LIGHTYELLOW_EX}usage: {SCRIPT} <IP>:<PORT?> [options]

{Fore.CYAN}TCP Handler: Handles TCP communication between Client and Server using TCP protocol.
{Fore.LIGHTCYAN_EX}
Positional Arguments:
    endpoint\tEndpoint to the target host/device. Example, 192.168.1.68[:1337].
    \t\tDefault PORT is 5555
    
Optional Arguments
    -h/--help\tShow this help message and exit
    -c/--client\tIndicate to Execute Client's code.
    \t\tExecute Server's code if None passed
    
{Fore.WHITE}Examples,
    {Fore.LIGHTYELLOW_EX}{SCRIPT} {Fore.WHITE}192.168.1.68:1337 -s
    {Fore.LIGHTYELLOW_EX}{SCRIPT} {Fore.WHITE}192.168.1.68 -c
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
        TCPServer(IP, PORT).listen()
    else:
        print(f"{Fore.WHITE}[*] {Fore.GREEN}Starting Client")
        TCPClient(IP, PORT).listen()
