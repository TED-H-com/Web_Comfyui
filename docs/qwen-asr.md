# Local Qwen ASR and Whisper

Studio uses one owner-scoped speech queue for both engines. Choose an existing audio/video asset and request transcription; the queue stores the selected engine, source hash and model identity. Old jobs without an engine field continue to use Whisper. Selecting an unavailable Qwen runtime returns an error without substituting Whisper or a cloud provider.

Qwen3-ASR-1.7B runs in a separate CPU process and unloads when that process exits. It does not use ComfyUI's environment or reserve the generation GPU. Inputs must contain 0.1–90 seconds of audio. Each process has a ten-minute limit and requires at least 16 GiB available host memory. The normal queue admits two outstanding speech jobs per owner and eight globally, processing one at a time.

The reviewed Qwen integration returns transcription text, language and model revision. It does **not** install the separate forced-aligner and therefore returns no word timestamps. Untimed transcripts cannot create word captions or trim a clip automatically. Whisper retains its existing source-clock word evidence. Script comparison never passes the expected wording as a recognition prompt.

## Installation and qualification

Use a fresh Python 3.12 environment and an empty model directory. The [reviewed inventory](../webui/production_studio/qwen_asr_lock.json) covers the official Qwen3-ASR-1.7B-hf revision, all seven model files and their SHA-256 digests. This model uses native Transformers. A receipt from the earlier Qwen wrapper cannot authorize this revision. Preserve the previous environment and weights for rollback.

The [CPU lock](../requirements-qwen-asr.lock.txt) pins 40 distributions for Linux x86_64. Keep model weights and recordings outside the repository. The following commands install into a separate environment and verify an existing recording you own.

升級時使用全新的 Python 3.12 CPU 環境與空白模型目錄，保留舊版供回滾。確認七個模型檔案及其雜湊後，使用已獲授權的本機錄音完成離線驗證。新版本無法沿用舊版驗證紀錄。Qwen 僅提供文字，逐字時間請選用 Whisper。

```bash
uv venv --python 3.12 /absolute/runtime/qwen-asr
uv pip install --python /absolute/runtime/qwen-asr/bin/python --index-url https://download.pytorch.org/whl/cpu --no-deps torch==2.15.0+cpu
uv pip install --python /absolute/runtime/qwen-asr/bin/python --no-deps -r requirements-qwen-asr.lock.txt
uv pip check --python /absolute/runtime/qwen-asr/bin/python
/absolute/runtime/qwen-asr/bin/hf download Qwen/Qwen3-ASR-1.7B-hf --revision bcd2b5b7f32b480ab5790554cfa8347f246a14f3 --local-dir /absolute/models/qwen-asr
python3 scripts/qualify_qwen_asr.py --python /absolute/runtime/qwen-asr/bin/python --models /absolute/models/qwen-asr --audio /absolute/owned-recording.wav
```

Use an existing recording you are authorized to process. Qualification hashes the pinned local files, checks actual package imports, transcribes the recording offline and writes a runtime receipt only after nonempty CPU transcription succeeds. It does not install packages, synthesize audio, configure a service, or use a GPU. Optional `--result /new/private/result.json` retains the transcript in a mode-600 file; it must not already exist. Do not commit it.

After qualification, set both variables in the application's launch environment:

```bash
CASTLE_STUDIO_QWEN_ASR_PYTHON=/absolute/runtime/qwen-asr/bin/python
CASTLE_STUDIO_QWEN_ASR_MODEL_DIR=/absolute/models/qwen-asr
```

These are explicit operator settings; adding them to a documentation example does not activate a service. Missing settings, import qualification, source files or matching model hashes keep Qwen unavailable. Additional model or tokenizer files also keep it unavailable, because the loader could prefer them over the pinned files. Download metadata (`.cache`, `.gitattributes`, `README.md`, `LICENSE`, and `castle-model.json`) is allowed. Stop/restart only the application according to its deployment procedure after configuring it. Whisper's existing `CASTLE_STUDIO_ASR_*` settings are unchanged.

The HTTP request is the existing `POST /api/production-studio/assets/<asset-id>/speech` with `{"expected":"","language":"auto","engine":"qwen-asr"}`. Omitting `engine` selects `whisper`. Use the existing job/history endpoints to recover results after leaving the page. No database schema migration is required.

See the [official model card](https://huggingface.co/Qwen/Qwen3-ASR-1.7B-hf) and [Transformers documentation](https://huggingface.co/docs/transformers/model_doc/qwen3_asr).
