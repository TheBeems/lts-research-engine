"""Fail-closed Git boundary checks for private project destinations."""

import os
from pathlib import Path
import stat
import sys


def _read_only(path: Path) -> bool:
    return sys.platform == "linux" and bool(os.statvfs(path).f_flag & os.ST_RDONLY)


def _present(path: Path) -> bool:
    try:
        path.lstat()
    except FileNotFoundError:
        return False
    return True


def _blocks(marker: Path) -> bool:
    try:
        mode = marker.lstat().st_mode
    except FileNotFoundError:
        return False
    # A writable or ambiguous empty directory is still a Git marker. Only
    # Linux filesystem-level read-only evidence can clear an empty directory.
    if not stat.S_ISDIR(mode) or not _read_only(marker):
        return True
    with os.scandir(marker) as entries:
        return next(entries, None) is not None


def outside_git(path: Path) -> bool:
    """Check both paths; redirects cannot hide a repository on either route."""
    try:
        path = path.absolute()
        actual = path.resolve()
        for parent in dict.fromkeys((path, *path.parents, actual, *actual.parents)):
            if _blocks(parent / ".git"):
                return False
            # A bare repository need not have a .git entry.
            if all(_present(parent / name) for name in ("HEAD", "objects", "refs")):
                return False
        return True
    except (OSError, RuntimeError):
        return False
