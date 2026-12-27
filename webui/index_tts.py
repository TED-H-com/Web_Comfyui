"""IndexTTS 2.5 admission and isolated worker contract (no model imports)."""
from __future__ import annotations

import json
from functools import lru_cache
import hashlib
import os
from typing import TYPE_CHECKING
from pathlib import Path
import re
import shutil
import signal
import subprocess
import time


SOURCE_COMMIT = "d9e41aac89fd00b3d71497fddb287b7f24613712"
MODEL_COMMIT = "c39ce5ba981572cb187443877ff559dfb246ce63"
MODEL_LOCK = Path(__file__).with_name("index_tts_lock.json")
MODEL_RECEIPT = "castle-manifest.json"
MODEL_REVISIONS = {
    "IndexTeam/IndexTTS-2.5": MODEL_COMMIT,
    "facebook/w2v-bert-2.0": "da985ba0987f70aaeb84a80f2851cfac8c697a7b",
    "funasr/campplus": "4fabf087b172c8d3c2e461a824025321bfab0240",
    "nvidia/bigvgan_v2_22khz_80band_256x": "633ff708ed5b74903e86ff1298cf4a98e921c513",
}
LANGUAGES = ("ZH", "EN", "JA", "ES", "AR")
MODEL_FILES = (
    "config.yaml", "gpt.pth", "s2mel.pth", "codec.pth", "feat1.pt", "feat2.pt",
    "wav2vec2bert_stats.pt", "multilingual_zh_ja_yue_char_del.tiktoken",
    "hf_cache/w2v-bert-2.0/config.json", "hf_cache/w2v-bert-2.0/preprocessor_config.json",
    "hf_cache/w2v-bert-2.0/model.safetensors", "hf_cache/campplus_cn_common.bin",
    "hf_cache/bigvgan/config.json", "hf_cache/bigvgan/bigvgan_generator.pt",
)
FEATURES = [{
    "id": "index-tts25", "studio": "voice", "kind": "generate", "builder": "index_tts25",
    "title": "IndexTTS 2.5 語音", "subtitle": "參考聲音與多語文字", "toolGroup": "voice",
    "versionLabel": "IndexTTS 2.5", "requiredNodes": ["LoadAudio", "CastleIndexTTS25", "SaveAudio"],
    "requiredModels": [], "requiredPaths": ["tts/indextts-2.5/" + name for name in (*MODEL_FILES, "LICENSE", MODEL_RECEIPT)],
    "uploads": [{"id": "voice", "label": "參考聲音", "accept": "audio/*", "required": True}],
    "fields": [
        {"id": "text", "type": "textarea", "label": "要生成的文字", "default": "", "rows": 5,
         "required": True, "maxLength": 1000},
        {"id": "language", "type": "select", "label": "語言", "default": "ZH", "options": [
            {"value": "ZH", "label": "中文"}, {"value": "EN", "label": "English"},
            {"value": "JA", "label": "日本語"}, {"value": "ES", "label": "Español"},
            {"value": "AR", "label": "العربية"}]},
    ],
    "note": "使用你有權使用的參考聲音，建議 3–20 秒清楚的人聲。每次獨立載入模型，完成後釋放 GPU。",
}]


def validate_text(text: object, language: object) -> tuple[str, str]:
    if (not isinstance(text, str) or not text.strip() or len(text) > 1000
            or any(ord(c) < 32 and c not in "\n\r\t" for c in text)
            or any(0xD800 <= ord(c) <= 0xDFFF for c in text)):
        raise ValueError("IndexTTS 文字必須是 1–1000 字的有效文字")
    if not isinstance(language, str) or language not in LANGUAGES:
        raise ValueError("IndexTTS 不支援這個語言")
    return text, language


