#!/usr/bin/env python3
"""Run exactly one local test and record only a version-bound success."""
import argparse
from pathlib import Path
import struct
import sys
import tempfile
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from webui import index_tts, local_text, runtime_evidence


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--comfy", default=local_text.DEFAULT_COMFY_URL)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--ollama")
    choice.add_argument("--authorized-wav", type=Path)
    args = parser.parse_args()
    if args.ollama:
        engine = "ollama"
        binding = local_text.binding(args.ollama)
        result = local_text.generate_text("Reply with one word.", "Name one primary color.",
                                          base_url=args.ollama, comfy_url=args.comfy)
        if not result["text"] or local_text.binding(args.ollama) != binding:
            raise RuntimeError("model or version changed")
    else:
        engine = "index-tts25"
        config = index_tts.runtime()
        if not index_tts.runtime_readiness()["ready"]:
            raise RuntimeError("install the reviewed runtime first")
        binding = index_tts.binding(config)
        with local_text.SharedGpuLock(local_text.PRODUCTION_GPU_LOCK):
            local_text._require_idle_gpu(args.comfy)
            cache = Path.home() / ".cache"
            cache.mkdir(exist_ok=True)
            with tempfile.TemporaryDirectory(dir=cache) as folder:
                output = Path(folder) / "probe.wav"
                index_tts.run_worker(args.authorized_wav, output, "這是離線語音驗證。", "ZH", config=config)
                with wave.open(str(output), "rb") as stream:
                    frames = stream.getnframes()
                    if stream.getsampwidth() != 2 or not .5 < frames / stream.getframerate() < 60:
                        raise RuntimeError("unexpected sample format")
                    raw = stream.readframes(frames)
                    if (len(raw) != frames * stream.getnchannels() * 2 or
                            max(abs(n) for n, in struct.iter_unpack("<h", raw)) <= 200):
                        raise RuntimeError("silent or incomplete synthesis")
            if binding != index_tts.binding(config):
                raise RuntimeError("speech runtime changed")
    runtime_evidence.record(engine, binding)
    print(engine, "local execution verified")


if __name__ == "__main__":
    main()
