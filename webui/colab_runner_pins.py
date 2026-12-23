"""Host-only checks against the approved Colab runner inventory."""
import hashlib
from pathlib import Path
import re
import stat
import threading

RUNNER_DIR=Path(__file__).resolve().parents[1]/'scripts/colab_remote'
_cache: dict[tuple,str]={}
_lock=threading.Lock()

def catalog_expected(catalog) -> bool:
    """True when a verified catalogue is, or was, installed at this path.

    A path with no catalogue and no approval leftovers is an install without a catalogue. A missing
    catalogue next to a `bundles-r29.*` backup or staging directory is an interrupted approval.
    """
    try:catalog.lstat()
    except FileNotFoundError:pass
    except OSError:return True
    else:return True
    try:
        if catalog.parent.is_symlink():return True
        return any(entry.name.startswith(catalog.name+'.') for entry in catalog.parent.iterdir())
    except FileNotFoundError:return False
    except OSError:return True

def plain_name(name):
    return isinstance(name,str) and bool(name) and not name.startswith('.') and not any(c in name for c in '/\\\0')

def _matches(path,pin):
    if (not isinstance(pin,dict) or type(pin.get('bytes')) is not int
            or not isinstance(pin.get('sha256'),str) or not re.fullmatch('[0-9a-fA-F]{64}',pin['sha256'])):
        return False
    try:
        info=path.lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_size!=pin['bytes']:return False
        key=(path,info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
        with _lock:
            if key not in _cache:
                if len(_cache)>=64:_cache.pop(next(iter(_cache)))
                _cache[key]=hashlib.sha256(path.read_bytes()).hexdigest()
            return _cache[key]==pin['sha256']
    except (OSError,ValueError):
        return False

def mismatches(runner_sources,runner_dir=RUNNER_DIR) -> list[str]:
    if runner_sources is None:return []
    if not isinstance(runner_sources,dict):return ['runner_sources']
    return sorted(str(name) for name,pin in runner_sources.items()
                  if not plain_name(name) or not _matches(Path(runner_dir)/name,pin))

def require_match(bundles,runner_dir=RUNNER_DIR) -> None:
    from colab_service import ColabError
    from colab_inputs import ADMISSION_MESSAGES
    if any(mismatches(bundle.get('runner_sources'),runner_dir) for bundle in bundles):
        raise ColabError(ADMISSION_MESSAGES['runner_pin_mismatch'])
