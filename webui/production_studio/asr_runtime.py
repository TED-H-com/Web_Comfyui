"""Offline, explicitly configured Qwen ASR runtime and immutable model inventory."""
import hashlib
import json
import os
from pathlib import Path
import stat
import threading

LOCK_PATH = Path(__file__).with_name('qwen_asr_lock.json')
MODEL = 'Qwen3-ASR-1.7B'
_lock = threading.Lock()
_verified: dict[tuple, bool] = {}


def specification():
    return json.loads(LOCK_PATH.read_text())


def verified_model(root):
    """Verify pinned bytes, caching by inode and both modification/change times."""
    root = Path(root)
    pinned = specification()
    if not root.is_dir():
        return False
    try:
        # Transformers may prefer optional files such as tokenizer.json or a
        # single model.safetensors over the reviewed sharded/tokenizer inputs.
        # Check the directory even on cache hits so added files cannot silently
        # change the model selected by from_pretrained().
        allowed = {item['path'] for item in pinned['files']}
        allowed.update({'README.md', 'LICENSE', '.gitattributes', 'castle-model.json', '.cache'})
        if any(path.name not in allowed for path in root.iterdir()):
            return False
        for item in pinned['files']:
            path = root / item['path']
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_size != item['bytes']:
                return False
            key = (str(path), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, item.get('sha256'), item.get('git_blob_sha1'))
            with _lock:
                if key in _verified:
                    continue
            sha = hashlib.sha256() if item.get('sha256') else hashlib.sha1()
            if not item.get('sha256'):
                sha.update(f'blob {info.st_size}\0'.encode())
            with path.open('rb') as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b''):
                    sha.update(block)
            valid = sha.hexdigest() == (item['sha256'] if item.get('sha256') else item['git_blob_sha1'])
            after = path.lstat()
            if not valid or (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) != key[1:6]:
                return False
            with _lock:
                if len(_verified) >= 128:
                    _verified.clear()
                _verified[key] = True
        return True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def runtime():
    """No implicit install, fallback, GPU selection, or network request."""
    python = os.environ.get('CASTLE_STUDIO_QWEN_ASR_PYTHON', '')
    model = os.environ.get('CASTLE_STUDIO_QWEN_ASR_MODEL_DIR', '')
    interpreter, root = Path(python), Path(model)
    receipt = interpreter.parent.parent / 'castle-qwen-asr-runtime.json'
    ready = False
    if python and model and interpreter.is_absolute() and root.is_absolute() and interpreter.is_file():
        try:
            record = json.loads(receipt.read_text())
            pinned = specification()
            ready = (record.get('schema_version') == 1 and record.get('import_verified') is True
                     and record.get('packages') == pinned['packages']
                     and record.get('qualified_model_revision') == pinned['revision'] and verified_model(root))
        except (OSError, ValueError, TypeError, AttributeError):
            ready = False
    # Binding a job to the lock makes an approved source revision change explicit.
    return interpreter, MODEL, LOCK_PATH, ready


def model_directory():
    return Path(os.environ['CASTLE_STUDIO_QWEN_ASR_MODEL_DIR'])
