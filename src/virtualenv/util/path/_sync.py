import logging
import os
import shutil
from pathlib import Path
from stat import S_IWUSR, S_IXGRP, S_IXOTH, S_IXUSR


def ensure_dir(path):
    if not path.exists():
        logging.debug("create folder %s", str(path))
        os.makedirs(str(path))


def ensure_safe_to_do(src, dest):
    if src == dest:
        raise ValueError(f"source and destination is the same {src}")
    if not dest.is_symlink() and not dest.exists():
        return
    if not dest.is_symlink() and dest.is_dir():
        logging.debug("remove directory %s", dest)
        safe_delete(dest)
    else:
        logging.debug("remove file %s", dest)
        dest.unlink()


def symlink(src, dest):
    ensure_safe_to_do(src, dest)
    logging.debug("symlink %s", _Debug(src, dest))
    dest.symlink_to(src, target_is_directory=src.is_dir())


def copy(src, dest):
    logging.debug("copy %s", _Debug(src, dest))
    if src.is_dir():
        ensure_safe_to_do(src, dest)
        copytree(str(src), str(dest))
    else:
        _copy_file(src, dest)


def copytree(src, dest):
    for root, _, files in os.walk(src):
        dest_dir = Path(dest) / os.path.relpath(root, src)
        dest_dir.mkdir(parents=True, exist_ok=True)
        for name in files:
            _copy_file(Path(root) / name, dest_dir / name)


def _copy_file(src, dest):
    ensure_safe_to_do(src, dest)
    mode = 0o755 if src.stat().st_mode & (S_IXUSR | S_IXGRP | S_IXOTH) else 0o644
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | (os.O_BINARY if os.name == "nt" else 0)
    # Creation applies the current umask without changing the process-wide setting.
    with src.open("rb") as source, os.fdopen(os.open(str(dest), flags, mode), "wb") as target:
        shutil.copyfileobj(source, target, length=1024 * 1024)


def safe_delete(dest):
    def onerror(func, path, exc_info):
        if not os.access(path, os.W_OK):
            os.chmod(path, S_IWUSR)
            func(path)
        else:
            raise

    shutil.rmtree(str(dest), ignore_errors=True, onerror=onerror)


class _Debug:
    def __init__(self, src, dest):
        self.src = src
        self.dest = dest

    def __str__(self):
        return f"{'directory ' if self.src.is_dir() else ''}{str(self.src)} to {str(self.dest)}"


__all__ = [
    "ensure_dir",
    "symlink",
    "copy",
    "symlink",
    "copytree",
    "safe_delete",
]
