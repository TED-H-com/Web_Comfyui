#!/usr/bin/env python3
"""One offline IndexTTS 2.5 request, invoked only by the Castle ComfyUI node."""
from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
import sys
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from webui.index_tts import validate_text, verify_models, verify_source


def main() -> int:
    try:
        if os.environ.get("CASTLE_INDEXTTS_OFFLINE_SANDBOX") != "1" or len(sys.argv) != 2:
            raise ValueError("offline executor required")
        path = Path(sys.argv[1])
        if not path.is_file() or path.stat().st_size > 32768:
            raise ValueError("invalid request")
        spec = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(spec, dict) or set(spec) != {"source_dir", "model_dir", "reference", "output", "text", "language"}:
            raise ValueError("invalid request")
        text, language = validate_text(spec["text"], spec["language"])
        source, models, reference, output = (Path(spec[k]) for k in ("source_dir", "model_dir", "reference", "output"))
        if (not all(p.is_absolute() for p in (source, models, reference, output))
                or output.exists() or reference.is_symlink() or not reference.is_file()
                or reference.stat().st_size > 8 * 1024 * 1024):
            raise ValueError("invalid media")
        verify_source(source)
        verify_models(models)
        with wave.open(str(reference), "rb") as audio:
            if (audio.getnchannels() != 1 or audio.getsampwidth() != 2
                    or not 8000 <= audio.getframerate() <= 96000
                    or not .5 <= audio.getnframes() / audio.getframerate() <= 30):
                raise ValueError("invalid reference")
        os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", MODELSCOPE_OFFLINE="1")
        sys.path.insert(0, str(source))
        # Upstream prints model paths even with verbose=False. Keep both its
        # imports and inference silent; only a fixed result code reaches callers.
        with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            import torch
            from indextts.infer_v2_5 import IndexTTS2
            if not torch.cuda.is_available():
                raise RuntimeError("GPU unavailable")
            torch.set_num_threads(2)
            engine = IndexTTS2(cfg_path=str(models / "config.yaml"), model_dir=str(models),
                               device="cuda:0", use_bf16=True, use_qwen_emo=False,
                               use_cuda_kernel=False, use_deepspeed=False, use_accel=False, use_torch_compile=False)
            engine.infer(spk_audio_prompt=str(reference), text=text, output_path=str(output), lang=language,
                         verbose=False, use_emo_text=False, use_random=False, stream_return=False,
                         max_text_tokens_per_segment=120, max_mel_tokens=1500)
        return 0
    except Exception:
        print("INDEXTTS_WORKER_FAILED", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
