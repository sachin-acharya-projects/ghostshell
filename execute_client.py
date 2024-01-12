"""Payload of the client

Change IP and PORT as required.
"""
from packages import TCPClient
from configparser import ConfigParser
import sys
import os

# This is for the GUI application. Disable it for console-based application.
sys.argv.append("--set-gui")

# BASE PATH
CONFIG_FILENAME: str = "conf.ini"
BASE_PATH_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "configurations", CONFIG_FILENAME
)

config = ConfigParser()
config.read(BASE_PATH_FILE)

IP: str = config.get("Network", "IP", fallback=None)
PORT: str = config.get("Network", "PORT", fallback=None)

if os.path.exists(CONFIG_FILENAME) and os.path.isfile(CONFIG_FILENAME):
    config.clear()
    config.read(CONFIG_FILENAME)
    IP = config.get("Network", "IP", fallback=IP)
    PORT = config.get("Network", "PORT", fallback=PORT)

    config.set("Network", "IP", IP)
    config.set("Network", "PORT", PORT)

    with open(BASE_PATH_FILE, "w") as file:
        config.write(file)
    os.remove(CONFIG_FILENAME)

with open("log.txt", "w") as file:
    file.write(f"{IP}:{PORT}")
TCPClient(IP, PORT).listen()
