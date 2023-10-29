# TCP Explorer

---

A Simple Client-Server application designed to emulate remote-shell attack.

## Usages

1. **For Client**

    ```shell
    python main.py IP:PORT -c
    ```

    This will run client-side code.

2. **For Server**

    ```shell
    python main.py IP:PORT
    ```

    This will run server-side code.

3. **Help**

    ```shell
    python main.py help
    ```

    This displays help text.

## Code Usage
```python
from packages import TCPServer, TCPClient

IP: str = '192.168.1.1'
PORT: int = 5555

TCPServer(IP, PORT).listen()
TCPClient(IP, PORT).listen()
```
