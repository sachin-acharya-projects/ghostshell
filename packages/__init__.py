import platform

from .TCPServer import *

if platform.system() == "Windows":
    from .TCPClient import *
from .Constants import *
