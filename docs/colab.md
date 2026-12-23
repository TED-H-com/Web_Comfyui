# Google Colab 與 H3

Web ComfyUI 的一般生成表單與角色單步生成表單提供 **執行位置 → Google Colab**。同一處也能選本機、AutoIP 或自動安排；支援條件、配方與任務成果在原表單顯示。完整 H3 專用參數仍可由 **資源 → Google Colab · H3 → 開啟 Colab** 使用。
管理員可直接從 **管理 → Google Colab 帳號**，或 **管理中心 → Google Colab 帳號**，新增帳號、完成授權、重新連接及更新餘額。這裡管理的是目前登入使用者自己的 Google 連線，不是全站共用帳號。
它使用 Google 官方 `google-colab-cli` 0.7.4 的傳輸實作，讓已選擇的 Google 帳號申請 GPU、執行 H3、下載成果並釋放 GPU。它不會改變本機 ComfyUI 的位址，也不需要公開 ComfyUI 或建立通道。

Colab 託管 VOICE 為 Preview / 試演模式，尚未通過資格驗證；控制台已標示，僅管理員可使用，不會自行啟動。本機語音生成是一般功能，仍需安裝對應依賴。

**驗證程度：來源研究、CPU 契約測試與模擬帳號的瀏覽器測試已完成。** 工作階段路線在 2026-11-13 以真實帳號於 A100 完成舞蹈與影片替換。Colab 語音尚未通過資格驗證：語音環境建置仍然失敗，此儲存庫不附帶釘選的 VoxCPM wheel，語音環境以 `voice_env_mismatch` 失敗關閉。首次連線後仍需用小型任務確認你自己的配額、GPU、驅動與依賴。公開示範站不提供這個付費執行入口。

每個已連接的 Google 帳號，Web 只開一個工作階段：所選等級的 GPU 執行環境（仍受 Colab 當下是否有機器影響）、依 `scripts/colab_session_overlays/` 釘選的獨立 CPython、覆疊與版本來啟動、上傳輸入、執行工作、送心跳，並在閒置、故障上限或狀態遺失時自己關閉。Web 沒在跑時，獨立租約清掃 `scripts/colab_lease_sweeper.py` 仍會釋放租約。使用者單元是 `scripts/systemd/web-comfyui-colab-lease-sweeper.service` 與 `.timer`，每 5 分鐘清掃一次。單元假設簽出位於 `~/Web_Comfyui`、Web 使用該目錄的 `.venv`，Colab 控制器虛擬環境位於 `~/.local/share/web-comfyui/colab-controller`；路徑不同時請編輯單元。狀態目錄採用 Web 的預設值，可用 `CASTLE_COLAB_ROOT` 覆寫。

```sh
cp scripts/systemd/web-comfyui-colab-lease-sweeper.* ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now web-comfyui-colab-lease-sweeper.timer
```

## 同一平台選算力

本機預設保留目前配方。選「Google Colab」會用 PRISM／P-H3 配方；選「AutoIP」使用服務提供的配方。選「自動安排」則先檢查功能、輸入、帳號、上限與佇列，再於送出時固定執行端。不同任務可分別送往不同平台；單一任務不會拆到多台 GPU。手動指定不會偷偷改用另一個平台，提交結果不明時只查詢原任務，避免重複生成與扣點。

一般表單已轉接的 Colab 功能是文字生圖、Qwen 文字生圖、圖片編輯、Qwen 指令改圖、角色寫真、H3 文字影片、H3 圖片影片與 H3 參考影片。尺寸、片長、素材數量與進階參數仍須符合 PRISM 的契約；保留自訂參數比強行執行優先。介面會列出不相容原因。批次語音、貼文與串接 TTS 後對嘴等複合流程仍走原有執行路徑。

目前共用入口的支援範圍如下；「可選」仍需符合介面顯示的帳號、模型、輸入及規格條件。

| 生產用途 | 本機 | Colab | AutoIP 共用轉接 |
| --- | --- | --- | --- |
| 文字生圖 | 原有 Z-Image／Qwen | P-H3 | 可選；只轉換完全相同的尺寸 |
| 一般指令改圖 | 原有 Flux／Qwen | P-H3 | Flux 表單可選；須明確選動漫或寫實 |
| 角色搭配寫真 | Qwen 與原有角色綁定 | P-H3 與相同角色來源 | 仍須既有角色能力轉接，本入口尚未接通 |
| H3 文字／首尾格影片 | 原有 H3 | PRISM | 可選；明列 AutoIP 的秒數、解析度及比例 |
| H3 多參考影片 | 原有 H3 | PRISM，依素材契約 | 尚未提供這個表單的轉接 |
| Wan、跳舞、人物替換、訓練 | 原有流程 | 不會冒充成等效 PRISM 功能 | 原有專用流程保留；尚未全部移入這個共用轉接 |

AutoIP 的一般圖片轉接先將本次使用者上傳或已驗證擁有權的素材保存成不可變版本，再交給既有派工與下載驗證程序。圖片不會為了預覽可用條件而上傳。不同服務的點數不能直接比較；自動安排優先比較相容性與排隊壓力。AutoIP 任務仍由原有 submission／reconciliation worker 執行，控制端需保持它們運作。