def build_prompt(settings: dict, uploads: dict, object_info: dict) -> dict:
    if not isinstance(settings, dict) or not isinstance(uploads, dict):
        raise ValueError("IndexTTS 設定格式無效")
    text, language = validate_text(settings.get("text"), settings.get("language", "ZH"))
    voice = uploads.get("voice")
    if (not isinstance(voice, str) or not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,199}", voice)
            or voice in {".", ".."} or set(uploads) != {"voice"}):
        raise ValueError("請提供已上傳的參考聲音")
    prefix = settings.get("prefix", "Castle/index-tts25")
    if (not isinstance(prefix, str) or len(prefix) > 200
            or not re.fullmatch(r"Castle(?:/[A-Za-z0-9_.-]+)+", prefix)
            or any(p in {".", ".."} for p in prefix.split("/"))):
        raise ValueError("IndexTTS 輸出位置無效")
    if not isinstance(object_info, dict) or any(not isinstance(object_info.get(n), dict) for n in FEATURES[0]["requiredNodes"]):
        raise ValueError("IndexTTS 本機節點尚未就緒")
    return {
        "1": {"class_type": "LoadAudio", "inputs": {"audio": voice}},
        "2": {"class_type": "CastleIndexTTS25", "inputs": {
            "reference": ["1", 0], "text": text, "language": language}},
        "3": {"class_type": "SaveAudio", "inputs": {"audio": ["2", 0], "filename_prefix": prefix}},
    }


def runtime() -> dict[str, Path]:
    app = Path(__file__).resolve().parents[1]
    return {
        "python": Path(os.environ.get("CASTLE_INDEXTTS_PYTHON", "/nonexistent/index-tts-python")),
        "source": Path(os.environ.get("CASTLE_INDEXTTS_SOURCE_DIR", "/nonexistent/index-tts-source")),
        "models": Path(os.environ.get("CASTLE_INDEXTTS_MODEL_DIR", str(Path.home() / "comfyui/models/tts/indextts-2.5"))),
        "worker": Path(os.environ.get("CASTLE_INDEXTTS_WORKER", str(app / "scripts/indextts_worker.py"))),
    }


def _read_receipt(path: Path) -> dict:
    if not path.is_file() or not 0 < path.stat().st_size <= 65536:
        raise ValueError("IndexTTS 模型安裝記錄無效")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("IndexTTS 模型安裝記錄無效")
    return value


