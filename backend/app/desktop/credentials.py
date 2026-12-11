"""Windows DPAPI, current-user scope. No key is passed through HTTP or browser code."""

import ctypes
import os
from ctypes import wintypes

from app.desktop.storage import atomic_write


class Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]


def dpapi(content: bytes, *, decrypt=False) -> bytes:
    if os.name != "nt":
        raise OSError("Secure Gemini storage requires Windows DPAPI")
    buffer = ctypes.create_string_buffer(content)
    source = Blob(len(content), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    target = Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    name = "CryptUnprotectData" if decrypt else "CryptProtectData"
    function = getattr(crypt, name)
    function.argtypes = [
        ctypes.POINTER(Blob),
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(Blob),
    ]
    function.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    # CRYPTPROTECT_UI_FORBIDDEN; deliberately do NOT use LOCAL_MACHINE scope.
    if not function(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
        raise OSError("Windows credential protection failed")
    try:
        return ctypes.string_at(target.data, target.size)
    finally:
        kernel.LocalFree(target.data)


class CredentialStore:
    def __init__(self, path, protector=dpapi):
        self.path, self.protector = path, protector

    def load(self):
        if not self.path.exists():
            return ""
        return self.protector(self.path.read_bytes(), decrypt=True).decode("utf-8")

    def save(self, value):
        value = value.strip()
        if not value:
            self.path.unlink(missing_ok=True)
        elif len(value) > 512 or any(c.isspace() for c in value):
            raise ValueError("Invalid key format")
        else:
            atomic_write(self.path, self.protector(value.encode("utf-8")))
