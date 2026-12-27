"""Offline CPU Whisper child. Only invoked with server-created JSON, never uploads.

Keep model loading outside the WebUI process and release its RAM after each job.
"""
import hashlib
import json
import os
from pathlib import Path
import sys


def main():
    os.environ.update(CUDA_VISIBLE_DEVICES="", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2")
    import numpy as np
    import torch
    import whisper
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    spec = json.loads(Path(sys.argv[1]).read_text())
    weights = Path(spec["weights"])
    # Never let load_model download or replace a runtime model. Verify existing
    # trusted weights against Whisper's own registry before unpickling them.
    expected = whisper._MODELS[spec["model"]].split("/")[-2]
    with weights.open("rb") as stream:
        sha = hashlib.file_digest(stream, "sha256").hexdigest()
    if sha != expected:
        raise ValueError("Installed ASR checkpoint checksum mismatch")
    memory = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    if int(memory["MemAvailable"].split()[0]) < 6 * 1024 * 1024:
        raise ValueError("ASR needs 6 GiB available host memory")
    samples = np.fromfile(spec["pcm"], dtype="<f4")
    model = whisper.load_model(str(weights), device="cpu")
    result = model.transcribe(samples, language=spec["language"], word_timestamps=True,
                              fp16=False, condition_on_previous_text=False, temperature=0,
                              verbose=False)
    words = [{"start": w["start"], "end": w["end"], "text": w["word"]}
             for segment in result["segments"] for w in segment.get("words", [])]
    Path(spec["output"]).write_text(json.dumps({"words": words, "model": spec["model"],
        "model_sha256": sha, "engine": "openai-whisper", "engine_version": whisper.__version__,
        "language": result.get("language"), "device": "cpu"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