def _model_entries(root: Path) -> list[dict]:
    expected = _read_receipt(MODEL_LOCK)
    receipt = root / MODEL_RECEIPT
    if not receipt.resolve().is_relative_to(root) or _read_receipt(receipt) != expected:
        raise ValueError("IndexTTS 模型安裝記錄與核准版本不符")
    entries = expected.get("models")
    if (expected.get("schema_version") != 1 or not isinstance(entries, list)
            or len(entries) != len(MODEL_FILES) + 1
            or any(not isinstance(row, dict) or not isinstance(row.get("file"), str) for row in entries)
            or {row.get("file") for row in entries} != {*MODEL_FILES, "LICENSE"}):
        raise ValueError("IndexTTS 模型版本鎖定無效")
    for entry in entries:
        if (not isinstance(entry.get("repo"), str) or entry["repo"] not in MODEL_REVISIONS
                or entry.get("revision") != MODEL_REVISIONS[entry["repo"]]
                or type(entry.get("bytes")) is not int or entry["bytes"] <= 0
                or not isinstance(entry.get("sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])):
            raise ValueError("IndexTTS 模型版本鎖定無效")
    return entries


def _identity(path: Path) -> tuple[int, ...]:
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


@lru_cache(maxsize=32)
def _verify_model_file(path: str, expected_hash: str, identity: tuple[int, ...]) -> None:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        while chunk := stream.read(4 * 1024 * 1024):
            digest.update(chunk)
    if digest.hexdigest() != expected_hash or _identity(Path(path)) != identity:
        raise ValueError("IndexTTS 模型內容與核准版本不符")


def verify_models(root: Path) -> None:
    resolved = root.resolve(strict=True)
    for entry in _model_entries(resolved):
        item = resolved / entry["file"]
        if not item.is_file() or not item.resolve().is_relative_to(resolved):
            raise ValueError("IndexTTS 模型或離線依賴尚未完整安裝")
        identity = _identity(item)
        if identity[2] != entry["bytes"]:
            raise ValueError("IndexTTS 模型或離線依賴尚未完整安裝")
        _verify_model_file(str(item), entry["sha256"], identity)


def verify_source(root: Path) -> None:
    """Require the reviewed checkout, including its tracked working-tree bytes."""
    try:
        source = root.resolve(strict=True)
        if not (source / "indextts/infer_v2_5.py").is_file():
            raise ValueError("IndexTTS 原始碼版本與核准記錄不符")
        def git(*args: str) -> str:
            return subprocess.run(["git", "-C", str(source), "--literal-pathspecs", *args],
                                  capture_output=True, text=True, check=True, timeout=5).stdout.strip()
        if (Path(git("rev-parse", "--show-toplevel")).resolve() != source
                or git("rev-parse", "HEAD") != SOURCE_COMMIT):
            raise ValueError("IndexTTS 原始碼版本與核准記錄不符")
        git("diff", "--no-ext-diff", "--quiet", "HEAD", "--", ".")
        if git("ls-files", "--others", "--exclude-standard", "--", "indextts"):
            raise ValueError("IndexTTS 原始碼版本與核准記錄不符")
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("IndexTTS 原始碼版本與核准記錄不符") from error


def binding(config: dict[str, Path]) -> dict:
    interpreter = config["python"].stat()
    return {**{k: str(v.absolute()) for k, v in config.items() if k != "worker"}, "worker": hashlib.sha256(config["worker"].read_bytes()).hexdigest(),
            "python_id": [interpreter.st_dev, interpreter.st_ino, interpreter.st_mtime_ns],
            "revision": MODEL_COMMIT}


def runtime_readiness() -> dict:
    """Installation checks are not evidence of a successful speech execution."""
    config = runtime()
    try:
        if (not config["python"].is_file() or not os.access(config["python"], os.X_OK)
                or not config["worker"].is_file() or not shutil.which("bwrap")):
            raise ValueError("IndexTTS 獨立執行環境尚未就緒")
        verify_source(config["source"])
        verify_models(config["models"])
    except (OSError, ValueError):
        return {"ready": False, "installation_ready": False, "qualified": False,
                "reason": "runtime_unavailable"}
    if TYPE_CHECKING or __package__:
        from .runtime_evidence import verified
    else:
        from runtime_evidence import verified
    if verified("index-tts25", binding(config)):
        return {"ready": True, "installation_ready": True, "qualified": True,
                "reason": "", "model": "IndexTTS-2.5", "revision": MODEL_COMMIT}
    return {"ready": True, "installation_ready": True, "qualified": False,
            "reason": "", "qualification_reason": "inference_not_verified",
            "model": "IndexTTS-2.5", "revision": MODEL_COMMIT}


def worker_command(config: dict[str, Path], spec_path: Path) -> list[str]:
    # Keep the isolated source environment writable for upstream FST caches.
    # The network namespace, not an offline environment hint, enforces no egress.
    bwrap = shutil.which("bwrap")
    if not bwrap:
        raise ValueError("IndexTTS 離線執行器尚未安裝")
    return [bwrap, "--die-with-parent", "--unshare-net", "--bind", "/", "/",
            "--proc", "/proc", "--dev-bind", "/dev", "/dev", "--chdir", str(config["source"]),
            str(config["python"]), "-B", str(config["worker"]), str(spec_path)]


def run_worker(reference: Path, output: Path, text: str, language: str, *, interrupt=None,
               timeout: float = 300, config: dict[str, Path] | None = None) -> None:
    text, language = validate_text(text, language)
    if not 0 < timeout <= 300:
        raise ValueError("IndexTTS 執行時間上限無效")
    config = config or runtime()
    verify_source(config["source"])
    verify_models(config["models"])
    spec = {"source_dir": str(config["source"].resolve()), "model_dir": str(config["models"].resolve()),
            "reference": str(reference.resolve()), "output": str(output.absolute()), "text": text, "language": language}
    spec_path = output.parent / "request.json"
    with spec_path.open("x", encoding="utf-8") as stream:
        os.chmod(spec_path, 0o600)
        json.dump(spec, stream, ensure_ascii=False)
    env = os.environ.copy()
    env.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_DATASETS_OFFLINE="1",
               MODELSCOPE_OFFLINE="1", CASTLE_INDEXTTS_OFFLINE_SANDBOX="1", OMP_NUM_THREADS="2")
    process = None
    try:
        process = subprocess.Popen(worker_command(config, spec_path), env=env, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        deadline = time.monotonic() + timeout
        while process.poll() is None:
            if interrupt is not None:
                interrupt()
            if time.monotonic() >= deadline:
                raise RuntimeError("IndexTTS 執行逾時，已停止工作")
            time.sleep(.1)
        if process.returncode != 0:
            raise RuntimeError("IndexTTS 執行失敗，未改用其他語音模型")
        if not output.is_file() or output.is_symlink() or not 44 < output.stat().st_size <= 64 * 1024 * 1024:
            raise RuntimeError("IndexTTS 未產生有效音訊")
    finally:
        if process is not None:
            # The worker may exit while an inherited child still owns resources.
            # Its session is ours; retire the entire group even after parent exit.
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=5)
        spec_path.unlink(missing_ok=True)
