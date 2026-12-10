"""An OS-held lock, not a PID-file heuristic. A crash releases ownership."""

import os
import socket


class InstanceLock:
    def __init__(self, path):
        self.path, self.stream = path, None

    def acquire(self):
        descriptor = os.open(self.path, os.O_RDWR | os.O_CREAT, 0o600)
        self.stream = os.fdopen(descriptor, "r+b", buffering=0)
        if self.path.stat().st_size == 0:
            self.stream.write(b"0")
        self.stream.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self.stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.stream.close()
            self.stream = None
            return False
        return True

    def release(self):
        if self.stream:
            self.stream.close()
            self.stream = None
        # Never unlink: another process can already be waiting on this inode.


def bind_loopback(preferred=8765):
    """Keep the bound socket through Uvicorn startup, eliminating the port race."""
    for port in dict.fromkeys((preferred, 0)):
        server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if os.name == "nt":
                server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            server_socket.bind(("127.0.0.1", port))
            server_socket.listen(128)
            return server_socket
        except OSError:
            server_socket.close()
    raise OSError("Could not reserve a localhost port")
