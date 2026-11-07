import os
import stat
from pathlib import Path


def checked_path(path: Path) -> Path:
    if not path.is_absolute():
        raise PermissionError("Only configured absolute paths are authorized")
    for component in (path, *path.parents):
        if component.is_symlink() or getattr(component, "is_junction", lambda: False)():
            raise PermissionError("Symlinks and junctions are not authorized")
    return path.resolve(strict=True)


def read_bounded(path: Path, authorized: Path, limit=65536, tail=False) -> bytes:
    resolved, boundary = checked_path(path), checked_path(authorized)
    if resolved != boundary and not (boundary.is_dir() and resolved.is_relative_to(boundary)):
        raise PermissionError("File is outside its configured source")
    before = path.stat(follow_symlinks=False)
    if not stat.S_ISREG(before.st_mode):
        raise PermissionError("Only regular files are supported")
    if before.st_size > limit and not tail:
        raise ValueError("File exceeds the configured size limit")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    descriptor = os.open(path, flags)
    with os.fdopen(descriptor, "rb") as source:
        opened = os.fstat(source.fileno())
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise PermissionError("Source changed during authorization")
        if checked_path(path) != resolved:
            raise PermissionError("Source changed during authorization")
        if tail:
            source.seek(max(0, opened.st_size - limit))
        return source.read(limit)
