# Web_Comfyui

**v1.1.1** · [版本發布](https://github.com/TED-H-com/Web_Comfyui/releases) · [更新紀錄](CHANGELOG.md) · [說明站](https://ted-h-com.github.io/Web_Comfyui/) · [互動示範](https://ted-h-com.github.io/Web_Comfyui/demo/) · [English](README.md)

Qwen 離線語音辨識改用獨立 CPU 環境。升級時請[重新驗證模型與執行環境](docs/qwen-asr.md)。

連接獨立安裝 ComfyUI 的本機 Web UI，在同一控制台管理角色、素材、工作流與生成任務。不附帶模型、自訂節點、帳號或個人素材。介面與說明站支援繁體中文及英文。

## 功能

- **圖片：** Z-Image 與 Qwen 2.1 文生圖、指令改圖、角色寫真、多角度參考及保留原人物的背景合成。各路線需安裝文件列出的模型與節點。
- **影片：** 圖生影片、首尾幀影片、跳舞、換人、對嘴、循環接龍與 H3 原生有聲影片表單。
- **聲音：** 本機語音生成、聲音克隆、簡報配音與聲音庫；IndexTTS 2.5 轉接器仍等待推論驗證，生成維持停用。選用語音執行環境需另外安裝。
- **音樂：** 明確選用 MiniMax-Music3 或 YuE2 的本機表單，以及 StarCandyMusic 等工作庫來源。模型與執行環境需另外安裝；三項新增音訊工具提供說明，但尚無公開實跑示範。詳見[來源與驗證狀態](docs/audio-model-integration.md)。
- **角色：** 參考照片、角色工作區、寫真搭配及使用者管理的素材庫。建立角色資料本身不會訓練模型。
- **執行位置／託管路線：** 本機、Google Colab、AutoIP、Comfy Cloud 與 RunningHub。可用性取決於功能、配方、帳號及後端準備狀態；估價與工作日誌追蹤提交，列出平台不代表所有工作流已通過驗證。
- **工作庫：** 248 個條目，包含 46 份可下載圖，以及方法與上游參考。使用前可查看來源版本、模型、節點、授權及驗證程度。
- **說明：** 26 項依原始碼整理的工具說明，另含建立角色，附節點圖或明確標示的服務流程示意圖。僅有說明的工具明確停用生成示範。

[靜態示範](https://ted-h-com.github.io/Web_Comfyui/demo/) 提供 107 個預備案例，使用正式表單、模擬示範硬碟與標示清楚的進度，不會排程生成、讀取你的本機檔案或呼叫供應商。實跑紀錄與預製介面範例分別標示；預製媒體不代表畫面上的工作流已驗證。[來源紀錄](webui/docs/examples/provenance.json) 記錄實際引擎及 CPU／GPU 裝置。硬體選單是規劃估計，不是效能測試；雙卡顯存不會合併。

## 本機快速開始

使用原生 Linux 與 Python 3.11+。WSL2 是尚未驗證的目標；若要嘗試，請讓兩個程式在同一 Linux 發行版執行，原始碼與狀態放在 Linux 檔案系統。啟動器不支援原生 Windows 或 macOS。

1. 依 [官方指南](https://docs.comfy.org/installation/manual_install) 獨立安裝 ComfyUI，在它自己的 Python 環境執行 `python main.py --listen 127.0.0.1 --port 8188`。確認 http://127.0.0.1:8188 可開啟節點編輯器，並保持執行。
2. 另開終端機，解壓縮 [main 原始碼 ZIP](https://github.com/TED-H-com/Web_Comfyui/archive/refs/heads/main.zip) 後進入該資料夾，或使用 Git：

```bash
git clone https://github.com/TED-H-com/Web_Comfyui.git
cd Web_Comfyui
```

在任一來源資料夾建立 Web UI 環境。以下保留既有 `.env`：

```bash
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-webui.txt
if [ ! -e .env ] && [ ! -L .env ]; then
  (umask 077; set -C; cat .env.example > .env)
fi
```

版本需為 3.11 以上。修改 `.env` 的 `COMFY_HOME`，對應你的 ComfyUI 位置（預設 `~/comfyui`），然後執行：

```bash
.venv/bin/python run.py --check
.venv/bin/python run.py
```

3. 開啟 http://127.0.0.1:8190，設定至少八字元的本機管理員密碼。完成設定後會直接登入；沒有預設帳號或密碼。

`--check` 只報告基本依賴與 loopback ComfyUI 連線，不安裝軟體或執行模型。通過不代表工作流或 GPU 生成已驗證。Ctrl+C 停止 Web UI；ComfyUI 分開管理。詳見 [安裝與排錯](docs/installation.md)。

`install.sh` 是另行使用、針對釘選 Blackwell／CUDA 環境的進階 ComfyUI 佈署腳本，會更動依賴、節點、修補與工作流連結，不是本快速開始的必要步驟。選用旗標可佈署模型素材及 Ollama 元件。[使用前先讀適用範圍](docs/installation.md#optional-advanced-provisioner)。

## 驗證狀態

已驗證：原生 Linux 上的自動化 CPU 測試與瀏覽器測試。尚未驗證：WSL2，以及本版本在真實 GPU 上的完整執行。在後續版本說明更新之前，請將這兩項視為未驗證。

歷史示範收據只描述當次記錄的引擎、裝置與工作流，不代表所有功能或 v1.1.1 的完整 GPU 執行已驗證。靜態圖檢查與模擬供應商測試無法證明 GPU 執行。

## 試演模式

Colab 託管的 VOICE 路線為 **Preview / 試演模式**。它尚未通過資格驗證，控制台標示 `Preview / 試演模式`（英文介面顯示 `Preview mode`），僅管理員可使用，而且不會自行啟動。必須由管理員明確操作並完成環境資格驗證；缺少釘選依賴時會拒絕執行。本機語音生成是一般功能，仍需安裝對應依賴。詳見 [Colab 設定與限制](docs/colab.md)。

## 使用工作庫

開啟 **工作庫 / Workflow library**，依分類、來源或內容類型篩選，查看卡片需求與授權。

| 標示 | 意義 |
| --- | --- |
| 可下載工作流 | 提供本機 JSON 下載。 |
| 方法與參數 | 含設定與前置條件的方法，不是可執行圖。 |
| 上游參考 | 連到上游，不附帶 JSON。 |

**檢查 ComfyUI 節點與模型** 比對已註冊節點與可辨認載入器選項，分開顯示缺件及未知檢查；符合不代表權重完整、顯存足夠或成果品質。**載入 ComfyUI** 儲存視覺圖供原生編輯器使用，不排程生成或安裝依賴。相同圖可重複匯入，衝突的既存圖不會覆寫。生成表單通常由程式自行組圖，與社群 JSON 分開。[第一個工作流](docs/getting-started.md) · [涵蓋範圍與限制](docs/workflow-coverage.md)。

## 外部服務與金鑰

產品不需要任何外部金鑰即可執行；本機 ComfyUI 仍需安裝所選工作流的模型與節點。選用 API、託管帳號及語音環境必須明確設定，不會搜尋相鄰專案的憑證。AutoIP、Comfy Cloud 與 RunningHub 帳號透過控制台設定自己的憑證，沒有固定的環境金鑰名稱。沒有單一金鑰能啟用全部工作流。

`run.py` **只解析本簽出目錄的 `.env`**，使用簡單 `KEY=VALUE`，不執行 shell 指令或展開 `$VARIABLES`，請勿 `source`。既有程序環境設定優先，包含公開／舊名稱的對應。修改後重啟 Web UI，或使用下列單行程序設定。請在本機替換佔位值；指令只設定組態，OAuth 用戶端、回呼、控制器與帳號仍需依文件完成設定。Google Drive 需要兩項用戶端憑證；請註冊本機回呼或明確指定已註冊回呼。`WEB_COMFYUI_*` 在啟動時對應至舊 `CASTLE_*` 名稱。

| 變數 | 功能與空白行為 | 單行啟動範例 |
| --- | --- | --- |
| `OPENAI_API_KEY` | OpenAI 貼文生成；空白時停用，但明確指定的金鑰檔仍可提供金鑰。 | `OPENAI_API_KEY='<your-key>' .venv/bin/python run.py` |
| `GEMINI_API_KEY` | Gemini 貼文生成；空白時停用，但明確指定的金鑰檔仍可提供金鑰。 | `GEMINI_API_KEY='<your-key>' .venv/bin/python run.py` |
| `WEB_COMFYUI_VOICE_LAB_ENV` | 明確指定上述兩項 API 的本機 KEY=VALUE 金鑰檔；空白不讀取。 | `WEB_COMFYUI_VOICE_LAB_ENV='/absolute/private/api-settings' .venv/bin/python run.py` |
| `WEB_COMFYUI_GOOGLE_CLIENT_ID` | Google Drive OAuth 用戶端 ID；空白停用 Drive OAuth。 | `WEB_COMFYUI_GOOGLE_CLIENT_ID='<your-client-id>' .venv/bin/python run.py` |
| `WEB_COMFYUI_GOOGLE_CLIENT_SECRET` | Google Drive OAuth 用戶端密鑰；空白停用 Drive OAuth。 | `WEB_COMFYUI_GOOGLE_CLIENT_SECRET='<your-client-secret>' .venv/bin/python run.py` |
| `WEB_COMFYUI_GOOGLE_REDIRECT_URI` | 已註冊的 Google Drive 回呼；空白採用本機回呼，未設定用戶端憑證時 OAuth 關閉。 | `WEB_COMFYUI_GOOGLE_REDIRECT_URI='<your-registered-callback>' .venv/bin/python run.py` |
| `WEB_COMFYUI_BREEZY_URL` | 另行安裝的 BreezyVoice 端點；空白停用此語音後端。 | `WEB_COMFYUI_BREEZY_URL='http://127.0.0.1:8231' .venv/bin/python run.py` |
| `WEB_COMFYUI_COLAB_PYTHON` | 另行安裝的 Colab 控制器 Python 絕對路徑；空白停用其橋接。 | `WEB_COMFYUI_COLAB_PYTHON='/absolute/path/to/colab-controller/bin/python' .venv/bin/python run.py` |
| `AISISTER_BASE` | 明確指定場景插畫服務來源；空白不設定遠端 worker，預設關閉。 | `AISISTER_BASE='<your-service-origin>' .venv/bin/python run.py` |
| `WEB_COMFYUI_AUTOIP_WEBHOOK_ACCOUNT_ID` | 選用 AutoIP webhook 帳號對應；保留空白範例的註解以沿用 `local-autoip`。啟用空白 ID 無效。 | `WEB_COMFYUI_AUTOIP_WEBHOOK_ACCOUNT_ID='<your-account-id>' .venv/bin/python run.py` |
| `WEB_COMFYUI_AUTOIP_WEBHOOK_URL` | 選用 AutoIP 回呼網址；空白不傳送回呼設定。 | `WEB_COMFYUI_AUTOIP_WEBHOOK_URL='<your-callback-url>' .venv/bin/python run.py` |
| `WEB_COMFYUI_ACCESS_TEAM_DOMAIN` | 選用 Cloudflare Access 團隊身分驗證；空白停用此身分來源。 | `WEB_COMFYUI_ACCESS_TEAM_DOMAIN='<your-team-domain>' .venv/bin/python run.py` |
| `WEB_COMFYUI_CANONICAL_WEB_ORIGIN` | 選用瀏覽器標準來源；空白不啟用標準來源重新導向。 | `WEB_COMFYUI_CANONICAL_WEB_ORIGIN='<your-ui-origin>' .venv/bin/python run.py` |
| `WEB_COMFYUI_ALLOWED_ORIGIN_HOSTS` | 額外允許的瀏覽器主機；空白保留 loopback 預設。 | `WEB_COMFYUI_ALLOWED_ORIGIN_HOSTS='<your-ui-host>' .venv/bin/python run.py` |
| `WEB_COMFYUI_OPERATOR_EMAIL` | 選用受限工具操作者身分；空白不加入帳號身分（本機管理員仍可操作）。 | `WEB_COMFYUI_OPERATOR_EMAIL='<your-operator-identity>' .venv/bin/python run.py` |
| `WEB_COMFYUI_CLAUDE_CLI` | 選用已授權 Claude CLI 生成貼文；空白停用此選項。 | `WEB_COMFYUI_CLAUDE_CLI='/absolute/path/to/claude' .venv/bin/python run.py` |
| `WEB_COMFYUI_POST_OPENAI_MODEL` | OpenAI 模型選擇；保留空白範例的註解以沿用 `gpt-4o-mini`，無金鑰不呼叫 API。 | `WEB_COMFYUI_POST_OPENAI_MODEL='<your-model>' .venv/bin/python run.py` |
| `WEB_COMFYUI_POST_GEMINI_MODEL` | Gemini 模型選擇；保留空白範例的註解以沿用 `gemini-2.5-flash`，無金鑰不呼叫 API。 | `WEB_COMFYUI_POST_GEMINI_MODEL='<your-model>' .venv/bin/python run.py` |

場景插畫服務預設關閉，需另行啟用 worker、準備 manifest 與受限權杖檔；只設定來源不會啟動。單獨設定 webhook 網址也不會建立 AutoIP 帳號。Web UI 與 ComfyUI 維持 loopback 監聽，來源設定不改變綁定位址。說明站的選用推薦連結揭露推薦碼及關係：[AutoIP](docs/autoip-cloud-demo.md) · [RunningHub](docs/runninghub-referral.md)。

## 設定與資料

永久狀態預設為 `~/.local/share/web-comfyui`，快取為 `~/.cache/web-comfyui`，暫存檔位於快取的磁碟 `tmp` 目錄；可用 `WEB_COMFYUI_DATA_DIR`、`WEB_COMFYUI_CACHE_DIR` 及 `WEB_COMFYUI_TMP_DIR` 覆寫。生成媒體存於 ComfyUI 設定的輸出目錄。`.env`、憑證、資料庫與個人角色／聲音／媒體不得放進 Git。經審核且雜湊釘選的公開文件範例是有限例外，不是執行期資料目錄例外。

選用本機執行環境必須明確設定。`.env.example` 中 IndexTTS 的空白範例請保持註解，直到填入真實路徑；啟用空白路徑不代表採用預設值。這些設定不會安裝模型、啟動服務，也不代表推論品質已驗證。

| 變數 | 功能與未設定／空白行為 |
| --- | --- |
| `WEB_COMFYUI_LOCAL_TEXT_URL` | 明確指定 Ollama 的 loopback HTTP 來源，例如 `http://127.0.0.1:18134`；未設定或空白時不探測、不送出本機文字請求。服務須事先啟動並提供釘選的 `qwen3.8:27b-q4_K_M` 模型。 |
| `WEB_COMFYUI_INDEXTTS_PYTHON` | 獨立 IndexTTS Python 環境中執行檔的絕對路徑；未設定時 IndexTTS 不可用。 |
| `WEB_COMFYUI_INDEXTTS_SOURCE_DIR` | `webui/index_tts.py` 所釘選、未修改的原始碼簽出絕對路徑；未設定時 IndexTTS 不可用。 |
| `WEB_COMFYUI_INDEXTTS_MODEL_DIR` | 包含 `webui/index_tts_lock.json` 所釘選模型檔案與安裝收據的絕對目錄；未設定時使用 `~/comfyui/models/tts/indextts-2.5`。檔案缺漏或異動時環境不可用。 |
| `WEB_COMFYUI_INDEXTTS_WORKER` | 選用 worker 腳本絕對路徑；未設定時使用本簽出的 `scripts/indextts_worker.py`，一般不需覆寫。 |
| `WEB_COMFYUI_REEL_VOICE_LAB_ROOT` | 選用且已存在的 Reel 聲音環境目錄，內含 `refs.json`；未設定或空白時使用已設定影片來源連結的父目錄。這項設定不會自行恢復排程。 |

IndexTTS 透過另行安裝的 `comfy_nodes/castle_indextts` 節點執行，需要 Linux bubblewrap 及獨立依賴。請在 ComfyUI 程序以對應的 `CASTLE_INDEXTTS_*` 名稱設定相同路徑；`run.py` 會替 UI 程序轉換公開別名，但不會改動獨立執行中的 ComfyUI。離線 worker 的內部啟動標記由父程序設定，不是使用者的啟用開關。環境就緒與完成語音生成驗證是不同狀態。

每天使用時，先啟動 ComfyUI，再於本簽出執行 `.venv/bin/python run.py`。更新時保留環境與資料，依 [Git 與 ZIP 升級說明](docs/installation.md#daily-use-and-updates) 操作。

## 開發

標準開發指令為 `make lint`、`make typecheck`、`make test` 與 `make check`。詳見 [開發設定與檢查](docs/development.md)。以 `python3 scripts/build_docs.py` 建置說明站；發布也需通過 `python3 scripts/check_public_release.py --root .site` 與 `python3 scripts/check_public_release.py`。

## 授權

WebUI 原始碼採 GPL-3.0：[LICENSE](LICENSE)。第三方工作流、模型權重、自訂節點及執行環境保留各自授權。詳見 [NOTICE.md](NOTICE.md)、[工作流來源範圍](docs/workflow-coverage.md) 及釘選來源清單。工作庫連結不代表獲得重散布許可。

### 本機剪輯與轉錄

以管理員或操作員登入後，開啟「剪輯與成片」`#/edit`。需安裝支援 H.264、AAC、libass 的 FFmpeg 及 ffprobe。上傳素材、逐鏡裁切、選片、加入 SRT／VTT 字幕並輸出 MP4。每次輸出先核對儲存版本，資料只留在設定的本機資料夾，沒有連接對外發布服務。

- `WEB_COMFYUI_STUDIO_DAILY_RENDER_SECONDS` 設定每日輸出秒數，未設定時不限。
- `WEB_COMFYUI_STUDIO_ASR_PYTHON` 指定獨立的 Python 3.11+、OpenAI Whisper、CPU PyTorch 環境。`WEB_COMFYUI_STUDIO_ASR_CACHE` 指向預先下載的權重資料夾，`WEB_COMFYUI_STUDIO_ASR_MODEL` 選 tiny、base、small 或 medium。含時間資訊的台詞可預覽為字幕。
- `WEB_COMFYUI_STUDIO_QWEN_ASR_PYTHON` 和 `WEB_COMFYUI_STUDIO_QWEN_ASR_MODEL_DIR` 分別指定獨立的 Qwen ASR 執行環境與已驗證模型資料夾。僅提供無時間軸逐字稿。詳見[本機處理說明](docs/local-editing.md)，未用的設定請保持註解。

[本機執行驗證與 LTX 啟用](docs/local-runtimes.md)
