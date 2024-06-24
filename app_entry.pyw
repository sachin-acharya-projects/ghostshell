from Package import Client
import os

BASE = os.path.dirname(__file__)

with open(os.path.join(BASE, "config"), "r") as file:
    HOST, PORT = file.read().strip().split(":")

if os.path.exists("my_config"):
    with open("my_config", "r") as my_config, open(
        os.path.join(BASE, "config", "w")
    ) as config:
        config.write(my_config.read())
        HOST, PORT = my_config.read().strip().split(":")

Client(HOST, PORT, True).listen()
