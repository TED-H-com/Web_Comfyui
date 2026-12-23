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
