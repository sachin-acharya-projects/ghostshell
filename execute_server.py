from packages.TCPServer import TCPServer
from pyngrok import ngrok

IP: str = "127.0.0.1" # or Loop-back IP
PORT: int = 5555

TCPServer(IP=IP, PORT=PORT).listen()
