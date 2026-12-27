# Local editing / 本機剪輯

Open `#/edit` on your own server. This operator/admin feature is absent from the static demo. Upload a PNG, JPEG, WebP, MP4, MOV, MKV, WebM or supported audio file (up to 256 MiB). Add shots, trim in seconds, review each cut and choose landscape, portrait or square. Each change saves a new revision. Stale writes are refused. Reload before continuing if another tab has edited the project. An interrupted CPU export requires explicit retry. Exporting never publishes.

在自己的伺服器登入後開啟 `#/edit`。本功能限操作員或管理員使用，靜態示範不連接剪輯服務。匯入不超過 256 MiB 的本機素材，加入時間軸、裁切並逐鏡採用後，選擇橫式、直式或方形輸出。另一分頁編輯後請重新載入。中斷的輸出需人工重試，匯出不會對外發布。

Use a separate CPU Python environment for speech recognition. Install compatible PyTorch, NumPy and openai-whisper. Place the exact Whisper checkpoint in the configured cache before starting. The worker checks its SHA-256 against the installed package registry and never fetches weights. For Qwen ASR, follow the [installation and qualification guide](qwen-asr.md) and see the [pinned inventory](../webui/production_studio/qwen_asr_lock.json) and [runtime checks](../webui/production_studio/asr_runtime.py). Missing evidence keeps that engine unavailable. The editor never infers word timestamps from untimed text. The renderer needs FFmpeg with libass and appropriate local fonts.

辨識需獨立 CPU 環境與事先安裝的模型。Whisper 會核對權重，Qwen ASR 需核對固定版本與執行環境紀錄。未提供時間的轉錄不會自動製作逐字字幕。請安裝支援 libass 的 FFmpeg 以及所需字型。

The edit model, browser and FFmpeg renderer are first-party implementations. The dialogue analysis design credits Dreamfab ([MIT notice](../webui/production_studio/licenses/Dreamfab-MIT.txt)). No external publishing, model weights, hosted projects, personal references or operations console are included.