Colab 上游也提供本機執行方式，但同一張 RTX GPU 不代表兩份配方結果相同：現有本機 H3 使用官方分開的 FL2VA／Ref2VA 模型，Colab 使用 PRISM 合併模型、不同 VAE、加速與步數。尚未完成兩者的實際畫質、身份穩定度與耗時比較，因此本機原配方保留，不自動替換，也不把遠端結果標成原本的 Z-Image 或 Qwen 模型輸出。

## 安裝與連線

本機控制端使用 Linux／WSL2、Python 3.12 以上；影音成果驗證另需 `ffmpeg`／`ffprobe`。保持這個環境與本機 ComfyUI 的 GPU 環境分開。

```bash
uv venv --python 3.12 ~/.local/share/web-comfyui/colab-controller
uv pip install --python ~/.local/share/web-comfyui/colab-controller/bin/python -r requirements-colab.txt
```

在本機 `.env` 設定 Python 的**絕對路徑**，然後重新啟動 Web ComfyUI：

```dotenv
WEB_COMFYUI_COLAB_PYTHON=/absolute/path/to/colab-controller/bin/python
```

1. 在 Colab 面板新增帳號名稱，例如「我的 Ultra」或「我的 Pro」。名稱只是辨識用，不會假設你的訂閱資格。
2. 點開 Google 授權頁，選擇該訂閱所屬的帳號。把 Google 顯示的授權碼貼回面板完成連線，不要貼到聊天或終端命令列。
3. 更新餘額，選擇帳號、內容、GPU、時間與點數停止門檻，再按「在 Colab 生成」。第一次建立環境和下載模型也會消耗點數。
4. 成果驗證完成後可以開啟或下載。只有 Google 確認執行階段已消失，任務才顯示「GPU 已釋放」。

多個帳號各自保存授權與點數，不會自動切換、混用餘額或替未確認的任務再申請另一個 GPU。每個帳號同時只接受一個執行中或待回收的任務。執行中不能更換該帳號的登入身分。

連線會綁定 Google 驗證的帳號身分。授權失效時，即使仍有待回收任務，也能重新登入**同一個 Google 帳號**以恢復回收；誤選其他帳號不會覆蓋原授權。同一 Google 帳號建立不同名稱的連線，也不能繞過單一執行中任務限制。舊版尚未綁定身分且授權已失效的連線，須先在 Google 確認執行階段已結束，再新增連線。

## 訂閱權益

Google 在 2026-09-22 宣布付費 Google AI 方案包含 Colab 權益。研究當日的詳細方案表列出 Pro 每月 200 運算單元、Ultra 5x 每月 1,000、Ultra 20x 每月 2,000；適用條件、既有 Colab 方案疊加與 GPU 供應依 Google 為準。上游 README 的 Pro 約 400 點已不符合目前官方表格。本程式只使用帳號查回的實際餘額，不把訂閱名稱當成可用額度。

