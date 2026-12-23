# 維護 GitHub Pages 互動說明

v1.0.0：已驗證：原生 Linux 上的自動化 CPU 測試與瀏覽器測試。尚未驗證：WSL2，以及本版本在真實 GPU 上的完整執行。在後續版本說明更新之前，請將這兩項視為未驗證。

Colab 託管 VOICE 為 Preview / 試演模式，尚未通過資格驗證；控制台已標示，僅管理員可使用，不會自行啟動。本機語音生成是一般功能，仍需安裝對應依賴。

首頁、工具說明索引（`demo/#/about`）與互動示範（`demo/`）提供互連入口。歷史示範紀錄不等於本版本的完整 GPU 驗證。

公開首頁：[專案介紹與安裝入口](https://ted-h-com.github.io/Web_Comfyui/)。互動示範：[https://ted-h-com.github.io/Web_Comfyui/demo/](https://ted-h-com.github.io/Web_Comfyui/demo/)。首頁與示範分開；`./demo/` 不是實際生成服務，真正使用請依 [安裝指南](installation.md) 設定自己的環境。

示範頁使用真正的 `webui/static/index.html`、`app.js`、樣式與工作庫元件，保留本機 WebUI 的導覽、工具按鈕與表單。公開文件站與安裝後的 WebUI 都可用右上角 **繁中 / English** 切換介面語言。`webui/docs/docs.js` 提供靜態資料、封鎖 API 寫入；網站不連接本機 ComfyUI 或供應商。角色、素材與任務清單從空白開始，文件模式的合成登入狀態不建立真實帳戶。

每個工具有兩個說明按鈕：**查看流程與模型** 顯示真正使用的組圖程式、checkpoint／編碼器／VAE／LoRA、預設參數、操作步驟與前置需求；**查看 ComfyUI 範本與節點** 開啟可互動的節點檢視。可抽取的 ComfyUI 節點與連線會依來源呈現；語音、API 或其他服務流程使用明確標示的處理流程示意，不宣稱它們是可執行的 ComfyUI 圖。23 項功能說明對應實際 registry；隱藏、停用或角色限定的旗標仍保留。

## 在原有表單體驗範例

示範是封閉的閉環：不讀取訪客的檔案，也不即時生成。每個生成工具的表單上方有一排預跑案例，主角是四位虛構成年示範角色（晴晴、志遠、星羽、辰翼；兩女兩男，兩位寫實、兩位動漫風格）；動作影片的兩位表演者與換臉用的臉部參考是另外三位虛構配角。選擇案例會填好表單與上傳區，按下生成後顯示該案例的成果。實跑案例顯示真正的工作流紀錄；預製案例另外標示並註明素材真正的來源，不證明所選工作流已執行，也不代表其品質。聲音庫是同一批示範聲音的互動模擬。

點上傳區會開啟模擬的示範硬碟，裡面已有照片、場景、影片與聲音；「從素材庫選擇」與網址欄也只提供同一批示範素材，拖放的檔案一律不接受。改選其他素材時，表單會切換到使用該素材的案例並顯示提示；沒有預跑過的組合會停用生成按鈕並說明原因，不假裝生成。修改提示詞或選項只用來熟悉介面，不會重新生成。工具選單的「AI 指令改圖」開啟 Qwen 2.1 表單；Flux Kontext 表單不在選單中，可從直接路徑 `#/studio/img2img` 開啟。安裝後的 WebUI 在「AI 跳舞影片」的同一位置改用舞蹈模板選擇器，其中「使用自己的影片」可上傳檔案。

按下生成後會先顯示標明為模擬的百分比進度，再開啟成果；實跑案例的進度長度依實際 GPU 執行時間縮短換算（約 1.5–4 秒），系統設定減少動態效果時會立即完成。換背景的案例是整個場景的大幅改變：四位示範角色各換三個場景，寫實角色配真實場景、動漫角色配動漫場景。參考圖融合以 SAM3 分割原人物再合成到新場景，保留人物原貌，不會自動補光或新增陰影；[實際模型、節點與像素比對](subject-blend.md) 有獨立 GPU 紀錄。

**建立角色** 是不需要 GPU 的流程模擬。照片只能從示範硬碟選示範角色的照片，其他素材會標明不可用。模擬進度完成後進入暫存工作室，列出與所選照片同一位示範角色的預跑案例與聲音；沒有選照片時會提示先挑一張示範人物照片。返回列表可重新開啟角色或建立另一個。角色只保留在頁面記憶體；刪除、清除全部或重新整理後移除。不寫入帳戶或資料庫，不宣稱訓練過模型。

網站不讀取訪客的檔案：點上傳區開啟示範硬碟而不是系統檔案選擇器，拖放只顯示不接受的提示，也不建立 blob URL 或使用 FileReader。本次選過的示範素材與示範成果會列在本分頁的素材庫（`#/manage`），重新整理後清除。密碼欄位停用；文件模式的草稿與偏好只放在頁面記憶體。可操作的表單與模擬進度不表示依賴已安裝或 GPU 已完成生成。

參考素材與實跑成果分開呈現。實跑紀錄包含真正的工作流、輸入／輸出雜湊、時間與硬體；預製介面範例則另外標明，不能當作所選模型的實測證據。單次實跑只證明記錄中的設定成功，不是所有選項或硬體的效能保證。

示範聲音共 25 段，全部以本機 VoxCPM2 在 CPU 合成，未讀取私人錄音：四位示範角色的中文問候與聲音延續、兩段英文問候與其延續、男聲車站廣播、三頁山景簡報旁白，以及先前的九段女聲（迎賓、元氣主持、溫柔故事、成熟播報、英文迎賓、三段簡報與合成參考聲音延續）。訊號與自動逐字稿檢查有獨立紀錄，沒有宣稱代理已人工試聽。聲音庫列出示範角色的聲音，可試聽並帶到語音或聲音參考表單；此頁只保留記憶體選擇，不會實際複製使用者音色。逐字稿是實際說出的內容，不因介面切換英文而更換音訊。

對嘴、虛構角色換臉、首尾幀與循環影片都有實跑案例。首尾幀採 Wan2.1 I2V 480p 變體，紀錄明示它與表單原 SCAIL 預設的差異，並在工作流內只保留 81 格中的前 77 格，避開最後一段潛空間解出的發白跳格。循環影片由 VHS 處理，沒有擴散模型。Qwen 2.1 文生圖與指令改圖是實跑案例；H3 與部分企劃入口展示具名替代引擎的預製案例，不冒稱 H3 產出。

**工作庫** 則提供獨立的社群流程、參考來源與方法配方。目前公開目錄共 248 項，包含 46 份可下載 JSON（24 份精選社群流程、22 份基礎範例）。大部分創作表單使用 Python 直接組圖；不把名稱相近的社群 JSON 當作該表單的實際模板。

## 硬體選單與雲端示範

硬體選單提供無 NVIDIA GPU、8／12／16／24／32 GB，以及雙 24 GB 等規劃級距。顯存需求是依預設 builder 整理的估計，不是偵測結果、最低需求實測或效能基準；解析度、精度、影格數、參考素材、卸載方式及系統記憶體都會影響實際需求。這些 builder 沒有自動跨卡切分模型，雙 24 GB 以單卡 24 GB 計，不加總成 48 GB。

選擇只影響靜態示範中的操作提示與範例可用性，不修改安裝後 WebUI 的設定、不啟用原本停用的 API，也不因選擇無 GPU 而停用使用者的本機服務。**AutoIP** 選項開放全部 23 項示範表單供探索；不代表供應商已支援每個本機工作流、節點或訓練器。實際雲端能力與目前七項已實作 API 整合分開核對。首頁的選用註冊連結與 QR code 使用聯盟推薦碼 `TEDH2FND`，詳見 [服務界線與推薦揭露](autoip-cloud-demo.md)。RunningHub 卡片使用推薦碼 `qqgzxufp` 與連結 `https://www.runninghub.ai?inviteCode=qqgzxufp`，見 [RunningHub 推薦連結](runninghub-referral.md)。

## 本機預覽

```bash
python3 scripts/build_docs.py
python3 scripts/check_public_release.py --root .site
python3 -m http.server 8000 --bind 127.0.0.1 --directory .site
```

開啟 `http://127.0.0.1:8000/` 查看專案首頁；互動示範位於 **`http://127.0.0.1:8000/demo/`**。`.site` 是可重新產生的忽略目錄；建置器只會替換帶有自己建置標記的目錄，避免誤刪其他資料。

功能說明可用 `demo/#/studio/text2img?guide=1` 這類連結分享；工作流使用 `demo/#/workflow/<catalog-id>`。舊的 `#/start` 與 `#/about` 會開啟安裝／文件說明。所有網站資源使用相對路徑，可部署在 GitHub Pages 的 repo 子路徑下。

## 資料如何產生

- `webui/docs/favicon.svg` 是首頁與互動示範共用的網站圖示，建置時複製到 `assets/favicon.svg`。
- `scripts/app_guide_catalog.py` 靜態解析 `webui/server.py`、H3 product/native 與 Qwen 模組的 AST，取得工作室、23 項 feature、完整欄位、選項、圖示、模型載入器與預設值。它不匯入或執行伺服器，不讀環境變數、憑證、模型或使用者資料。語音欄位的環境設定只使用程式中的文字預設值。
- `manifests/app_guides/catalog.json` 維護每個實際 feature 的用途、流程、技巧與來源對應；產物為 `app-guide.json`。程式 builder 與官方參考 JSON 分別標示，無固定 checkpoint 的語音／API 工具不虛構模型路徑。
- `scripts/app_graph_catalog.py` 從核准來源建立節點／流程檢視資料；`scripts/demo_catalog.py` 為 23 項 feature 與建立角色提供繁中／英文提示詞、來源步驟、實跑成果或未驗證狀態與揭露文字。`webui/docs/tour.js` 將範例接到原有表單，`webui/docs/explorers.js` 顯示節點與實跑紀錄；它們不執行生成。
- 建置器先檢查抽取器明列的 `SOURCE_FILES`；抽取器拒絕未列出的路徑與 symlink。只允許特定 AST 常數與純資料操作，未知語法會失敗，不使用 `eval`／`exec`。
- `webui/workflow_guides.py` 產生工作庫的用途、素材、方法與技巧。只從可確認欄位抽取參數，不把提示詞、媒體路徑或憑證轉成教學資料。工作庫資料輸出為 `catalog.json`。
- `manifests/community_workflows/catalog.json` 管理社群來源、授權與固定版本；`manifests/workflow_coverage/imported_sources.json` 記錄其他已授權收錄檔案與修改。文章配方放在 `manifests/community_recipes/recipes.json`，不複製文章全文或圖片。

新增下載 JSON 時，同時提供授權檔、來源版本與檔案雜湊。工作流變更後先核對拓樸與內容，再更新雜湊。未取得再散布授權的流程只保留來源參考。建置器不掃描個人的新工作流，只匯出來源清單核准的檔案；產物不包含伺服器原始碼、整份 repo 或使用者資料。

## 示範媒體的發布邊界

公開範例是使用者明確要求的文件示範例外，存放在 `webui/docs/examples/`，建置時只複製指定檔案到 `assets/examples/`。[provenance.json](../webui/docs/examples/provenance.json) 記錄素材來源、轉換與最終 SHA-256；實跑成果另有工作流及輸入／輸出的執行證據。參考圖來源與 GPU 生成來源分別記錄。發布的 WebP 圖片不含 EXIF 或文字中繼資料；不公開私有路徑、帳戶、模型權重或憑證。

`scripts/public_demo_assets.py` 固定經審核的檔名與雜湊。發布檢查只允許完全符合雜湊的檔案出現在 `webui/docs/examples/` 或產物的 `assets/examples/`；改名、改內容、未列出的媒體、symlink 與個人／執行期路徑仍會被拒絕。這不是對圖片或影片副檔名的全面開放。`provenance.json` 與發布允許清單需一併審核，不能只更新來源紀錄就讓其他媒體通過。

## 驗證與發布

```bash
pytest-disktmp uv run --python 3.12 --with pytest --with Pillow --with playwright pytest -q scripts/test_app_guide_catalog.py scripts/test_app_graph_catalog.py scripts/test_demo_catalog.py tests/test_demo_publication.py tests/test_docs_site.py scripts/test_docs_browser.py scripts/test_workflow_library_browser.py
```

瀏覽器測試需要 `chromium`；整站測試另用 Playwright 設定真實的 390、768、1440px viewport，驗證 `/Web_Comfyui/` 專案首頁與 `/Web_Comfyui/demo/` 示範子路徑。整站測試也支援 `uv run --with playwright playwright install chromium` 安裝的瀏覽器。缺少瀏覽器或 Playwright 時會標示略過；不能把略過視為已完成視覺驗證。檢查兩個說明按鈕、節點檢視、原有生成按鈕的行內結果、角色建立、語言切換、預覽檔案不外送、重設／離頁取消，以及工作庫導覽。媒體測試另外核對固定雜湊、路徑、EXIF／文字中繼資料與 symlink 拒絕行為。

`.github/workflows/pages.yml` 在 `main` 更新時先檢查來源、執行發布邊界測試、建立 `.site` 並檢查產物，再上傳至 GitHub Pages。首次設定需在 repo 的 Pages 設定選擇 **GitHub Actions**；後續由 workflow 自動部署。

文件網站不做即時依賴檢查。本機 **檢查 ComfyUI 節點與模型** 才會讀取使用者 ComfyUI 回報的節點與模型選項；缺少與未知狀態分別顯示。靜態檢查、選項匹配與瀏覽器測試都不代表 GPU 生成成功。

## 已記錄的 GPU 範例

[來源紀錄](../webui/docs/examples/provenance.json) 包含工作流的 `runs` 與獨立語音引擎的 `audio_runs`。建置會從這兩個陣列產生 `execution-summary.json`，並放入 `app-guide.json` 的 `execution_summary`：分別列出紀錄數、成功執行數與實際裝置分類，避免把 CPU 語音算成 GPU 工作流，或把預製介面範例算成已驗證功能。可在建置目錄開啟該 JSON 查看本次發布的數字；本文件不再手動維護次數。實際模型與設定以各筆紀錄中的工作流為準；單次範例不代表全部功能已完成驗證。

人物參考為原創生成的七位虛構成年角色（四女三男；五位寫實、兩位動漫風格）。動作轉移使用的 `motion-energetic.mp4` 與 `motion-taichi.mp4` 也是由 Wan 實際生成的表演者動作影片（先以文生圖產生表演者，再以圖生影片產生動作），再輸入 SCAIL 工作流；它們不是下載的真人表演素材。影片海報由對應輸出影片擷取。素材的來源雜湊、發布版本雜湊與執行關聯都保留在來源紀錄中。

## 在自己的 GPU 重跑公開紀錄

先依安裝指南準備 ComfyUI，以及紀錄所用的模型與 custom nodes。`scripts/replay_recorded_demo.py` 只讀取公開來源紀錄與固定雜湊素材，不搜尋帳號、憑證或個人檔案。從 `provenance.json` 的 `runs` 選取一個 `id`，先驗證：

```bash
python3 scripts/replay_recorded_demo.py <run-id>
```

預設只檢查與列出紀錄，不連線、不複製檔案、不執行 GPU。要實際提交給自己的本機 ComfyUI，明確加入 `--run`；有參考輸入的紀錄還須指定自己的 ComfyUI `input` 目錄：

```bash
python3 scripts/replay_recorded_demo.py <run-id> --run --input-dir ~/comfyui/input
```

預設連線為 `http://127.0.0.1:8188`；`--comfy-url` 只接受數字形式的 HTTP loopback 位址，不接受帳密、外部位址或重新導向。核准素材會複製至指定目錄中的 `web-demo-replay/`，遇到同名但不同內容的檔案會停止。腳本只回報提交取得的 `prompt_id`，完成與否請在 ComfyUI 查看；它不宣稱佇列提交就是生成成功。重跑前會確認輸入雜湊與原始執行一致；成果可能轉成公開用格式，與 ComfyUI 原始輸出分別記錄雜湊。即使使用同一份輸入，重跑結果也不保證逐像素相同。模型與節點版本、執行硬體也可能影響結果。

## Demo compute screens / 示範運算畫面

`/demo/` also displays the per-form execution chooser, all five compute lanes and their available-feature conditions, multi-step production, Google Colab accounts, and the resource provider console. These are read-only screens with canned empty-state responses: nothing connects, credential inputs are disabled, and settings are never saved. Action buttons explain that the operation requires your own installed WebUI. This is interface coverage, not a verified compute or GPU run.

`/demo/` 也展示表單的執行位置、五個運算平台與可用條件、多步製作、Google Colab 帳號及資源平台管理畫面。畫面使用固定的空白狀態資料，不連線、不接受金鑰，也不保存設定；操作按鈕會提示改用自行安裝的 WebUI。這是介面展示，不代表已驗證運算或 GPU 生成。

Regenerate with the WebUI Python dependencies installed / 安裝 WebUI Python 相依套件後重新產生：

```bash
python3 scripts/record_demo_compute.py
python3 scripts/build_docs.py
```

The recorder starts the public server on `127.0.0.1` in a fresh temporary state under a temporary home directory, ignores `.env` and inherited provider configuration, completes local password setup and login, and blocks outgoing server connections. It replaces only the server's built-in local identity with `demo@example.invalid` (display name `Demo`), normalizes volatile timestamps/IDs, and rejects other e-mails, filesystem paths and credential-shaped values before writing `webui/docs/demo-compute.json`. Review that file before committing it. The build embeds it in `app-guide.json`; opening compute screens adds no native API requests.

錄製器只啟動全新暫存狀態與暫存家目錄的本機服務，不讀取 `.env` 或繼承平台設定，完成本機密碼設定與登入後擷取回應，並阻止服務對外連線。僅將內建本機身份替換為 `demo@example.invalid`（名稱 `Demo`），固定時間與產生的識別碼；其他信箱、檔案絕對路徑或憑證樣式內容都會使錄製失敗。提交前請審查 `webui/docs/demo-compute.json`。建置時資料嵌入 `app-guide.json`，開啟運算畫面不會增加原生 API 請求。
