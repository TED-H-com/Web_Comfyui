"""Filesystem containment for server-selected roots."""
import os


def contained_path(root, path, message="Invalid path") -> str:
    """Check a filesystem candidate (relative to cwd or absolute) against root."""
    raw = os.fspath(path)
    if not raw:
        raise ValueError(message)
    if "\0" in raw:
        raise ValueError("embedded null byte")
    root = os.path.realpath(root)
    resolved = os.path.realpath(raw)
    prefix = root if root.endswith(os.sep) else root + os.sep
    if resolved == root:
        return root
    if not resolved.startswith(prefix):
        raise ValueError(message)
    return resolved


def contained_entry(root, path, message="Invalid path") -> str:
    """Check the directory entry `path` for a rename, replace or delete under root.

    The parent directory is resolved and must stay inside root. The final name is kept as written, so the
    operation acts on that entry and never on the file a symbolic link points to.
    """
    raw = os.fspath(path)
    if not raw:
        raise ValueError(message)
    if "\0" in raw:
        raise ValueError("embedded null byte")
    parent, name = os.path.split(raw)
    if name in ("", os.curdir, os.pardir):
        raise ValueError(message)
    return os.path.join(contained_path(root, parent or os.curdir, message), name)