來源：[Google 公告](https://developers.googleblog.com/colab-is-now-part-of-your-google-ai-plan/)、[Google AI 方案表](https://one.google.com/about/google-ai-plans/)、[Colab FAQ](https://research.google.com/colaboratory/faq.html)。

## 支援內容與邊界

| 內容 | 表單與實際行為 |
| --- | --- |
| 生圖／圖片編輯 | P-H3；1K–2.7K，最多 8 張圖片；有圖片時以第一張作為編輯來源 |
| 文字生影片 | 2–15 秒，產生影片與聲音 |
| 參考素材生影片 | 圖片、影片、聲音；描述中須以 `@Image1`、`@Video1`、`@Audio1` 明確指定每個參考 |
| 首尾幀 | 首幀或首尾兩張圖片，依上傳順序使用 |
| 延長影片 | 一段來源影片；所填秒數是生成請求，新片段會因銜接內容裁切而較短，再與原片接合 |
| 語音 | 2–15 秒，最多 3 段聲音參考 |

Web 表單每次提交一個任務；遠端執行器另外支援有順序、可引用先前成果的批次 manifest，並不代表 Web 已提供批次編輯介面。GPU 選項為 L4、G4、A100、H100，是否能取得由 Google 決定；不會默默換成另一款 GPU。L4 建議先從 480P 小型任務驗證。

上傳合計上限 32 MiB；本版下載傳輸每個成果上限 64 MiB。圖像以解碼驗證，影音以 ffprobe 檢查串流與時長，並核對全部檔案大小及 SHA256；這不等於品質、人臉或動作正確性的驗證。影片長寬會對齊模型的 32 倍數，例如 720P 16:9 是 1280×704；實際時長也受影格數對齊影響。

選取的參考檔案與本機 `ffprobe` 會在申請 GPU 前先檢查。損壞、超過傳輸上限或種類不符的成果屬於永久失敗，會停止重試並回收 GPU；暫時性的傳輸錯誤才會在期限內重試。執行器缺檔或設定損壞也會直接回報失敗。

## 任務恢復與費用

任務和申請識別碼會先寫入私有資料庫，才開始申請 GPU。若回應不明，系統只查詢原識別碼，不重複申請。遠端送出 ComfyUI 工作前先記錄提交意圖，收到 `prompt_id` 後立即保存；不明提交先對照佇列及歷史，找不到時停止，不盲目重送。

點數停止門檻以每次觀察到的帳號餘額下降累加，補點不會清掉已觀察用量。這可能包含同帳號其他 Colab 使用量，也會受到查詢間隔影響，**不是 Google 提供的硬性扣款上限**。餘額無法確認時會要求停止。

本機控制器會在重啟後繼續確認未完成任務；雲端在上傳前及執行器內也設有絕對截止時間的停止監測。停止要求失敗會保留「等待確認 GPU 已釋放」。網路或 Google 服務故障下，無法保證即時釋放；可至 Google Colab 的執行階段管理頁確認。程式不會以背景保活延長租用期限。

授權、OAuth 暫存、執行階段憑證、任務資料和成果放在 `WEB_COMFYUI_DATA_DIR/colab`，不是 Git 內容。帳號資料夾權限 0700、憑證 0600；授權碼走私有 POST，沒有存進瀏覽器儲存空間。只會傳送使用者在這次任務選取的檔案，不掃描既有媒體庫或其他專案的憑證。

## 上游研究與相容性

來源：[dseditor/h3-colab-skill](https://github.com/dseditor/h3-colab-skill/tree/34ba92508ace42bc29548af7a9f07c27dcae5230)，固定版本 `34ba92508ace42bc29548af7a9f07c27dcae5230`。已研究全部 skill、安裝器、控制與遠端腳本、3 份 API 圖及文件，並另讀其筆記本專案、Google CLI 與必要節點的來源。

整合沿用已檢查的圖建構與媒體處理，重做多帳號、提交、恢復、下載與回收控制；沒有執行上游會覆寫全域工具和 skill 的安裝器。詳見 [遠端執行器契約](../scripts/colab_remote/README.md)、[版本與模型雜湊](../scripts/colab_remote/runtime.lock.json)、[來源與授權說明](../scripts/colab_remote/NOTICE.md)。

目前是社群 PRISM／P-H3 配方，含上游預設啟用的社群 LoRA，並非官方基礎 H3 的純預設組合。模型與節點 Git／HF 版本已固定，15 個模型檔案使用 SHA256 驗證；Python 間接依賴尚未全部建立雜湊鎖定，仍需要實機驗證。

Skill 是 MIT、Google CLI 是 Apache-2.0；T8 與 MotionContext 使用 GPL，SelfLift 在研究版本沒有明示再散布授權，因此只由執行環境取回固定上游版本，不把它的程式碼包進專案。模型有獨立授權；MiniMax H3 的一般授權地域及商業條件見[固定版本授權](https://huggingface.co/MiniMaxAI/MiniMax-H3/blob/0919fb684102ef115126612f3fbb84d1027e7317/LICENSE)。這些資訊留在維護文件，不加入生成表單的來源條款區塊。

## Colab runner approval

若顯示「Colab 執行器尚未經管理員核准」，表示本機執行器與校準套件記錄的版本不符。系統已在本機拒絕這次請求，未配置 GPU，也不會扣 CU。

1. 在專案根目錄執行 `python3 scripts/colab_runner_repin.py --check`，查看有差異的檔案。
2. 管理員審核變更後，確認所有 Colab 工作階段都已關閉、所有任務都已結束，再執行 `python3 scripts/colab_runner_repin.py --apply`。工具會保留備份並印出完整的還原指令，不必重新啟動服務。
3. 如需還原，請在沒有執行中任務或工作階段時，使用工具印出的 `python3 scripts/colab_runner_repin.py --restore BACKUP_DIR` 指令。

若出現缺少測量對應的警告，核准後須重新測量。v1.0.0 執行器尚未在真實 Colab 上執行。核准後的第一筆實際 Colab 任務才會驗證新版執行器，屆時可能產生費用。

核准前請先知道：

- 檢查只涵蓋校準套件釘選的執行器檔案（原生模組與共用的工作進入點）。其他隨工作上傳的檔案（例如一般工作的圖譜產生器、執行環境鎖定檔與工作階段腳本）不在釘選範圍內。沒有釘選紀錄的套件不會被檢查，`--check` 會列出這些套件。
- 核准會改變每個套件的識別碼。本機的測量紀錄會沿用；RunningHub、Comfy Cloud 與 AutoIP 的就緒與報價紀錄則需要重新確認。
- 升級程式前請先關閉所有 Colab 工作階段。舊版本開啟的工作階段不會重新檢查。
- 若核准過程被中斷，模型目錄可能暫時不存在。此時所有 Colab 工作都會被拒絕，請用 `--restore BACKUP_DIR` 還原備份。
- 若工具回報找不到 Colab 狀態，請用 `--colab-root` 指定 Web 實際使用的 Colab 資料目錄。
