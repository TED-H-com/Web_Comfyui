"""Machine-local receipts for the explicit offline qualification command."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile


def location(engine: str) -> Path:
    if engine not in {"ollama", "index-tts25"}:
        raise ValueError("unknown runtime")
    return Path.home() / ".local/state/web-comfyui/verified" / (engine + ".json")


def fingerprint(engine: str, binding: dict) -> str:
    root = Path(__file__).parent
    paths = [root / "runtime_evidence.py", root / "novel_scene_art/gpu_lock.py"]
    if engine == "ollama":
        paths.append(root / "local_text.py")
    else:
        paths.extend([root / "index_tts.py", root / "index_tts_lock.json",
                      root.parent / "comfy_nodes/castle_indextts/__init__.py",
                      root.parent / "scripts" / "indextts_worker.py"])
    data = {"schema": 1, "engine": engine, "binding": binding,
            "code": [hashlib.sha256(path.read_bytes()).hexdigest() for path in paths]}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def verified(engine: str, binding: dict) -> bool:
    path = location(engine)
    try:
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_nlink != 1
                or info.st_mode & 0o077 or info.st_size > 4096):
            return False
        return json.loads(path.read_bytes()) == {"passed": True, "fingerprint": fingerprint(engine, binding)}
    except (OSError, ValueError, RecursionError, KeyError, TypeError):
        return False


def record(engine: str, binding: dict) -> None:
    path = location(engine)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        try:
            json.dump({"passed": True, "fingerprint": fingerprint(engine, binding)}, stream)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(stream.name, path)
        finally:
            Path(stream.name).unlink(missing_ok=True)
