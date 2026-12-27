/* Reviewed UI phrases only. Unknown text is left unchanged; no network translation. */
(() => {
  'use strict';
  const pairs = `
華服禮裝|Formal attire
正式穿著|Business wear
日常包覆|Everyday wear
清涼穿著|Light clothing
露肩造型|Off the shoulder
泳裝造型|Swimwear
素色上衣＋牛仔褲|Solid tee and jeans
襯衫＋長褲|Shirt and trousers
針織衫＋長褲|Sweater and trousers
連帽上衣|Hoodie
風衣造型|Trench coat
皮衣造型|Leather jacket
西裝套裝|Business suit
正式洋裝|Business dress
晚禮服|Evening gown
旗袍|Qipao
漢服|Hanfu
和服|Kimono
亞麻襯衫＋短褲|Linen shirt and shorts
夏日洋裝|Summer dress
運動上衣＋運動褲|Tracksuit
露肩長洋裝|Off-the-shoulder gown
露肩上衣＋長褲|Off-the-shoulder top and trousers
連身泳裝|One-piece swimsuit
泳褲＋泳衣上衣|Swim trunks and rash guard
咖啡廳窗邊|Café window
明亮辦公室|Bright office
簡潔攝影棚|Minimal studio
城市街道|City street
城市夜景|City at night
書店|Bookshop
美術館|Art gallery
居家客廳|Living room
陽台|Balcony
花園|Garden
公園|Park
森林|Forest
海灘|Beach
山景|Mountains
湖畔|Lakeside
雪景|Snow
秋日步道|Autumn trail
櫻花樹下|Cherry blossoms
宮廷|Palace
古風庭院|Traditional courtyard
未來城市|Future city
太空站|Space station
人物與場景|Environmental portrait
正面半身肖像|Front portrait
自然站姿|Relaxed stance
慢步行走|Walking slowly
椅上端坐|Sitting upright
長椅坐姿|Seated on a bench
倚牆站姿|Leaning on a wall
側身回眸|Looking back
側面肖像|Profile
雙手交叉|Arms crossed
雙手插口袋|Hands in pockets
抬手揮手|Waving
手持書本|Holding a book
手持咖啡|Holding coffee
手捧花束|Holding flowers
望向遠方|Looking into the distance
服裝分級|Clothing style
穿著|Outfit
場景|Scene
姿勢|Pose
咖啡廳日常|Café break
職場形象|Office portrait
城市街拍|Street style
夏日海邊|Summer beach
花園洋裝|Garden dress
櫻花和服|Kimono and blossoms
日常穿搭|Everyday
秋日穿搭|Autumn
西裝穿搭|Suits
春日穿搭|Spring
夏日穿搭|Summer
派對禮服|Party dresses
冬日穿搭|Winter
內衣|Lingerie
幻想服飾|Fantasy
泳裝|Swimwear
魅力穿搭|Glamour
坐姿|Seated
站姿|Standing
行走與跑步|Walking and running
蹲姿|Crouching
跪立|Kneeling
手勢與表情動作|Gestures and expressions
扭身|Twisting
後仰|Leaning back
側坐與 W 坐姿|Side and W sitting
臥姿|Lying down
前傾|Leaning forward
跪姿與四肢支撐|Kneeling and all fours
特殊姿勢|Other poses
胸廓與手臂動作|Torso and arms
上半身曲線|Upper body
雙人站姿|Standing together
靠近與互動|Close interaction
雙人仰臥構圖|Lying face up together
背向互動|Facing away
雙人坐姿|Sitting together
背向坐姿|Seated facing away
雙人重疊構圖|Overlapping figures
雙人側臥|Side by side lying down
面對面坐姿|Sitting face to face
站姿相擁|Standing embrace
坐姿相擁|Seated embrace
相擁|Embrace
日常與季節|Everyday and seasonal
正式與禮服|Business and formal
傳統與幻想|Traditional and fantasy
貼身與魅力|Intimate and glamour
站立與行走|Standing and walking
坐姿與蹲跪|Seated, crouching and kneeling
臥姿與伸展|Lying down and stretching
手勢與上半身|Gestures and upper body
雙人互動|Pair poses
快速拍攝搭配|Quick combinations
不指定|No preference
穿著大分類|Outfit category
姿勢大分類|Pose category
姿勢細分類|Pose subcategory
穿著細分類|Outfit subcategory
重新隨機挑選姿勢|Pick another pose
重新隨機挑選穿著|Pick another outfit
細分類|Subcategory
全部細項|All options
換一個|Shuffle
清除拍攝選項|Clear presets
用選項重建提示詞|Rebuild prompt
還原上次提示詞|Restore previous prompt
隨機選用|Random
已固定|Pinned
拍攝預設|Photo presets
畫面搭配|Photo composition
先選大分類，再挑細項；點小圖預覽後套用。|Choose a category and subcategory, then preview a thumbnail to apply it.
正在從所選分類隨機挑選細項…|Choosing from this category…
正在從所選細分類隨機挑選…|Choosing from this subcategory…
已取消此分類。|Category cleared.
剪輯與成片|Edit & export
修改分鏡|Edit storyboard
插入下一鏡|Insert shot after
開啟空白分鏡|New storyboard
修改後重新準備試做，不會自動送出。已建立的專案保留原有選片。|Prepare a new plan after editing. Nothing is submitted automatically. Existing projects retain their selected shots.
依影片動作生成|Generate with reference motion
這個工作流尚未完成可公開的實測，暫不展示成品。流程與模型說明仍可查看。|This workflow has no publishable recorded run yet. No result is shown; its workflow and model guide remain available.
本機文字服務尚未完成執行驗證|Local text runtime verification is incomplete
IndexTTS 2.5 語音|IndexTTS 2.5 speech
參考聲音|Reference audio
參考聲音與多語文字|Reference audio and multilingual text
IndexTTS 獨立執行環境尚未就緒|The isolated IndexTTS runtime is not ready
使用你有權使用的參考聲音，建議 3–20 秒清楚的人聲。每次獨立載入模型，完成後釋放 GPU。|Use reference audio you are authorized to use, preferably 3–20 seconds of clear speech. The model loads for each request and releases the GPU when finished.
MiniMax-Music3 音樂|MiniMax-Music3 music
YuE2 音樂|YuE2 music
文字描述與歌詞 → 本機音訊|Description and lyrics → local audio
MiniMax-Music3 · YuE2 · 音訊成果|MiniMax-Music3 · YuE2 · Audio results
留空歌詞可製作純音樂。秒數是上限，模型可能提前結束；完成後可在工作紀錄查看與下載音訊。|Leave lyrics empty for instrumental music. Duration is an upper limit; the model may end earlier. View and download completed audio from job history.
音樂描述|Music description
描述曲風、樂器、情緒與演唱方式|Describe the genre, instruments, mood and vocal style
歌詞（可留空）|Lyrics (optional)
最長秒數|Maximum seconds
本機文字服務不接受重新導向|The local text service does not accept redirects
文字服務必須使用 loopback HTTP 位址|The text service requires a loopback HTTP address
文字服務位址無效|Invalid text-service address
本機文字服務回應超過上限|The local text-service response exceeds the limit
本機文字服務尚未就緒|The local text service is not ready
本機文字服務暫時無法連線|The local text service cannot be reached temporarily
本機文字服務回應格式無效|Invalid local text-service response format
本機文字服務回應失敗|The local text service returned a failure
本機文字服務模型清單無效|Invalid local text-service model list
Qwen3.8 27B 尚未安裝|Qwen3.8 27B is not installed
Qwen3.8 27B 版本與核准記錄不符|Qwen3.8 27B does not match the approved revision
無法確認 GPU 佇列狀態|The GPU queue state cannot be verified
GPU 正在處理其他工作，請稍後再試|The GPU is processing another job. Try again later
無法確認 GPU 可用容量|Available GPU capacity cannot be verified
GPU 可用容量不足，請稍後再試|Insufficient available GPU capacity. Try again later
文字內容格式無效|Invalid text input format
文字內容超過本機模型上限|Text input exceeds the local model limit
GPU 佇列鎖定尚未就緒或有工作執行中|The GPU queue lock is unavailable or another job is running
本機文字生成未完整完成，未改用其他模型|Local text generation did not finish; no other model was used
本機文字生成結果無效或超過上限|Local text output is invalid or exceeds the limit
音樂生成服務暫時無法連線|The music generation service cannot be reached temporarily
不支援的辨識引擎|Unsupported transcription engine
此引擎只提供轉錄文字，沒有逐字時間；無法自動建立字幕或裁切。|This engine provides transcript text without word timestamps. It cannot create timed captions or trim media automatically.
音訊已加入剪輯素材庫；開啟作品後可設為配樂或加入音效。|The audio is now in the editing library. Open a project to use it as a soundtrack or sound effect.
接續剪輯|Continue editing
生成音樂|Generate music
音樂工作室|Music studio
文字執行方式|Text execution method
沿用既有文字服務|Use the existing text service
Qwen3.8 27B（本機）|Qwen3.8 27B (local)
轉錄引擎|Transcription engine
轉錄音訊|Transcribe audio
此引擎提供文字，未提供逐字時間；不會自動產生字幕或裁切|This engine provides text without word timestamps. It will not create captions or trim media automatically.
此引擎未提供逐字時間，無法依台詞自動安排畫面。|This engine provides no word timestamps, so it cannot arrange shots from narration.
Colab 執行器與已核准的校準套件版本不符，尚未配置 GPU，也不會扣 CU。請通知管理員核准新版執行器。|The Colab runner does not match the approved calibration bundle. No GPU was allocated and no compute units were charged. Ask the administrator to approve the new runner.
Colab 執行器尚未經管理員核准，暫不可用（不會配置 GPU）|The Colab runner has not been approved by the administrator yet (no GPU will be allocated)
角色|Characters
角色卡片牆|Character gallery
選一個角色開始創作。|Choose a character to start creating.
+ 新角色|+ New character
創作|Create
專案|Projects
媒體庫|Media library
搜尋素材|Search assets
搜尋名稱、標籤或場景|Search names, tags or scenes
圖片預覽|Image preview
關閉圖片預覽|Close image preview
圖片預覽，點圖片切換原尺寸|Image preview. Press Enter or Space to toggle actual size.
上一張圖片|Previous image
下一張圖片|Next image
上一張|Previous
下一張|Next
原尺寸|Actual size
適合畫面|Fit to view
分類與詳情|Details and categories
載入大圖…|Loading full image…
大圖載入失敗，請重新開啟或下載原檔。|Could not load the full image. Reopen the preview or download the original.
工作庫|Workflows
資源|Resources
任務|Tasks
管理|Manage
更多|More
帳號|Account
主要導覽|Main navigation
服務正常|Service available
服務異常|Service unavailable
互動說明|Interactive guide
設定密碼|Set password
設定本機管理密碼|Set local admin password
第一次進入先綁定這個介面的密碼。|Set a password for this interface on your first visit.
進入角色工作室，讓每一次生成都有清楚身分與安全邊界。|Enter the character studio with clear identity and access controls for each generation.
密碼|Password
再次確認|Confirm password
進入|Enter
設定並進入|Set password and enter
登入|Sign in
登出|Sign out
管理員|Administrator
操作員|Operator
一般使用者|Member
使用者|User
設定|Settings
名稱|Name
照片|Photos
建立|Create
取消|Cancel
儲存|Save
刪除|Delete
編輯|Edit
關閉|Close
返回|Back
完成|Done
確認|Confirm
重新整理|Refresh
重試|Retry
下載|Download
上傳|Upload
複製|Copy
預覽|Preview
查看|View
開啟|Open
顯示|Show
隱藏|Hide
搜尋|Search
全部|All
上一頁|Previous
下一頁|Next
上一步|Back
下一步|Next
載入中…|Loading…
載入中...|Loading…
儲存中…|Saving…
處理中…|Processing…
準備中|Preparing
尚未設定|Not configured
未設定|Not configured
可用|Available
不可用|Unavailable
已停用|Disabled
啟用|Enable
停用|Disable
建立實驗角色|Create an experimental character
新增角色|Add character
建立角色|Create character
角色創作工作室|Character studio
角色工作室|Character studio
角色設定|Character settings
角色資料|Character details
角色素材|Character assets
角色造型庫|Character wardrobe
角色管理|Manage characters
個人角色|My characters
實驗角色|Experimental character
私人實驗角色|Private experimental character
真人|Realistic
動漫|Anime
未知|Unknown
待補資料|Details needed
需補素材|Assets needed
素材已就緒|Assets ready
本機可用|Available locally
未設定一句話定位|No short description
請輸入角色名稱。|Enter a character name.
請至少選一張照片。|Select at least one photo.
最多一次上傳 6 張照片。|Upload up to six photos at a time.
檔案太大|File is too large
不支援的圖片格式|Unsupported image format
實驗角色已建立。|Experimental character created.
尚未選擇圖片|No image selected
選擇圖片|Choose image
選擇檔案|Choose file
選擇角色|Choose character
目前角色|Current character
最近作品|Recent work
最近輸出|Recent outputs
生成|Generate
開始生成|Generate
生成圖片|Generate image
生成影片|Generate video
生成語音|Generate speech
生成失敗|Generation failed
生成中|Generating
生成中…|Generating…
生成設定|Generation settings
進階設定|Advanced settings
基本設定|Basic settings
必填|Required
可選|Optional
查看流程與模型|View workflow and models
查看 ComfyUI 範本與節點|View ComfyUI template and nodes
查看ComfyUI 範本與節點|View ComfyUI template and nodes
流程與模型|Workflow and models
模型需求|Required models
節點需求|Required nodes
前置需求|Prerequisites
需求|Requirements
來源|Sources
授權|License
模型與檔案|Models and files
操作步驟|Steps
使用技巧|Techniques
用途|Purpose
先準備什麼|What to prepare
會怎麼跑|How it works
使用什麼技巧|Techniques used
調整與排錯|Tuning and troubleshooting
圖內參數|Graph parameters
技術資料與來源|Technical details and sources
可下載工作流|Downloadable workflows
已收錄 JSON|Included JSON
方法與參數|Recipes and settings
上游參考|Upstream references
全部分類|All categories
全部來源|All sources
全部類型|All types
搜尋工作流|Search workflows
搜尋名稱、用途、模型或節點…|Search names, purposes, models or nodes…
載入 ComfyUI|Load into ComfyUI
開啟 ComfyUI|Open ComfyUI
下載 JSON|Download JSON
閱讀來源|Read source
檢查 ComfyUI 節點與模型|Check ComfyUI nodes and models
重新載入|Reload
檢查節點中…|Checking nodes…
部分模型仍需核對|Some models still need checking
已核對依賴，GPU 待驗證|Dependencies checked; GPU validation pending
目前缺少的模型|Currently missing models
目前缺少的節點|Currently missing nodes
沒有符合條件的工作流。|No workflows match these filters.
依用途選擇工作流，檢查模型與節點，再送到自己的 ComfyUI。|Choose a workflow by purpose, check its models and nodes, then load it into your ComfyUI.
先了解用途、執行步驟與技巧，再選擇適合自己的工作流。|Read the purpose, steps and techniques, then choose a workflow that fits your task.
已收錄 JSON；請在自己的 ComfyUI 檢查模型與輸入。尚未完成 GPU 生成驗證。|JSON is included. Check models and inputs in your ComfyUI. GPU generation has not been validated.
這是方法與參數說明，需要依自己的環境建立流程；未附可直接執行的 JSON。|This is a recipe and settings guide. Build the workflow for your environment; no executable JSON is included.
此項目提供上游來源；未附 JSON。請先閱讀原作者說明與授權。|This entry links to the upstream source without bundling JSON. Read the author’s instructions and license.
沒有缺少節點|No missing nodes
未宣告再散布授權|No redistribution license declared
AI 圖片工作室|Image studio
AI 影像工作室|Video studio
聲音工作室|Voice studio
AI 文字工作室|Text studio
文生圖|Text to image
AI 指令改圖|Instruction-based image editing
動漫場景寫真|Anime scene composition
AI 參考圖融合|Reference image blending
真人臉參考肖像|Face-reference portraits
Qwen 2.1 · 保留原圖身份與色彩的多角度肖像|Qwen 2.1 · Multi-angle portraits that keep the original identity and colors
角色身份寫真|Character identity portraits
AI 圖生影片|Image to video
首尾幀影片|First/last-frame video
AI 跳舞影片|Dance video
真人對嘴工具|Live-action lip sync
AI 換人|Video face swap
影片循環接龍|Video loop
聲音生成|Speech generation
角色搭配寫真|Character styling portraits
簡報配音|Presentation voiceover
聲音克隆|Voice cloning
整合語音生成|Integrated speech generation
聲音庫|Voice library
貼文生成器|Post generator
文字生成有聲影片|Text to video with audio
首／尾格有聲影片|First/last-frame video with audio
多參考有聲影片|Multi-reference video with audio
Qwen 2.1 文生圖|Qwen 2.1 text to image
Qwen 2.1 指令改圖|Qwen 2.1 image editing
文生圖 · 指令改圖 · 參考融合 · 真人臉多角度|Text to image · Image editing · Reference blending · Face-reference portraits
圖生影片 · 跳舞 · 真人對嘴 · 影片循環|Image to video · Dance · Lip sync · Video loops
聲音生成 · 簡報配音 · 聲音庫|Speech generation · Presentation voiceover · Voice library
Flux Kontext 重新生成式編輯|Regenerative editing with Flux Kontext
角色原圖合成 · 不會轉成真人|Original character compositing · Keeps the illustrated style
角色原圖|Original character image
保留人物原貌 · AI 去背合成|Keep the original subject · AI background compositing
人物原圖|Original subject image
背景參考圖|Background reference
保留的主體|Subject to keep
主體偵測門檻|Subject detection threshold
邊緣羽化（像素，0 為關閉）|Edge feathering (pixels, 0 = off)
只縮放裁切背景，不重畫人物或補光。person 可能漏掉動漫角色的書包、手腳與髮尾；主體文字可包含道具，例如 person holding a bag，仍需檢查遮罩。羽化預設關閉；開啟會混合邊緣與背景，不能補回漏切部位。|Only the background is resized and cropped; the subject is not redrawn or relit. The person label can miss anime props, limbs and hair. Try including the prop, such as person holding a bag, and inspect the mask. Feathering is off by default; enabling it blends edges with the background and cannot recover missing regions.
AI 辨識人物後保留遮罩內的原始像素，只縮放裁切背景。輸出維持人物原圖尺寸；不重畫臉、不換裝，也不自動補光或生成陰影。去背邊緣需檢查。|AI segments the subject and preserves original pixels inside the mask. Only the background is resized and cropped. Output matches the subject image dimensions, without redrawing faces, changing clothes, relighting, or generating shadows. Check the cutout edges.
InstantID · 依同一張真人正臉生成候選肖像|InstantID · Generate portrait candidates from one real face photo
角色卡原圖雙重身份鎖定 · SDXL Beta|Dual identity guidance from the character profile · SDXL Beta
SCAIL 姿態驅動|SCAIL pose-driven motion
非角色綁定 · Wav2Lip 真人臉口型同步|Independent tool · Wav2Lip for real faces
ReActor 影片換臉|ReActor video face swap
重複或正反播放短片（輸出不含原音訊）|Repeat or reverse short clips (output has no original audio)
依目前入口提供角色聲音或聲音庫克隆|Character voice or library cloning, depending on the entry point
Custom English 批次配音|Custom English batch voiceover
舊入口：請改用「聲音生成」的聲音庫 Clone|Legacy entry: use library cloning in Speech generation
BreezyVoice 台灣國語 · VoxCPM Custom English / 多語|BreezyVoice Taiwanese Mandarin · VoxCPM Custom English / multilingual
參考音訊管理|Reference audio management
姊妹語氣社群文案|Social posts with selectable writing styles
MiniMax H3 FL2VA · 三欄原生提示詞|MiniMax H3 FL2VA · Three native prompt sections
MiniMax H3 Ref2VA · 圖片／影片／音訊|MiniMax H3 Ref2VA · Image / video / audio references
Qwen-Image-2.1 · 中文排版與原生 2K|Qwen-Image-2.1 · Chinese typography and native 2K
Qwen-Image-2.1 · 多圖參考|Qwen-Image-2.1 · Multiple image references
想生成什麼？|What would you like to generate?
想拍什麼場景？|What scene would you like?
正向提示詞|Positive prompt
負向提示詞|Negative prompt
畫面比例|Aspect ratio
步數|Steps
張數|Image count
DOPSD 白幕風格|DOPSD white-backdrop style
種子（-1 隨機）|Seed (-1 for random)
修改指令（英文最佳）|Edit instruction (English works best)
修改指令|Edit instruction
參考強度|Reference strength
場景／角度描述|Scene / camera angle
臉部一致性|Face consistency
候選張數|Candidate count
動態描述|Motion description
影格數|Frame count
過場描述|Transition description
模式|Mode
角色描述|Character description
姿態強度|Pose strength
影格對應|Frame alignment
最多讀取影格數|Maximum frames to read
臉部偵測批次|Face detection batch size
臉部修復|Face restoration
臉部偵測|Face detection
影格率 (fps)|Frame rate (fps)
最多影格數|Maximum frames
重複次數|Repeat count
正反來回（正放後倒放，減少接點跳動）|Ping-pong (play forward then reverse to reduce jumps)
聲音路徑|Voice route
角色聲音|Character voice
聲音庫參考音訊|Voice-library reference audio
聲音庫引擎|Voice-library engine
高品質 ASR Gate（較慢，會等 GPU，逐段檢查失敗重跑）|ASR quality gate (slower; waits for GPU and retries failed chunks)
語音版本|Speech engine
模型|Model
語音引擎|Speech engine
BreezyVoice 聲音|BreezyVoice voice
VoxCPM 模式|VoxCPM mode
語言|Language
口音 / 方言|Accent / dialect
聲紋 Gate（有 reference 時低於相似度會自動重跑）|Speaker-similarity gate (retry when below threshold with a reference)
語氣 / 風格控制|Tone / style control
參考音訊逐字稿（Ultimate Clone 才需要）|Reference transcript (Ultimate Clone only)
要生成的文字|Text to speak
推理步數|Inference steps
哪位姊妹來寫|Writing backend / style
平台|Platform
語調風格|Tone
文章長度|Post length
畫布|Canvas
畫面描述|Scene description
畫風|Art style
幀數（17k+5）|Frame count (17k+5)
加速模式|Acceleration
輸出大小|Output size
參考圖片|Reference image
核准角色造型|Approved character image
核准動漫場景|Approved anime scene
角色臉部參考|Character face reference
起始圖片|Starting image
首幀|First frame
尾幀|Last frame
角色參考圖|Character reference image
舞蹈參考影片|Dance reference video
動作驅動影片|Motion-driving video
人物影片|Person video
上傳語音（未選聲音庫時使用）|Upload speech (when no library voice is selected)
目標影片|Target video
來源臉部|Source face
短影片|Short video
上傳參考音訊（未選聲音庫時使用）|Upload reference audio (when no library voice is selected)
參考音訊（Reference / Ultimate 模式使用）|Reference audio (Reference / Ultimate modes)
首格圖片|First-frame image
尾格圖片|Last-frame image
聲音庫語音|Voice-library audio
動畫模式(AI 生成背景,比例跟參考圖)|Animate (AI-generated background, reference-image aspect ratio)
順序對應|Sequential alignment
影片隨語音長度伸縮|Adjust video duration to match the speech
循環播放|Loop playback
影片重複到語音結束|Repeat video until the speech ends
清晰銳利|Clear and sharp
自然柔和|Soft and natural
不修復|No restoration
保留原始臉部|Keep the original face
已訓練的角色聲音(台灣國語),選人即說|Configured character voice (Taiwanese Mandarin); select a speaker
聲音庫克隆|Library voice cloning
用 聲音庫 的參考音克隆音色,逐字稿自動帶入|Clone from voice-library audio; load its transcript automatically
台灣腔|Taiwanese Mandarin
BreezyVoice reference clone|BreezyVoice reference clone
多語 F5|Multilingual F5
要說英日等外語選這個|Choose this for English, Japanese and other languages
國語通用|General Mandarin
F5-TTS・多語音色克隆|F5-TTS · Multilingual voice cloning
國語台灣口音|Taiwanese Mandarin accent
BreezyVoice・道地台灣腔|BreezyVoice · Taiwanese Mandarin
F5v1（多語 / 中英）|F5v1 (multilingual / Chinese-English)
F5 Base（英文）|F5 Base (English)
E2-TTS（英文）|E2-TTS (English)
日文|Japanese
日本語|Japanese
西班牙文|Spanish
法文|French
德文|German
義大利文|Italian
印地文|Hindi
泰文|Thai
台灣國語|Taiwanese Mandarin
BreezyVoice · operator / AI-Sister 本機聲音|BreezyVoice · Configured local voices
Custom English / 多語|Custom English / multilingual
VoxCPM2 · 口音 / LoRA / reference clone|VoxCPM2 · Accent / LoRA / reference clone
LoRA + 乾淨 reference，不讓模型自由猜聲音|LoRA plus a clean reference to guide the voice
不用參考音，靠描述生成聲音|Create a voice from a description without reference audio
只用參考音（免逐字稿）|Use reference audio without a transcript
真人參考音 + 逐字稿（最像本人）|Reference voice plus transcript for closer voice matching
自動（依文字內容）|Automatic (based on the text)
自動 / 保持文字自然口音|Automatic / natural accent for the text
中文|Chinese
中文 / Mandarin|Chinese / Mandarin
美式標準英文|Standard American English
國際清晰英文|Clear international English
英式英文|British English
澳洲英文|Australian English
印度英文|Indian English
普通話|Standard Mandarin
粵語 / Cantonese|Cantonese
閩南語 / 台語風格|Taiwanese Hokkien style
四川話|Sichuan dialect
吳語|Wu dialect
東北話|Northeastern Chinese
河南話|Henan dialect
陝西話|Shaanxi dialect
山東話|Shandong dialect
天津話|Tianjin dialect
Claude（溫穩・邏輯硬）|Claude (calm and logical)
ChatGPT（冷靜・精準）|ChatGPT (concise and precise)
Gemini（博學・愛比喻）|Gemini (informative and illustrative)
Grok 風格（Claude 本機模擬）|Grok style (simulated by local Claude)
小紅書|Xiaohongshu
親切溫暖|Warm and friendly
專業可信|Professional
幽默風趣|Humorous
走心共鳴|Heartfelt
促銷 CTA|Promotional CTA
短文（1–2 句）|Short (1–2 sentences)
中等（約一段）|Medium (about one paragraph)
長文（2–4 段）|Long (2–4 paragraphs)
原生直式 9:16|Native portrait 9:16
原生橫式 16:9|Native landscape 16:9
原生方形 1:1|Native square 1:1
預覽直式 9:16|Preview portrait 9:16
預覽橫式 16:9|Preview landscape 16:9
預覽方形 1:1|Preview square 1:1
方 1K · 1024×1024|Square 1K · 1024×1024
橫 1K · 1024×768|Landscape 1K · 1024×768
直 1K · 768×1024|Portrait 1K · 768×1024
Stock · 官方 20 步|Stock · Official 20 steps
SageAttention · 20 步|SageAttention · 20 steps
1 MP · 正方形 1024 × 1024|1 MP · Square 1024 × 1024
2 MP · 更多細節|2 MP · More detail
4 MP · 正方形 2048 × 2048|4 MP · Square 2048 × 2048
約 1 MP · 依原圖比例|About 1 MP · Original aspect ratio
約 2.25 MP · 依原圖比例|About 2.25 MP · Original aspect ratio
約 4 MP · 依原圖比例|About 4 MP · Original aspect ratio
女性人像|Woman portrait
男性人像|Man portrait
風景|Landscape
商品|Product
寵物|Pet
場景合成|Scene composition
雙人構圖|Two-person composition
服裝靈感|Clothing inspiration
故事場景|Story scene
創意混搭|Creative mix
輕微擺動|Subtle motion
轉頭微笑|Turn and smile
鏡頭推近|Camera push-in
風吹髮絲|Wind-blown hair
弱|Low
強|High
寬鬆|Loose
緊跟|Follow closely
接近原圖|Close to the original
大幅變化|Larger changes
提示詞建議使用英文，畫面模型對英文較敏感。|English prompts are recommended for this image model.
提示詞建議使用英文，影片模型對英文較敏感。|English prompts are recommended for this video model.
支援中文與英文；要呈現的文字請用引號標明。|Supports Chinese and English. Put text you want rendered in quotation marks.
例如：午後窗邊的一杯咖啡，溫暖自然光，生活攝影|Example: a cup of coffee by a window, warm afternoon light, lifestyle photography
例如：一座雲海中的城堡，晨光照亮塔樓，海報標題為「雲上之城」。|Example: a castle above the clouds, morning light on its towers, poster title “Castle in the Clouds”.
保留 <image1> 的構圖，把背景改成黃昏的海邊；可用 <image2> 指定參考風格。|Keep the composition of <image1>, change the background to a beach at sunset, and use <image2> as a style reference.
依時間順序描述畫面、動作、鏡頭、對白與可見文字。|Describe visuals, action, camera movement, dialogue and visible text in chronological order.
環境音、物理聲響、對白以外的場景聲音；沒有可填 N/A。|Ambient and physical sounds other than dialogue; enter N/A if none.
觀眾聽見、場景內角色聽不見的配樂；不要配樂可填 None.|Background music heard by the audience, not by characters; enter None. for no music.
參考音訊實際說的那段話|The exact words spoken in the reference audio
參考音訊實際說的那段話；聲音庫有 metadata 時會自動帶入|The exact reference transcript; loaded automatically when voice-library metadata is available
參考音訊實際講的英文逐字稿|The exact English transcript of the reference audio
想用這個音色說的內容；長文會自動切段後合併|Text to speak in this voice; long text is split and merged automatically
打字，讓她用這個聲音說出來；長文會自動切段後合併|Enter speech text; long text is split and merged automatically
例如：calm, confident, standard American English, natural meeting voice|Example: calm, confident, standard American English, natural meeting voice
輸入要用 VoxCPM 說出的文字|Enter the text for VoxCPM to speak
工作佇列|Job queue
進行中|Active
排隊中|Queued
執行中|Running
已完成|Completed
已取消|Cancelled
失敗|Failed
中止|Stop
清除|Clear
清除已完成|Clear completed
沒有進行中的任務|No active tasks
目前沒有任務|No tasks right now
最近任務|Recent tasks
任務詳情|Task details
任務記錄|Task history
供應商|Providers
供應商設定|Provider settings
新增供應商|Add provider
新增帳號|Add account
連線|Connection
測試連線|Test connection
連線成功|Connected
連線失敗|Connection failed
API 金鑰|API key
金鑰|API key
端點|Endpoint
預設模型|Default model
本機|Local
外部服務|External service
可用資源|Available resources
重新檢查|Check again
資源管理|Resource management
尚未連接|Not connected
尚未登入|Not signed in
已連接|Connected
使用自己的 API|Use your own API
圖片|Images
影片|Videos
音訊|Audio
文字|Text
素材庫|Asset library
素材|Assets
作品|Outputs
下載原始檔|Download original
上傳圖片|Upload image
上傳影片|Upload video
上傳音訊|Upload audio
從網址下載|Download from URL
貼上網址|Paste a URL
貼上文字|Paste text
上傳 PPTX|Upload PPTX
開始配音|Start voiceover
批次完成後才能下載|Download after the batch completes
無法載入|Unable to load
沒有資料|No data
尚無作品|No outputs yet
尚無角色|No characters yet
先選擇角色|Choose a character first
照片與影片|Photos and videos
儲存設定|Save settings
返回角色|Back to characters
返回工作庫|Back to workflows
來源與授權|Sources and licenses
完整安裝步驟|Full installation steps
公開 Repo|Public repository
互動說明與安裝|Interactive guide and installation
分享這個功能的說明|Share this feature guide
分享連結|Share link
複製連結|Copy link
安裝說明|Installation guide
未執行 GPU 生成|GPU generation was not run
示範案例|Demo scenario
示範輸入|Demo input
示範結果|Demo result
模擬生成|Simulate generation
模擬進度|Simulated progress
重新播放|Replay
資料夾|Folder
備註|Notes
狀態|Status
時間|Time
大小|Size
檔案|File
選取|Select
取消選取|Deselect
匯入|Import
匯出|Export
開始|Start
停止|Stop
登入後繼續|Sign in to continue
請在本機 WebUI 設定|Configure this in your local WebUI
上傳一張角色參考圖與一段動作影片，系統會依動作重新生成角色舞蹈 MP4。背景會重新生成，不保留原影片場景；輸出會沿用動作影片的原音訊。|Upload a character image and a motion video to generate a dance MP4. The background is regenerated; the motion video's original audio is retained.
上傳一段目標影片與一張來源臉部照片，ReActor 會逐格把影片中的臉換成來源臉，可選 GFPGAN／CodeFormer 修復臉部，輸出為動畫 webp。|Upload a target video and source face. ReActor swaps faces frame by frame, with optional GFPGAN or CodeFormer restoration, and outputs animated WebP.
依圖片 1 的比例輸出；參考圖請按順序加入，指令以 <image1> 至 <image4> 指定。|Output uses image 1's aspect ratio. Add references in sequence and refer to them as <image1> through <image4>.
只接受單一、清楚、近正面的真人臉照片；動漫角色、插畫、多人照與遮擋臉孔不適用。|Use one clear, nearly frontal real face. Anime, illustrations, group photos and obscured faces are not supported.
只接受單一、清楚、近正面的真人臉照片；動漫角色、插畫、多人照與遮擋臉孔不適用。保留原圖色彩，逐張生成不同朝向的候選肖像。|Use one clear, nearly frontal real face. Anime, illustrations, group photos and obscured faces are not supported. Keeps the original colors and generates each candidate portrait at a different facing.
可直接使用最多 9 圖、3 影片、3 音訊；六段提示詞與上傳 reference tag 必須一致。|Use up to 9 images, 3 videos and 3 audio clips. The six prompt sections must match the uploaded reference tags.
可直接描述中文海報與排版；PNG 輸出支援透明背景。|Describe Chinese posters and typography directly. PNG output supports transparent backgrounds.
可直接測試，不綁角色；Stock、Sage、EasyCache、TeaCache 都是明確選項。|Use without a bound character. Stock, Sage, EasyCache and TeaCache are explicit choices.
同一個介面整合兩條後端：台灣國語走 BreezyVoice；Custom English / 多語 clone 走 VoxCPM2。VoxCPM 的 Custom English Clone 會同時套 設定的 LoRA 與參考音訊逐字稿，並用聲紋 Gate 避免漂成別人的聲音。|Taiwanese Mandarin uses BreezyVoice; Custom English and multilingual cloning use VoxCPM2. Custom English Clone combines the configured LoRA and reference transcript with a speaker-similarity gate.
寫實角色由伺服器使用角色卡原圖做 InstantID + 換臉雙重鎖定，並在輸出前檢查人物與身份；動漫角色使用既有角色 LoRA。瀏覽器不能替換身份圖、模型或觸發詞。|For realistic characters, the server uses the profile image with InstantID and face swap, then checks the person and identity. Anime characters use their bound LoRA. The browser cannot replace identity inputs, models or trigger words.
從角色頁進入時只提供該角色已驗證的聲音；從一般工具進入時只提供聲音庫克隆。長文會自動分段後合併。|The character entry uses that character's verified voice; the general tool uses library cloning. Long text is split and merged automatically.
快速延伸：丟一句話幫你擴寫成完整貼文；進階模式：自選語調、長度、關鍵字。Claude／Grok 走本機生成，Gemini／ChatGPT 走各自的 API（金鑰由本機環境變數或明確設定的檔案提供）。|Expand an idea into a post, or choose tone, length and keywords. Claude and Grok style use local generation; Gemini and ChatGPT use their APIs with your locally configured credentials.
把短影片重複接成 MP4；可選正放後倒放來減少接點跳動。這個版本不保留原音訊，也不保證每支影片都能完全無縫。從角色作品接續時，輸出會列為一般工具作品。|Repeat a short clip into an MP4. Forward/reverse playback can reduce jumps. Original audio is omitted and seamless results are not guaranteed. Outputs are listed as general-tool work.
會依參考圖重新生成新畫面，不保證保留同一張臉、服裝或人物身分；不作為角色合照或精準換裝入口。|Creates a new image from references. Faces, clothing and identity may change; this is not an exact clothing-transfer or character-group-photo tool.
獨立工具：只適用可清楚偵測臉部的真人影片，不會把人物換成某個角色，也不會驗證影片中的人是 operator。角色頁只會開放具備可驗證角色影片與聲音來源的專屬版本。|Independent tool for real videos with detectable faces. It does not replace or verify identity. Character-specific versions require verified video and voice sources.
管理上傳的參考音訊，供聲音克隆使用。|Manage uploaded reference audio for voice cloning.
管理員工具：貼上長文或上傳 PPTX 備忘稿，一次生成多段 Custom English 配音。|Administrator tool: paste long text or upload PPTX speaker notes to generate multiple Custom English voiceover segments.
舊入口保留給直接連結與回溯測試。日常使用請走「聲音生成」並選聲音庫 Clone，避免同一件事出現兩個入口。|This legacy entry remains for direct links and regression checks. Use library cloning in Speech generation for everyday work.
角色與服裝像素保持不變，只把核准的透明角色圖放進核准的動漫場景。|Preserves character and clothing pixels by compositing the approved transparent character image onto an approved anime scene.
這是 AI 重新生成，不是逐像素修圖；人物臉孔、服裝細節與透明背景可能改變。需要角色一致性時，請從角色頁使用已驗證功能。|This regenerates the image rather than editing individual pixels. Faces, clothing details and transparency may change. Use verified character-page features when identity consistency is required.
首格、尾格皆可單獨使用；至少上傳一張。角色入口仍會套用動漫／真人 guardrail。|Use a first frame, last frame or both; upload at least one. Character entries still apply their anime or realistic-character constraints.
首格、尾格皆可單獨使用；至少上傳一張。角色入口仍會套用動漫／真人 guardrail。本機原生流程：首尾格保留完整畫面，比例不同時等比例補黑邊。|Use a first frame, last frame or both; upload at least one. Character entries still apply their anime or realistic-character constraints. The native local workflow preserves each complete frame and fits it with black padding when aspect ratios differ.
生成資源|Generation resources
先看清楚每個來源現在能不能用；未通過的項目一律不會被自動選中。|Check each source's availability. Sources that have not passed checks are not selected automatically.
金鑰採只寫保存，介面與 API 都不提供讀回。|Credentials are write-only; neither the UI nor API returns their values.
連接 AutoIP|Connect AutoIP
匯入角色與作品|Import characters and media
帳號識別碼|Account identifier
新 API Key|New API key
Key 不會寫進瀏覽器儲存空間；送出後欄位立即清空。|The key is not saved in browser storage. The field clears immediately after submission.
金鑰只寫保存、不提供讀回；按一次就會接著完成零扣點連線、帳號與價格檢查。|The key is stored write-only. Submission checks connectivity, account status and prices without spending credits.
AutoIP 連線與啟用|AutoIP connection and activation
查看上次同步|View last sync
AutoIP 歷史與模板|AutoIP history and templates
AutoIP 輸出品質紀錄（選用）|AutoIP output-quality records (optional)
請先重新執行零扣點 AutoIP 連線檢查。|Run the no-credit AutoIP connection check again first.
目前沒有同一設定的兩個可比較輸出；這項紀錄可以略過。|No two comparable outputs share the same settings. You can skip this record.
保存這兩個品質參考|Save these two quality references
ClipMode 離線匯入|ClipMode offline import
下載打包清單範本|Download package inventory template
內含檔案|Bundled files
僅遠端索引|Remote references only
來源關係|Source relationships
未分類阻擋|Blocked by missing classification
重複|Duplicates
角色分類|Character classification
角色預覽|Character preview
衝突|Conflicts
全部角色|All characters
全部用途|All purposes
這個分類目前沒有素材|No assets in this category
調整角色或來源篩選，或稍後再回來查看。|Change the character or source filters, or check again later.
正在整理素材…|Organizing assets…
載入更多|Load more
先選角色類型|Choose a character type
再選資源範圍|Choose the resource scope
角色快速篩選|Quick character filter
外部目錄唯讀|External catalog is read-only
本機素材|Local assets
外部素材|External assets
聲音|Audio
未命名文字|Untitled text
1. 貼一次 Key|1. Paste the key once
2. 正常生成|2. Generate normally
只寫保存並建立你的私人帳號設定。|Store the key write-only and create your private account settings.
輪替後會直接重新檢查並啟用。|Rotating the key reruns checks and activation.
連線通過後，直接選擇功能、查看即時報價並確認生成。|Once connected, choose a feature, review the current quote and confirm generation.
只讀取帳號狀態、剩餘點數與價格表；檢查本身不生成、不上傳、不扣點，通過後會啟用正常生成。|Reads account status, remaining credits and prices. The check does not generate, upload or spend credits; passing enables normal generation.
只同步 task 狀態和模板名稱／長度；不生成、不下載、不扣點。模板影片下載並納入私人媒體庫後才會出現在可選清單。|Syncs task status and template names/durations without generating, downloading or spending credits. Downloaded templates become selectable after import into your private media library.
下載後仍不綁角色、不判斷動漫或真人|Downloading does not bind a character or classify it as anime or realistic
AutoIP 目前沒有回傳舞蹈模板。|AutoIP has not returned any dance templates.
待私有化 · 不可選|Private import required · Not selectable
可把同一設定的兩個結果存成私人品質參考；這不會決定 AutoIP 能不能使用。|Save two outputs with matching settings as private quality references. This does not determine AutoIP availability.
只有按下「確認匯入媒體庫」才會寫入。整個流程不呼叫 ClipMode、不花點；暫存有期限，取消後立即失效。|Nothing is saved until you confirm media-library import. This flow does not call ClipMode or spend credits. Temporary data expires and cancellation invalidates it.
確認匯入媒體庫|Confirm media-library import
畫面只列出前 12 位角色；總數以上方統計為準。|Only the first 12 characters are shown; the totals above include all entries.
衝突清單已限量顯示；請修正來源檔後重新預覽。|The conflict list is truncated. Fix the source file and preview again.
只處理目前看得到的本機作品；逐一驗證檔案與角色，不會上傳或花點。|Processes only visible local outputs, validating files and characters without uploads or credit charges.
同名角色也不會混在一起；每張卡都標示 Castle 或外部來源。|Characters with identical names stay separate; each card identifies its local or external source.

模型版本|Model version
功能說明|Feature guide
就緒|Ready
缺件|Missing dependencies
工具|Tool
待開放|Not yet available
尚未就緒|Not ready
服務連線異常|Service connection error
搜尋創作工具|Search creation tools
沒有符合條件的工具。|No tools match your search.
改用一般工具|Use the general tool
這個角色不能使用這項工具，已停止送出。|This tool is unavailable for this character. Submission is blocked.
動漫角色|Anime characters
動漫與插畫風格角色|Anime and illustrated characters
真人角色|Realistic characters
真人與寫實風格角色|Real people and realistic-style characters
缺少角色素材或尚待確認分類|Missing character assets or classification
上傳照片建立私人角色|Upload photos to create a private character
前往角色素材|Open character assets
補角色素材|Add character assets
查看素材|View assets
角色與素材分類|Character and asset categories
採集圖片與影片|Collect images and videos
外部角色與資源|External characters and resources
使用者管理|User management
工作流監控|Workflow monitor
開啟 ComfyUI 節點編輯器 ↗|Open ComfyUI node editor ↗
顯示名稱|Display name
權限|Permissions
新增使用者|Add user
重設密碼|Reset password
設定權限|Assigned role
目前權限|Current role
建立時間|Created
操作|Actions
更新|Refresh
更新佇列|Refresh queue
查詢|Search
重跑|Rerun
標籤|Tags
核准|Approve
退回|Reject
批次加入|Add in bulk
提交條件|Submission requirements
查看技術狀態|View technical status
進階操作與新工作流|Advanced actions and new workflow
送出 Mock|Submit mock
送出 DAG|Submit DAG
← 總覽|← Overview
← 執行紀錄|← Runs
先看整體狀態，再進入執行紀錄與詳細資料。|Review the overall status, then inspect individual runs and details.
沒有符合條件的 artifact。|No artifacts match the filters.
還沒有 artifact。|No artifacts yet.
還沒有 event。|No events yet.
目前沒有 workflow run。|No workflow runs yet.
沒有任務紀錄|No task history
我的任務|My tasks
全部任務|All tasks
最近 48 小時|Last 48 hours
目前沒有進行中的任務。|No active tasks.
最近沒有完成或失敗的任務。|No recent completed or failed tasks.
任務服務暫時無法連線，草稿與目前畫面已保留。|The task service is temporarily unavailable. Your draft and current view are preserved.
重新連線|Reconnect
目前沒有執行中或排隊中的 ComfyUI job。|No running or queued ComfyUI jobs.
外部|External
建立平台帳號後，仍需把 Email 加入 Cloudflare Access 政策。|After creating an account, add its email to your Cloudflare Access policy if applicable.
管理 Castle 平台帳號、角色與初次密碼設定狀態。|Manage platform accounts, roles and initial password setup.
選擇符合 Castle 公開格式、由你建立或由服務提供的 JSON／ZIP。Castle 會先建立短效私有暫存，再讓你核對差異；不接受 Cookies、瀏覽器工作階段或私有接口。|Choose a JSON or ZIP you created or received in the supported public format. Review changes in short-lived private staging. Cookies, browser sessions and private interfaces are not accepted.
還沒有 Castle 匯出包？用本機檔案安全打包|No export package yet? Package your local files
先下載清單範本，填入你已下載的角色與媒體；再於 Web_Comfyui 執行下列工具。工具不會登入 ClipMode，也不會讀 Cookies。|Download the inventory template, list your downloaded characters and media, then run the tool in Web_Comfyui. It does not sign into ClipMode or read cookies.
連線、帳號與價格相容性檢查仍在有效期限內；AutoIP 可直接列入正常生成規劃。|Connection, account and price checks are current. AutoIP can be included in normal generation planning.

設定你的登入密碼|Set your sign-in password
信箱驗證已通過，第一次進入請設定 Castle 平台密碼。|Your email is verified. Set your platform password on this first visit.
第一次啟用主控台，請先建立本機管理密碼。|Create a local administrator password to start using the console.
輸入平台密碼|Enter your platform password
本機管理登入|Local administrator sign-in
Cloudflare Access 已確認你的信箱，請輸入 Castle 平台密碼。|Cloudflare Access verified your email. Enter your platform password.
這是 local-workstation 的 ComfyUI 管理入口。|This is the local workstation's ComfyUI administration interface.
密碼至少 8 個字。|Use a password with at least 8 characters.
兩次輸入的密碼不一致。|The passwords do not match.
登入中…|Signing in…
設定中…|Setting up…

互動說明版 · 點功能或生成按鈕，查看實際模型、template 與技巧。|Interactive guide · Choose a tool or Generate to explore its actual models, templates and techniques.
安裝與使用說明|Installation and usage
創作工具|Creation tools
切換 ▾|Switch ▾
幫我想|Brainstorm
加強描述|Enhance description
隨機提示詞|Random prompt
✨ 幫我想|✨ Brainstorm
✨ 加強描述|✨ Enhance description
✨ 隨機提示詞|✨ Random prompt
說明資料載入失敗，請重新整理頁面。|Guide data could not load. Reload the page.
目前沒有可用的創作工具。|No creation tools are currently available.
創作工具暫時無法載入|Creation tools unavailable
創作工具暫時無法載入。確認本機 ComfyUI 已啟動後，重新檢查。|Creation tools could not load. Check that local ComfyUI is running, then try again.
查看一般創作工具|Browse creation tools
已切換到一般創作工具。|Switched to creation tools.
目前角色：|Current character:\u0020
以匯入後的實際節點設定為準。|Use the actual node settings after import.
全部內容|All content
工作流來源|Workflow source
工作流分類|Workflow category
已列出的節點與模型選項都存在；仍需確認素材、版本相容性與 GPU 容量。|The listed nodes and model options are available. Check input assets, version compatibility and GPU capacity before running.
已確認部分依賴；仍有模型選項需在原生圖中核對。|Some dependencies are confirmed. Check the remaining model options in the native graph.
從下方來源查看工作流的用途與設定。|See the source below for this workflow's purpose and settings.
找不到這個工作流，請從工作庫搜尋。|This workflow was not found. Search the workflow library.
搜尋用途、技巧、模型或節點|Search purposes, techniques, models or nodes
收錄狀態|Availability
教學整理|Tutorial notes
方案設定|Recipe settings
有節點或模型尚未具備，請先補齊下列項目。|Some nodes or models are missing. Install the following requirements first.
正在加入 ComfyUI…|Adding to ComfyUI…
此工作流的說明連結|Guide link for this workflow
沒有符合條件的工作流。請調整搜尋或分類。|No workflows match. Adjust the search or category.
環境需求|Environment requirements
節點已具備，模型待確認|Nodes available; models need checking
請依節點說明放置|Use the location specified by the node documentation
讀取失敗|Could not load
預期結果：|Expected result:\u0020
驗證紀錄|Validation record
，可按上方按鈕重試。|. Use the button above to retry.

還沒有角色。先建立一個實驗角色，再開始創作。|No characters yet. Create an experimental character to get started.
Castle 自動影片工作室|Castle automated video studio
從一個構想做到完整影片|Turn an idea into a complete video
選角色、說故事；Castle 自動整理分鏡並選好可用資源，你只要決定何時開始試做。|Choose characters and describe your story. Castle prepares the storyboard and available resources; you decide when to try a shot.
最短只要兩次點擊|Get started in as few as two clicks
準備試做 → 立即試做；中間檢查全部自動完成|Prepare a trial → Try now; the checks in between run automatically
背景音樂庫目前無法安全載入。|The background music library cannot be loaded safely right now.
填構想與角色|Add your idea and characters
按一次準備試做|Select Prepare a trial
Castle 自動準備|Castle prepares the plan
整理故事板與可用方式|Organize the storyboard and available methods
立即試做|Try now
選一個鏡頭直接送出生成|Choose a shot and submit it for generation
用簡單方式開始|Start with a simple plan
填好構想、角色與段落後，按一下準備試做；Castle 會自動整理分鏡與可用方式。|Add your idea, characters and story beats, then select Prepare a trial. Castle organizes the shots and available methods.
單支影片|Single video
一次完成一個主題|Complete one topic at a time
系列內容|Series
共用角色與風格聖經|Share characters and a style bible
短劇|Short drama
依場景與角色狀態延續|Continue from the scene and character states
單支影片：一個清楚重點，先做短而完整。|Single video: start with one clear focus and keep it short and complete.
專案名稱|Project name
一句話構想|One-sentence idea
觀眾|Audience
比例|Aspect ratio
公開平台會自動使用正確比例；私人預覽可自由選擇。|Public platforms use their required aspect ratio automatically; private previews let you choose.
背景音樂（選用）|Background music (optional)
從統一媒體庫選擇|Choose from the unified media library
媒體庫目前沒有可用音訊；仍可先製作無背景音樂版本。|No audio is available in the media library. You can create a version without background music.
音量|Volume
會保留角色說話與環境聲，再統一做社群音量標準化。|Character speech and ambient sound are preserved, then normalized for social platforms.
選角色|Choose characters
目前沒有已分類且有 profile 圖的角色。|No categorized characters with profile images are available.
故事段落|Story beats
＋ 新增段落|＋ Add a beat
移除|Remove
這一段發生什麼？|What happens in this beat?
角色動作|Character action
鏡頭|Shot
秒數|Duration in seconds
聲音／對白|Sound / dialogue
效果音（選用）|Sound effects (optional)
可搜尋、預聽並疊加多段自己的音訊；每段可設定不同進場時間。|Search, preview and layer your own audio clips, with a separate start time for each.
＋ 加一段效果音|＋ Add a sound effect
這一段誰出場？|Who appears in this beat?
專案角色預設都會加入這一段；若某位不出場，再點一下將他排除。動漫與真人請拆成不同鏡頭。|All project characters are included by default. Select a character again to exclude them. Keep anime and real people in separate shots.
先在上方選擇專案角色。|Choose project characters above first.
尚未選擇這一段的出場角色|No characters selected for this beat
準備試做|Prepare a trial
進階：完整專案製作、逐鏡審核與剪輯|Advanced: full production, shot review and editing
繼續既有製作|Continue an existing production
直接從你的最近製作續作；也可以輸入專案 ID。載入清單不會執行、排隊或扣點。|Resume a recent production or enter a project ID. Loading the list does not run jobs, queue work or spend credits.
取回最新進度|Refresh progress
匯入完整 Production Pack JSON|Import a complete Production Pack JSON
1. 放入專案規格|1. Add the project specification
可直接放 production pack；介面只替你包上 dry-run 外層，原始內容仍由伺服器嚴格檢查。|Paste a production pack directly. The interface wraps it in a dry-run request; the server still validates the original content strictly.
上限 2.06 MiB|Limit: 2.06 MiB
選擇 JSON 檔案|Choose a JSON file
也可以直接貼上 JSON|Or paste JSON directly
檢查規劃（不執行）|Check the plan (without running)
角色創作資源中心|Character creation resources
同一個角色、同一份素材，在本機 5090、AutoIP 與離線匯入之間保持清楚來源與安全邊界。|Keep character and asset provenance clear across the local 5090, AutoIP and offline imports, with separate access boundaries.
預設安全模式|Safe mode by default
不會自動上傳、不會自動花點，也不會讀取網站 Cookies。|No automatic uploads, spending or website cookie access.
重新整理狀態|Refresh status
暫時無法取得|Temporarily unavailable
我的 5090|My 5090
狀態資料目前無法讀取，所有寫入與付費動作保持關閉。|Status information is unavailable. All write and paid actions remain disabled.
不會執行生成|Generation is disabled
需要 ClipMode JSON／ZIP 匯出包；Castle 不會讀取瀏覽器 Cookie。|A ClipMode JSON/ZIP export is required. Castle does not read browser cookies.
MiniMAX H3 目前不會執行|MiniMAX H3 is currently disabled
沒有另行取得適用授權前，這項功能不會下載模型或執行。|This feature will not download models or run until the applicable license has been obtained separately.
○ 授權紀錄待完成|○ License record pending
○ 鎖定模型待完成|○ Pinned model pending
○ 原生節點待完成|○ Native nodes pending
○ 功能技術相容性待完成|○ Feature compatibility pending
授權限制中|License restricted
儲存並啟用 AutoIP|Save and enable AutoIP
請先安全儲存 AutoIP API Key。|Securely save your AutoIP API key first.
檢查並啟用 AutoIP|Check and enable AutoIP
同步歷史與舞蹈模板（零扣點）|Sync history and dance templates (no credits spent)
1 選擇匯出包|1 Choose an export
2 安全分析|2 Analyze safely
3 核對差異|3 Review changes
4 匯入媒體庫|4 Import into the media library
拖放 ClipMode 匯出包到這裡|Drop a ClipMode export here
或點一下選擇 JSON／ZIP（上限 64 MiB）|Or select a JSON/ZIP file (up to 64 MiB)
分析並建立暫存|Analyze and stage
核對最後差異|Review final changes
取消這次匯入|Cancel this import
統一媒體庫|Unified media library
Castle 角色與外部角色分開識別；外部目錄目前只供整理與查看，不會直接進入生成。|Castle and external characters are identified separately. The external catalog is currently for organization and viewing; it does not feed directly into generation.
插畫|Illustration
未分類|Uncategorized
全部資源|All resources
Castle 與外部目錄|Castle and external catalogs
Castle 本機|Local Castle
我的 5090 作品|My 5090 creations
外部目錄|External catalog
唯讀角色與素材|Read-only characters and assets
全|All
兩個目錄|Both catalogs
這個類型與範圍目前沒有角色。|No characters match this type and scope.
單張或多張參考圖都從這裡生成；系統會自動選擇相符路線，當下價格只作紀錄。|Generate from one or more reference images here. The system selects a matching route; the current price is recorded for reference.
尚未選擇參考圖|No reference images selected
從媒體庫選擇一張或多張已驗證圖片後即可生成。|Select one or more verified images from the media library to generate.
查看全部|View all
點擊或拖曳上傳|Click or drag to upload
從素材庫選擇|Choose from the asset library
方式一：上傳檔案|Method 1: upload a file
方式二：從網址下載|Method 2: download from a URL
方式三：fb_crawl 工作區影片|Method 3: fb_crawl workspace video
使用|Use
讀取失敗：此資料由安裝後的本機服務提供；說明站沒有個人資料。|Could not load: this data comes from your installed local service. The guide site contains no personal data.
方式四：Google Drive 登入 / 分享連結|Method 4: Google Drive sign-in / shared link
登入 Google Drive|Sign in to Google Drive
Drive 狀態讀取失敗：此資料由安裝後的本機服務提供；說明站沒有個人資料。|Could not load Drive status: this data comes from your installed local service. The guide site contains no personal data.
或貼上分享連結|Or paste a shared link
請從聲音庫選擇或上傳一段語音。|Choose a voice from the library or upload a speech clip.
聲音方式|Voice method
聲音庫克隆|Voice library cloning
預設下載格式|Default download format
未壓縮・適合剪輯|Uncompressed · suitable for editing
檔案較小・通用|Smaller file · widely supported
720p 黑底影片・直接上傳|720p video on black · ready to upload
之後按下載時會優先使用這個格式；作品詳細裡仍可隨時改選 WAV、MP3 或 MP4。|Downloads will use this format by default. You can still choose WAV, MP3 or MP4 in the result details.
克隆方式|Cloning method
台灣腔走 BreezyVoice；要說英文、日文等外語請選多語 F5。兩者都需要參考音訊的逐字稿。|Use BreezyVoice for a Taiwanese accent and multilingual F5 for English, Japanese and other languages. Both require a transcript of the reference audio.
歷史批次|Previous batches
目前沒有歷史批次。|No previous batches.
歷史批次讀取失敗：此資料由安裝後的本機服務提供；說明站沒有個人資料。|Could not load previous batches: this data comes from your installed local service. The guide site contains no personal data.
長文貼進來,空行分段;每段一個音檔|Paste long text; blank lines separate paragraphs, each producing one audio file
抽出每頁備忘稿(notes),一頁一段|Extract speaker notes, with one segment per slide
檢查段落|Check segments
參考音來源|Reference audio source
從聲音庫選|Choose from the voice library
上傳新音訊|Upload new audio
文字內容|Text content
來源 / 備註|Source / notes
參考音訊逐字稿|Reference audio transcript
音訊檔（mp3 / wav / m4a / ogg / flac）|Audio file (mp3 / wav / m4a / ogg / flac)
聲音庫還是空的，上傳第一段參考音訊吧。|The voice library is empty. Upload your first reference clip.
快速延伸|Quick expansion
進階模式|Advanced mode
一句話|One sentence
目標平台|Target platform
至少選一個參考|Select at least one reference

Preview / 試演模式|Preview mode
試演模式：Colab 語音線路尚未通過驗證，僅限管理員試用。|Preview mode: the Colab voice lane has not passed qualification yet. Admin only.
試演模式僅限管理員使用|Preview mode is available to admins only
動作參考|Motion reference
開始替換人物|Replace the person
此功能不能使用原預設平台；已選擇可用方式，請確認後送出。|The saved default is unavailable for this feature. Review the available selection before submitting.
AutoIP 比例|AutoIP aspect ratio
AutoIP 秒數|AutoIP seconds
AutoIP 解析度|AutoIP resolution
CU|CU
CU ·|CU ·
Local wall|Local wall time
Local wall；測量時間：|Local wall time; measured at:\x20
·|·
.|.
/|/
：|:\x20
。|.
「|“
（| (
）|)
· Preview / 試演模式|· Preview mode
· 估計，非官方報價 · 來源 ID：|· Estimate, not an official quote · Source ID:\x20
· 使用中|· In use
· 依前一步成果執行|· Uses the previous step's output
· 倍率：|· Multiplier:\x20
· 實扣|· Actual charge\x20
· 實扣−報價|· Actual charge minus quote\x20
· 工作階段|· Session\x20
· 待調整|· Needs adjustment
· 排隊|· Queued\x20
· 本次已用|· Used this session\x20
· 測量時間：|· Measured at:\x20
· 版本：|· Version:\x20
上移|Move up
下移|Move down
個已連接帳號；自動安排時仍會檢查餘額。|connected accounts; automatic placement still checks balances.
分鐘|minutes
功能|Feature
可能適用，非保證|may apply; not guaranteed
圖片類型|Image type
執行位置|Execution location
本機使用權|Local access
次候選）|candidate attempts)
次，下一次|attempts; next attempt\x20
步已完成|steps completed
秒|s
秒 /|s /\x20
筆待對帳|entries awaiting reconciliation
點|credits
點。|credits.
16:9 橫式|16:9 landscape
9:16 直式|9:16 portrait
A100 → H100 → G4（依供應）|A100 → H100 → G4 (subject to availability)
A100 暫不可用，五分鐘後再試一次|A100 is unavailable; retry once in five minutes
AutoIP 影片秒數|AutoIP video duration
AutoIP 影片規格|AutoIP video specifications
AutoIP 影片規格 ·|AutoIP video specifications ·\x20
AutoIP 影片解析度|AutoIP video resolution
AutoIP 文生圖|AutoIP text to image
AutoIP 文生影片|AutoIP text to video
AutoIP 服務配方|AutoIP service recipe
AutoIP 無法保留目前的模型、採樣或種子設定|AutoIP cannot preserve the current model, sampling or seed settings
AutoIP 畫面比例|AutoIP aspect ratio
AutoIP 點數上限|AutoIP credit limit
AutoIP：報價上限|AutoIP: quote upper bound\x20
Castle 帳號：|Castle account:\x20
Colab A100 預估 CU／小時|Estimated Colab A100 CU/hour
Colab A100 預估 CU／小時（依帳號資源面板，可留空）|Estimated Colab A100 CU/hour (from your account's resource panel; optional)
Colab 任務|Colab tasks
Colab 入列前檢查未完成；請確認素材與帳號後建立新請求|Colab admission checks are incomplete; check the inputs and account, then create a new request
Colab 執行帳號|Colab execution account
Colab 工作階段|Colab session
Colab 工作階段配置已達滾動 24 小時 24 回合，請稍後再試。|Colab session allocation has reached 24 rounds in a rolling 24 hours. Try again later.
Colab 準備與閒置 CU 列工作階段帳目；各工作 CU 另列。工作階段保留期限與釋放控制。|Colab setup and idle CU appear in the session ledger; each job's CU is listed separately. Session retention and release controls apply.
Colab 環境準備也會用點；停止門檻依餘額變化監測，並非 Google 的硬性扣款上限。|Colab setup also uses credits. The stop threshold monitors balance changes and is not a hard Google spending limit.
Colab 配置重試至少間隔 10 分鐘，請稍後再試。|Wait at least 10 minutes between Colab allocation retries. Try again later.
Colab 點數停止門檻|Colab credit stop threshold
Comfy Cloud 已部署工作流|Comfy Cloud deployed workflow
Comfy Cloud 點數門檻|Comfy Cloud credit threshold
GPU 與執行上限|GPU and execution limits
Google Colab 帳號|Google Colab accounts
Google 帳號|Google account
Google 帳號已連接；可開啟使用。|Google account connected; you can enable it now.
Google 授權碼|Google authorization code
Google 登入暫時無法開啟，請稍後再試。|Google sign-in is temporarily unavailable. Try again later.
Google 登入網址無效|Invalid Google sign-in URL
Google 連線逾時；會先確認既有任務，不會重複申請 GPU。|Google connection timed out. Existing jobs will be checked before requesting another GPU.
Local wall 含佇列與輪詢；跨 GPU 耗時為估計|Local wall time includes queueing and polling; runtime on other GPUs is estimated
MiniMax H3 原生尾格影片|MiniMax H3 native last-frame video
MiniMax H3 原生首尾格影片|MiniMax H3 native first-and-last-frame video
MiniMax H3 原生首格影片|MiniMax H3 native first-frame video
PRISM / P-H3（不同於本機原工作流程）|PRISM / P-H3 (different from the original local workflow)
RunningHub Native POINT 上限|RunningHub Native POINT limit
RunningHub 官方金鑰說明|RunningHub official key guide
RunningHub 已發布工作流|RunningHub published workflow
RunningHub 金幣門檻|RunningHub coin threshold
」。開啟下方授權頁，選擇訂閱所屬的 Google 帳號，再將授權碼貼回這裡。|”. Open the authorization page below, select the Google account with your subscription, then paste the authorization code here.
」的已完成成果。|” completed output.
」|”
上一筆提交仍待確認，會沿用原請求識別碼。|The previous submission is still unconfirmed; the original request ID will be reused.
上次查詢餘額：|Last balance check:\x20
上游成果類型（執行時驗證）|Upstream output type (verified at execution)
上限| upper bound
下載成果|Downloading outputs
下載成果不是有效的圖片|The downloaded output is not a valid image
下載成果沒有有效的影音串流|The downloaded output has no valid audio or video stream
不使用此素材|Do not use this input
不支援|Unsupported
不支援的參考檔案格式|Unsupported reference file format
不支援的生成設定|Unsupported generation settings
不支援這個 GPU 選項|This GPU option is unsupported
不適用|Not applicable
不需要參考檔案。|No reference files needed.
不需要帳號或金鑰。|No account or key needed.
串接圖片、影片與聲音功能，為每一步選擇運算平台。|Connect image, video and voice features, choosing a compute platform for each step.
五個運算平台|Five compute platforms
仍需此連線確認原任務，完成後可移除|This connection is still needed to confirm the original job; remove it after completion
仍需此連線確認原任務，完成後可移除。|This connection is still needed to confirm the original job; remove it after completion.
以上規格只用於 AutoIP；本機與 Colab 沿用原本的影片設定。|These specifications apply only to AutoIP; local and Colab use the original video settings.
以結果未知結案|Close with unknown outcome
任務分頁回應尚待確認。|The task pagination response is unconfirmed.
任務回應尚待確認。|The task response is unconfirmed.
任務已保留，提交狀態仍待確認。|Task reserved; submission status is still unconfirmed.
任務狀態已更新。|Task status updated.
任務狀態暫時無法更新，已保留目前紀錄。|Task status could not be updated. The current records have been kept.
企業共享金鑰不接受原生工作；請在 RunningHub 建立會員金鑰後更換|Shared enterprise keys cannot run native jobs; create a membership key in RunningHub and replace this key
企業錢包|Enterprise wallet
估計|Estimate
估計，非官方報價|Estimate, not an official quote
估計，非官方報價；依 Local wall 與 GPU 秒費率計算，實扣待對帳|Estimate based on local wall time and the per-second GPU rate. Actual charges await reconciliation. This is not an official quote.
估計，非官方報價；公開作者約 60 POINT／4 分鐘作包絡參考，非 Native 48GB 費率|Unofficial estimate based on the published reference of about 60 POINT per 4 minutes. The Native 48GB rate may differ.
使用 Google 登入|Sign in with Google
使用「|Use “
使用你的 AutoIP 帳號生成圖片與影片。|Generate images and videos with your AutoIP account.
使用你的 Google 帳號與 Colab 運算額度。|Use your Google account and Colab compute credits.
使用你的 RunningHub 帳號執行工作流。|Run workflows with your RunningHub account.
使用本次輸入內容。|Use the inputs for this production.
使用校準素材開始生成|Generate with calibration inputs
使用核准的原角色素材與功能預設設定；下方表單自訂值不套用於校準。|Use the approved original character inputs and feature defaults; custom form values do not apply to calibration.
使用狀態已更新。|Usage status updated.
使用目前表單素材|Use current form inputs
使用這台主機的 GPU，依共用佇列排隊。|Use this host's GPU through the shared queue.
例如：我的 Ultra、我的 Pro|For example: My Ultra, My Pro
例如：溫和、清晰的中性聲線；依文字描述設計聲音，不使用真人聲音參考。|For example: a gentle, clear neutral voice. Design a voice from text without a real person's voice reference.
供應商未提供可確認的報價|The provider did not supply a verifiable quote
依序選取首幀與尾幀；也可以只提供首幀。|Select the first and last frames in order; providing only the first frame is also allowed.
依序選擇可用且支援這次需求的平台。|Choose the first available platform that supports this request.
依描述生成合成聲音，驗證音訊後交給真人影片對嘴；不綁定或驗證任何角色身份。|Generate a synthetic voice from a description, verify the audio, then use it for lip sync in a live-action video. No character identity is bound or verified.
依語音長度伸縮|Stretch to match speech duration
依賴本機語音模型、角色聲音設定與服務程序；沒有可直接移植的純 Comfy API 圖。|Depends on local voice models, character voice settings and services; no portable standalone Comfy API graph is available.
保守採 Standard／Creator 30 分鐘上限；未假定帳號為 Pro|Conservatively uses the Standard/Creator 30-minute limit; does not assume a Pro account
保留連線|Keep connection
修正已部署後，授權重新驗證|After deploying the fix, authorize revalidation for\x20
修正後重新驗證|Revalidate after fixing
個人預設：|Personal default:\x20
停止並釋放 GPU|Stop and release GPU
停止任務|Stop task
停止狀態尚未確認，請更新任務後再試。|Stop status is unconfirmed. Refresh the task and try again.
停止要求已送出，正在等待服務確認。|Stop requested; waiting for the service to confirm.
停止要求已送出；已完成成果會保留。|Stop requested; completed outputs will be kept.
僅本次：同意把聲音、參考文字與專屬權重上傳至所選遠端平台|This request only: allow uploading voice, reference text and dedicated weights to the selected remote platform
僅選到 AutoIP 時，改用此服務支援的影片規格。|These supported video specifications apply only when AutoIP is selected.
儲存例外|Save exception
儲存工作階段設定|Save session settings
儲存後會清空欄位。|The field will be cleared after saving.
儲存金鑰|Save key
儲存順序|Save order
儲存預設|Save default
先估價；每案每平台跨重新驗證最多三次。執行失敗停平台，契約失敗只停該功能類別；品質判斷不停止。|Get a quote first. Each case allows three attempts per platform across revalidations. Execution failures stop the platform; contract failures stop only that feature category; quality decisions do not stop it.
先依指令修改圖片，再將確認完成的成果交給影片步驟。|Edit the image using the instruction, then pass the verified output to the video step.
先在自己的供應商環境安裝並驗證以下模型與節點；尚未驗證遠端 GPU、記憶體或付費權益。|Install and verify these models and nodes in your own provider environment first. Remote GPU, memory and paid access have not been verified.
先生成一張圖片，驗證完成後交給下一步製作影片。|Generate an image, verify it, then pass it to the next step to make a video.
先開啟你要使用的平台。|Enable the platforms you want to use first.
內容描述|Content description
再次確認釋放|Confirm release again
分別新增你的 Ultra、Pro 帳號並完成 Google 授權。連接後可查看餘額；生成請到「資源 → Google Colab · H3」。|Add your Ultra and Pro accounts separately and complete Google authorization. Once connected, you can check balances; generate from “Resources → Google Colab · H3”.
初始化缺件：模型需先在你的 RunningHub 帳號收藏；缺少節點或欄位亦須先補齊|Setup is incomplete: save the models to your RunningHub account first, and add any missing nodes or fields
前一步|Previous step
功能列表暫時無法讀取。|The feature list is temporarily unavailable.
功能預設平台|Default platform for this feature
動畫|Animation
原任務成果尚未通過持久化驗證，請勿重送。|The original job's output has not passed durable verification. Do not resubmit.
原任務查詢尚未確認，已保留紀錄。|The original job lookup is unconfirmed. Its record has been kept.
原本的生成表單已關閉。|The original generation form has closed.
原生配方已建置，待校準授權|Native recipe built; awaiting calibration authorization
原請求在派送前遭停止鎖拒絕|The original request was rejected by the stop lock before dispatch
原選帳號目前不可用|The previously selected account is unavailable
去背模型、遮罩與合成版位有專屬處理；尚未建立逐項保留其參數的託管配方。|Background removal, masks and compositing layouts require dedicated handling; no hosted recipe preserves all these parameters yet.
參考檔案副檔名與內容不符|The reference file's extension does not match its contents
參考檔案合計上限為 32 MB|Reference files must total no more than 32 MB
參考檔案合計上限為 32 MB。|Reference files must total no more than 32 MB.
參考檔案最多 8 個，合計上限為 32 MB|At most 8 reference files, totaling no more than 32 MB
參考檔案（合計最多 32 MB）|Reference files (32 MB total maximum)
參考素材、角色綁定或描述尚未通過檢查|Reference inputs, character binding or description have not passed validation
參考素材不符合此方式的要求|The reference inputs do not meet this method's requirements
參考素材生影片|Reference to video
參考素材與描述不一致|Reference inputs and description do not match
取得 AutoIP API 金鑰|Get an AutoIP API key
取得 Comfy API 金鑰|Get a Comfy API key
取消搶機|Cancel allocation attempts
取消更換|Cancel replacement
只影響新任務；現有任務維持原平台。|Applies only to new tasks; existing tasks keep their original platform.
可執行|Available
可清楚辨識臉部的真人影片|Live-action video with a clearly identifiable face
可用餘額不足|Insufficient available balance
可用：|Available:\x20
各執行方式的可用條件|Availability requirements for each execution method
各平台分別檢查預估用量；這些門檻並非平台硬性扣款上限。|Each platform checks its estimated usage separately. These thresholds are not hard provider spending limits.
同一請求識別碼不能用於不同內容|A request ID cannot be reused for different content
同時執行上限不符合此平台要求|The concurrency limit does not meet this platform's requirements
啟動模型服務|Starting model service
圖片尺寸|Image size
圖片描述|Image description
圖片製作|Image generation
圖片製作影片|Image to video
在 Colab 生成|Generate on Colab
在 Comfy 官方雲端執行支援的工作流。|Run supported workflows on Comfy's official cloud.
在 Google 選擇自己的帳號，再貼上授權碼。|Choose your own account in Google, then paste the authorization code.
在描述中使用 @Image1、@Video1 或 @Audio1 指定各類參考素材；每個素材都必須提及。|Use @Image1, @Video1 or @Audio1 in the description to identify references; mention every input.
執行上限與 Colab 帳號|Execution limits and Colab account
執行器來源不能是符號連結|The runner source must not be a symbolic link
執行失敗|Execution failed
執行帳號|Execution account
執行條件尚未確認。請檢查上限或更新狀態。|Execution requirements are unconfirmed. Check the limits or refresh status.
執行步驟|Execution steps
執行環境尚有缺件|The execution environment still has missing dependencies
執行環境尚未就緒|The execution environment is not ready
執行結果未知，已結案|Execution outcome unknown; closed
執行階段：|Execution stage:\x20
報價|Quote\x20
報價上限|Quote upper bound
報價上限（原價）；離峰折扣可能適用，非保證|Quote upper bound (regular price); off-peak discounts may apply, but are not guaranteed
報價尚未確認，請查看平台條件。|The quote is unconfirmed. Check the platform requirements.
報價已變更，請重新確認|The quote changed; confirm it again
多步製作|Multi-step production
失敗，GPU 已釋放|Failed; GPU released
安裝環境與模型|Installing environment and models
完成登入|Finish sign-in
完成連線|Finish connecting
完成，GPU 已釋放|Completed; GPU released
實際 GPU：|Actual GPU:\x20
實際 GPU：未分配|Actual GPU: unassigned
實際 GPU：確認中|Actual GPU: checking
寫實|Realistic
將使用已開啟工作階段 ·|Will use the open session ·\x20
將等候目前工作階段配置完成|Will wait for the current session allocation
將開啟新的工作階段 · A100 → H100 → G4|Will open a new session · A100 → H100 → G4
對嘴影片|Lip-sync video
尚未取得本機使用權|Local access has not been granted
尚未安裝 Colab 連線環境|The Colab connection environment is not installed
尚未安裝 Colab 選用環境。完成安裝設定後，即可連接 Google 帳號並在這裡生成。|The optional Colab environment is not installed. Finish setup to connect Google accounts and generate here.
尚未建立製作，請檢查必要內容與連線後再試。|Production was not created. Check required inputs and connections, then try again.
尚未新增帳號|No accounts added yet
尚未查詢|Not checked yet
尚未確認 RunningHub 金鑰類型；請先在我的運算平台測試連線|RunningHub key type is unconfirmed; test the connection in My compute platforms first
尚未確認金鑰類型|Key type unconfirmed
尚未設定平台連線|Platform connection is not configured
尚未設定服務連線|Service connection is not configured
尚未設定此功能的雲端工作流|No cloud workflow is configured for this feature
尚未設定此功能的雲端配方|No cloud recipe is configured for this feature
尚未設定此執行方式|This execution method is not configured
尚未連接雲端平台|No cloud platforms connected yet
尚未選取檔案|No files selected
尚未選擇|Not selected
尚未開啟使用|Usage is not enabled
尚無 Colab 任務|No Colab tasks yet
尚無多步製作紀錄。|No multi-step production history yet.
尚無運算任務。|No compute tasks yet.
尚缺 A100 專屬費率估價；不以目前閒置費率推算|An A100-specific rate estimate is required; the current idle rate will not be used
尺寸與比例欄位互相衝突|Size and aspect ratio fields conflict
工作執行中|Job running
工作失敗|Job failed
工作已取消|Job cancelled
工作已完成|Job completed
工作流影片長度|Workflow video duration
工作流：|Workflow:\x20
工作階段帳目（準備與閒置）：已觀測|Session ledger (setup and idle): observed\x20
工作階段狀態暫時無法確認|Session status is temporarily unconfirmed
工作階段設定已更新。|Session settings updated.
已保留任務|Task reserved
已停止|Stopped
已儲存。|Saved.
已取消，GPU 已釋放|Cancelled; GPU released
已找到原製作。|Found the original production.
已記錄運算請求，請在表單內查看任務狀態。|Compute request recorded. Check the task status in the form.
已連線|Connected
模型別名證據未通過，尚未就緒|Model alias verification failed. The platform is not ready yet.
POINT 閒置觀察通過（實測）|POINT balance stayed stable during the idle test
POINT 餘額下降，平台已停止，待對帳|POINT balance dropped. The platform has stopped pending reconciliation.
錯過指定監測時間，平台暫停，待對帳|Scheduled check missed. The platform is paused pending reconciliation.
三個收藏模型 MD5 已驗；既有內建模型沿用。首筆完成後監測 POINT +5/+15/+30/+60 分鐘|MD5 verified for three saved models. Existing built-in models are reused. Check the POINT balance 5, 15, 30 and 60 minutes after the first job finishes.
內建模型同名同大小、hash 未驗；私人 LoRA provenance-verified（固定 HF SHA＋精確大小，遠端 hash 未提供）|Built-in model names and sizes match. Hashes are unverified. Private LoRA provenance verified by pinned HF SHA and exact size (remote hash unavailable).
已達同時執行上限|Concurrency limit reached
已選用，暫時不可用|Selected, temporarily unavailable
帳號估計|Account estimate
帳號名稱|Account name
帳號尚未連線|Account is not connected
帳號正在配置 GPU，請稍候幾秒再送出|The account is allocating a GPU. Wait a few seconds before submitting
帳號缺少原模型或節點；請查看平台就緒清單|The account is missing original models or nodes; check platform readiness
帳號類型：|Account type:\x20
平台暫時無回應，請稍後再試|The platform is temporarily unresponsive; try again later
平台暫時無法使用。|The platform is temporarily unavailable.
平台目前無法使用|The platform is currently unavailable
平台管理|Platform administration
平台金鑰尚未通過驗證|The platform key has not passed verification
延長影片|Extend video
延長影片需要一段來源影片|Video extension requires a source video
影片動作與場景|Video motion and scene
影片對嘴|Video lip sync
影片尺寸|Video size
影片影格對應|Video frame mapping
影片方式|Video method
影片與聲音|Video and audio
影片製作|Video generation
影片長度不在此工作流支援範圍|Video duration is outside this workflow's supported range
待對帳|Awaiting reconciliation
循環播放原影片|Loop the original video
成果|Output\x20
成果類型|Output type
我的 Google 帳號|My Google account
我的運算平台|My compute platforms
所有功能沿用新任務預設。|All features use the new task default.
所選工作流無法保留部分設定|The selected workflow cannot preserve some settings
批次語音包含聲音庫授權及服務編排，不是單一 Comfy API 圖。|Batch speech involves voice library permissions and service orchestration; it is not a single Comfy API graph.
找不到這個帳號|Account not found
指令改圖|Instruction-based image editing
指令改圖 → 影片|Edit image → Video
指定 GPU：|Requested GPU:\x20
指定功能|Specific feature
授權查核此原任務並以執行結果未知結案？不會宣稱未執行，也不會重送。首次查核後至少等 60 秒再操作一次。|Authorize checking this original task and closing it with an unknown execution outcome? This does not claim it never ran and will not resubmit it. Wait at least 60 seconds after the first check before checking again.
授權碼|Authorization code
描述欄位互相衝突|Description fields conflict
描述畫面、動作或輸入要朗讀的文字|Describe the scene or motion, or enter text to read aloud
提交回應尚未確認；請確認原提交，避免重複製作。|Submission response is unconfirmed. Check the original submission to avoid duplicate productions.
提交待確認|Submission unconfirmed
提交檢查未通過，請調整設定後再試。|Submission checks failed. Adjust the settings and try again.
提交狀態待確認|Submission status unconfirmed
提交生成|Submitting generation
提交結果尚未確認。請確認原請求；系統會沿用同一識別碼。|Submission outcome is unconfirmed. Check the original request; the same ID will be reused.
提交結果尚未確認，請使用「確認並重試原請求」。|Submission outcome is unconfirmed. Use “Confirm and retry original request”.
搶機中：第|Allocating: attempt\x20
擁有者估計，非官方報價|Owner estimate, not an official quote
操作回應尚未確認，請更新紀錄；不會另建相同製作。|Operation response is unconfirmed. Refresh history; no duplicate production will be created.
操作未完成，請稍後再試|The operation did not complete. Try again later
操作未完成，請重新整理後再試。|The operation did not complete. Refresh and try again.
整理成果中|Collecting outputs
文字企劃使用外部文字服務與產品流程，沒有對應的 Comfy 模型圖。|Text planning uses an external text service and product workflow; there is no corresponding Comfy model graph.
文字生圖|Text to image
文字生圖 → 影片|Text to image → Video
文字生影片|Text to video
新任務的安排已儲存。|New task placement saved.
新任務預設|New task default
新增並連接|Add and connect
新增步驟|Add step
新增步驟並選擇功能；素材可來自自己的檔案或前一步已驗證的第一份成果。角色專用功能請由角色工作室使用。|Add steps and choose features. Inputs can come from your files or the previous step's first verified output. Use the character studio for character-specific features.
新增製作|New production
既有工作階段帳號不符或關閉中，請先確認釋放|The existing session belongs to a different account or is closing; confirm release first
暫無法取得|Temporarily unavailable
更換金鑰|Replace key
更新任務|Refresh tasks
更新可用狀態|Refresh availability
更新帳號報價|Refresh account quote
更新紀錄|Refresh history
更新這筆任務|Refresh this task
更新餘額|Refresh balance
最多 3 段聲音參考。|Up to 3 voice references.
最多 8 張圖片；有參考圖時會以第一張進行圖片編輯。|Up to 8 images; the first reference image will be used for image editing.
最多提供 8 個參考檔案|At most 8 reference files
最後確認：|Last verified:\x20
最長 6 小時。關閉工作階段會等目前工作結束；閒置或達到上限會釋放 GPU。|Maximum 6 hours. Closing waits for the current job to finish; idle timeout or the usage limit releases the GPU.
最長執行分鐘|Maximum execution minutes
會員點數|Membership credits
未指定|Unspecified
未提供|Not provided
未能讀取個人預設，請選擇執行位置。|Could not load personal defaults. Choose an execution location.
未通過提交檢查|Submission checks failed
未通過檢查|Checks failed
未開啟|Not open
本案在此平台已達三次上限（跨重新驗證）|This case has reached three attempts on this platform across revalidations
本機、Colab 與依此工作流部署的平台使用此長度。|Local, Colab and platforms deployed with this workflow use this duration.
本機使用權已更新。|Local access updated.
本機使用權已開放|Local access granted
本機使用權與連線|Local access and connections
本機必要模型或元件尚未就緒|Required local models or components are not ready
本機既有工作流程|Existing local workflow
本機環境尚未就緒|The local environment is not ready
查核尚未符合結案條件，已保留原任務。|Closure requirements have not been met. The original task has been kept.
查核已記錄；尚未結案時請至少 60 秒後再次查核。|Check recorded. If still open, wait at least 60 seconds before checking again.
查看 Colab 安裝說明|View Colab installation guide
查看各方式的支援條件|View support requirements
查看成果|View output\x20
查看誰已連接平台；每人自行管理金鑰與雲端費用。|See who has connected platforms; each person manages their own keys and cloud costs.
校準素材|Calibration inputs
模型：|Models:\x20
橫式 16:9|Landscape 16:9
橫式 4:3|Landscape 4:3
檢查設定|Checking settings
正在停止|Stopping
正在啟動|Starting
正在提交|Submitting
正在提交生成…|Submitting generation…
正在提交製作…|Submitting production…
正在更新製作…|Refreshing production…
正在準備 Google 登入…|Preparing Google sign-in…
正在申請 GPU|Requesting GPU
正在確認上一筆提交…|Checking the previous submission…
正在確認原提交…|Checking the original submission…
正在確認執行條件…|Checking execution requirements…
正在要求停止任務…|Requesting task stop…
正在讀取你的平台…|Loading your platforms…
正在讀取帳號與任務…|Loading accounts and tasks…
正在讀取平台管理…|Loading platform administration…
正在載入較早的任務…|Loading earlier tasks…
正在連接「|Connecting “
正方形 1:1|Square 1:1
此功能只適用可辨識真人臉部的寫實素材|This feature requires realistic inputs with an identifiable human face
此功能尚未提供 AutoIP 執行契約|No AutoIP execution contract is available for this feature
此功能尚未提供 AutoIP 執行方式|No AutoIP execution method is available for this feature
此功能必須保留角色與素材綁定|This feature must preserve character and input bindings
此功能目前不支援|This feature is currently unsupported
此工作流不支援目前的負向描述|This workflow does not support the current negative prompt
此工具尚未開放生成|Generation is not enabled for this tool yet
此工具需要操作員權限|This tool requires operator access
此帳號沒有素材權限|This account does not have access to the inputs
此帳號目前可用|This account has\x20
此帳號目前尚未就緒。|This account is not ready yet.
此平台功能準備中|This platform's feature is being prepared
此平台功能準備中，你不需要填配方|This platform's feature is being prepared; you do not need to enter a recipe
此平台尚缺相同聲音節點與權重載入環境|This platform lacks the matching voice nodes and weight-loading environment
此平台已停用|This platform is disabled
此方式不支援目前的參考素材|This method does not support the current reference inputs
此方式需要首幀，不能只提供尾幀|This method requires a first frame; a last frame alone is insufficient
此配方尚無驗證成果，請先手動選用平台|This recipe has no verified outputs yet; select the platform manually first
此雲端配方不支援目前的參考素材|This cloud recipe does not support the current reference inputs
此雲端配方無法保留目前設定|This cloud recipe cannot preserve the current settings
步驟|Step\x20
每一步分別檢查預估用量；平台門檻並非硬性扣款上限。整個製作可能包含多次計費。|Each step checks its estimated usage separately. Platform thresholds are not hard spending limits. The full production may incur multiple charges.
每個自訂製作最多 8 步。|Each custom production allows at most 8 steps.
每步執行上限|Per-step execution limits
每步最長分鐘|Maximum minutes per step
每階段 CU 上限|CU limit per session
沒有符合餘額與使用狀態的 Colab 帳號|No Colab account meets the balance and usage requirements
沿用一般預設|Use general default
測試只確認帳號與餘額，不會生成或配置 GPU。關閉使用不影響已接受的任務。|Testing checks only the account and balance; it does not generate or allocate a GPU. Disabling usage does not affect accepted tasks.
準備素材|Preparing inputs
準備雲端環境|Preparing cloud environment
無圖內模型載入器；自訂節點的內部依賴仍需另外確認。|No in-graph model loader; internal dependencies of custom nodes still need separate verification.
無執行證據，原請求已結案|No execution evidence; original request closed
無執行證據，已結案|No execution evidence; closed
無效的任務或帳號識別碼|Invalid task or account ID
無效的參考檔案|Invalid reference file
無法讀取選取的參考檔案|Could not read the selected reference file
特定功能例外|Feature exceptions
現有 Wan 首尾格圖輸出動畫 WebP；目前託管影片成果契約要求可探測的影片容器，尚未轉接。|The existing Wan first-and-last-frame graph outputs animated WebP; the hosted video contract requires a probeable video container. No adapter is available yet.
生圖／圖片編輯|Image generation / editing
生成內容|Generation type
生成完成|Generation completed
生成秒數|Generation duration
生成設定或參考素材不符合這個模式；請檢查秒數、素材種類及描述中的參考編號|Generation settings or reference inputs do not match this mode. Check duration, input types and reference numbers in the description
生成設定格式不正確|Invalid generation settings format
生成請求已記錄，請在下方查看任務狀態。|Generation request recorded. Check the task status below.
生成運算安排|Generation compute placement
用自己的 Google 帳號執行生圖、影片與語音，分別管理 Ultra 與 Pro 的點數。|Generate images, videos and speech with your Google accounts, managing Ultra and Pro credits separately.
畫面風格|Visual style
畫風設定互相衝突|Style settings conflict
目前不可執行|Currently unavailable
目前不符合此方式的執行條件|This method's execution requirements are not currently met
目前公開 API 已停用此工具，且現有圖輸出動畫 WebP；不能將它標成已支援的 MP4 影片配方。|This tool is disabled in the public API and its graph outputs animated WebP; it cannot be marked as a supported MP4 recipe.
沒有權限|You do not have permission.
目前帳號沒有這項操作權限。|Your account does not have permission for this operation.
目前沒有可用容量|No capacity is currently available
目前沒有可用帳號|No account is currently available
目前沒有可用的多步製作方式。|No multi-step production recipes are available.
目前沿用負載安排；儲存順序後改依你的排序。|Currently using load-based placement; saving an order switches to your preferred order.
目前無法用所選方式執行；請查看支援條件或調整設定。|The selected method cannot run now. Check support requirements or adjust settings.
目前無法確認可用容量|Available capacity cannot be confirmed
目前無法確認執行條件|Execution requirements cannot be confirmed
目前無法確認用量|Usage cannot be confirmed
目前無法讀取設定，請稍後重新開啟。|Settings could not be loaded. Reopen later.
目前的尺寸或比例不在此工作流支援範圍|The current size or aspect ratio is outside this workflow's supported range
目前的模型或採樣選項無法套用此工作流|The current model or sampling options cannot be used with this workflow
直式 3:4|Portrait 3:4
直式 9:16|Portrait 9:16
相同原因連續失敗，等待修正後重新驗證|Repeated failures with the same reason; fix the issue and revalidate
確認 GPU 申請結果|Checking GPU allocation outcome
確認並重試原請求|Confirm and retry original request
確認中|Checking
確認原提交|Confirm original submission
確認啟動結果|Checking launch outcome
確認移除|Confirm removal
確認配置中|Checking allocation
移除後需重新輸入金鑰。|Removing this connection requires entering the key again.
移除此步驟|Remove this step
移除連線|Remove connection
種子設定不符合此工作流|The seed setting is incompatible with this workflow
第一份成果|first output
等待前一步|Waiting for previous step
等待啟動|Waiting to start
等待執行|Waiting to run
等待安排|Awaiting placement
等待確認|Awaiting confirmation
等待確認 GPU 已釋放|Waiting to confirm GPU release
等待處理|Needs attention
節點：|Nodes:\x20
約 15.1 秒|About 15.1 s
約 5.2 秒|About 5.2 s
約 9.4 秒|About 9.4 s
素材已變更，請重新固定版本|Inputs changed; pin the version again
繼續|Continue
缺少模型：|Missing models:\x20
缺少生成設定|Missing generation settings
缺少節點：|Missing nodes:\x20
聲音庫與角色人格授權、語音生成後處理仍由原本的服務流程管理；沒有已審查的遠端節點契約。|Voice library and character persona permissions, and speech postprocessing, remain managed by the original service workflow. No reviewed remote node contract is available.
聲音描述|Voice description
聲音擁有權與模型載入流程尚未建立託管契約，不能自動傳送聲音資料。|Voice ownership and model loading have no hosted contract yet; voice data cannot be sent automatically.
自動安排|Automatic placement
自動安排順序|Automatic placement order
自動選擇可用帳號|Automatically select an available account
自訂多步流程|Custom multi-step workflow
舊設定最後修改|Legacy settings last modified
舊連線尚未確認 Google 身分，請先在 Google 確認執行階段已結束。|The legacy connection has no confirmed Google identity; confirm the runtime has ended in Google first.
舊金鑰等待安全遷移，無須重新輸入|The legacy key is awaiting secure migration; no need to enter it again
舊金鑰等待安全遷移，無須重新輸入。|The legacy key is awaiting secure migration; no need to enter it again.
處理中|Processing
製作|Production
製作中|In production
製作已建立，執行情況顯示於下方。|Production created. Execution status appears below.
製作方式|Production recipe
製作方式目前無法讀取，請稍後再試。|Production recipes could not be loaded. Try again later.
製作狀態已更新。|Production status updated.
製作紀錄|Production history
製作紀錄暫時無法更新，已保留目前狀態。|Production history could not be refreshed. The current status has been kept.
要說的話|Speech text
角色專用功能與尚未支援的表單控制不會出現在此選單。|Character-specific features and unsupported form controls are excluded from this menu.
角色描述不符合此工作流|The character description is incompatible with this workflow
訂閱方案：未知。使用自己的 Google 帳號；有訂閱也不保證 GPU 可分配。|Subscription: unknown. Use your own Google account; a subscription does not guarantee GPU availability.
訂閱與 CU 說明|Subscription and CU guide
設定已更新，請重新整理後再試。|Settings changed. Refresh and try again.
設定格式不正確；金鑰請勿包含空白或換行。|Invalid settings format. Keys must not contain whitespace or line breaks.
設計合成聲音|Design a synthetic voice
設計聲音 → 影片對嘴|Voice design → Video lip sync
語音|Speech
語音製作|Speech generation
說明|Details
請先使用 Google 登入|Sign in with Google first
請先儲存新金鑰。|Save the new key first.
請先儲存金鑰|Save a key first
請先同意遠端語音上傳|Allow remote voice upload first
請先安裝 Colab 選用環境並設定 WEB_COMFYUI_COLAB_PYTHON。|Install the optional Colab environment and configure WEB_COMFYUI_COLAB_PYTHON first.
請先安裝 ffmpeg／ffprobe，才能驗證生成的影音成果|Install ffmpeg/ffprobe to verify generated audio and video outputs
請先提供「|First provide “
請先更新這筆任務；不會自動改用另一個服務。|Refresh this task first; it will not switch to another service automatically.
請先登入 Google|Sign in to Google first
請先確認上一筆提交|Confirm the previous submission first
請先確認上一筆提交。|Confirm the previous submission first.
請先確認上一筆提交，再建立新的製作。|Confirm the previous submission before creating a new production.
請先確認所選方式可執行。|Confirm the selected method can run first.
請先通過測試連線|Pass the connection test first
請先連接可用帳號|Connect an available account first
請先連接帳號並確認點數餘額足夠；點數上限不能高於目前餘額|Connect an account and confirm sufficient credits first; the credit limit cannot exceed the current balance
請先連接這個 Google 帳號。|Connect this Google account first.
請先選擇動漫場景|Select an anime scene first
請先選擇角色造型|Select a character outfit first
請完成必要輸入|Complete the required inputs
請檢查參考素材的數量與位置|Check the number and positions of reference inputs
請檢查執行上限的數字範圍。|Check the numeric ranges of execution limits.
請檢查執行時間。|Check the execution time.
請檢查描述內容及長度|Check the description and its length
請登入原本綁定的 Google 帳號；其他帳號請新增一份連線設定。|Sign in to the originally bound Google account. Add a separate connection for other accounts.
請確認上游成果類型|Confirm the upstream output type
請確認右方順序，再儲存預設。|Confirm the order on the right, then save the default.
請確認平台就緒狀態；待查任務請使用原任務查詢。|Check platform readiness; use the original task lookup for unconfirmed jobs.
請稍候 30 秒再測試。|Wait 30 seconds before testing again.
請設定有效的執行期限|Set a valid execution deadline
請貼上完整金鑰。|Paste the full key.
請貼上完整金鑰，勿包含空白或換行。|Paste the full key without whitespace or line breaks.
請選擇兩位角色的參考圖|Select reference images for both characters
請選擇功能|Choose a feature
請選擇動漫或寫實畫風|Select an anime or realistic style
請選擇可用的執行方式|Choose an available execution method
請選擇可用的執行方式。|Choose an available execution method.
請選擇支援的畫風|Choose a supported style
請選擇核准的校準素材|Choose approved calibration inputs
請選擇素材來源|Choose an input source
請重新連接 Google 帳號以確認身分，再開始生成|Reconnect the Google account to confirm its identity before generating
請重新開啟生成表單。|Reopen the generation form.
費用 1 是結構占位值，不是報價；儲存前必須輸入自己的單次估計值。|The cost of 1 is a structural placeholder, not a quote. Enter your own per-run estimate before saving.
貼上 Google 顯示的授權碼|Paste the authorization code shown by Google
身份／畫風尚未校準|Identity / style not calibrated
身份／畫風已校準|Identity / style calibrated
較早的任務暫時無法載入，請再試一次。|Earlier tasks could not be loaded. Try again.
返回單步創作|Back to single-step creation
送出中…|Submitting…
送出時會驗證圖片內容與擁有權，並依當時報價重新檢查點數上限。|Submission verifies image content and ownership, then rechecks the credit limit against the current quote.
送出結果尚未確認；請查詢原任務，勿改用其他平台重送。|Submission outcome is unconfirmed. Check the original task; do not resubmit on another platform.
這些連線只供你的帳號使用；雲端費用由各平台向你收取。|These connections are for your account only; each platform bills you for cloud usage.
這個帳號已有執行中或待回收的任務，請先完成或釋放 GPU|This account has a running job or one awaiting cleanup. Finish it or release the GPU first
這個帳號已有工作階段；請先關閉並等候釋放|This account already has a session. Close it and wait for release first
這名角色尚未提供自己的聲音|This character has not provided their own voice yet
這是聲音資產管理功能，不是可提交的生成圖。|This is voice asset management, not a submittable generation graph.
連接或新增 Google 帳號|Connect or add a Google account
連接自己的帳號，再選擇要使用的平台。|Connect your own accounts, then choose the platforms to use.
連線已移除。|Connection removed.
連線未完成|Connection incomplete
連線檢查完成；請查看平台狀態。|Connection check complete. Review the platform status.
連線檢查尚未開放|Connection testing is not available yet
運算任務|Compute tasks
選取一段影片；秒數是本次生成請求，新增片段會因銜接裁切而較短。|Select a video. The duration is for this generation request; the added segment will be shorter due to transition trimming.
選擇參考檔案|Choose reference files
選擇素材|Choose input
選擇自己的檔案|Choose your own file
配方預估用量超過此平台的費用門檻|The recipe's estimated usage exceeds this platform's cost threshold
重新使用 Google 登入|Sign in with Google again
重新連接|Reconnect
重新驗證尚未開放；請先確認修正版與原任務狀態。|Revalidation is not available yet. Confirm the fix version and original task status first.
重試回應待確認，請更新紀錄。|Retry response is unconfirmed. Refresh history.
重試失敗步驟|Retry failed step
重試平台|Retry platform
金鑰已儲存，請測試連線|Key saved; test the connection
金鑰已儲存，請測試連線。|Key saved; test the connection.
金鑰已儲存；此平台功能準備中，你不需要填配方|Key saved; this platform's feature is being prepared. You do not need to enter a recipe
金鑰更新|Key updated
金鑰無效，請更換|Invalid key; replace it
金鑰類型：|Key type:\x20
開啟 Colab|Open Colab
開啟 Google 授權頁面|Open Google authorization page
開啟工作階段|Open session
開始製作|Start production
閒置倒數|Idle countdown:\x20
閒置時間與 CU 上限|Idle timeout and CU limit
閒置逾時（10–60 分鐘）|Idle timeout (10–60 minutes)
閒置逾時（分鐘）|Idle timeout (minutes)
關閉中|Closing
關閉工作階段|Close session
關閉後，新任務預設改為|After disabling, the new task default becomes\x20
雲端執行中|Running in the cloud
需先確認此帳號模型與正確單位報價|Confirm this account's models and quote in the correct units first
需確認素材權限與本次語音上傳同意|Confirm input permissions and consent for this voice upload
需要 InsightFace 模型目錄與多角度身分處理；不能只用一般 prompt 映射替代。|Requires an InsightFace model directory and multi-angle identity handling; generic prompt mapping is insufficient.
需要伺服器綁定的透明角色與核准場景版位；尚未提供完整的版位／遮罩語意映射。|Requires a server-bound transparent character and approved scene layout; complete layout/mask mapping is not available yet.
需要私有角色 LoRA／InstantID 身分檔案、觸發詞與生成後身分檢查；不能僅搬移圖或上傳任意臉圖。|Requires private character LoRA/InstantID identity files, trigger words and post-generation identity checks; moving the graph or uploading an arbitrary face is insufficient.
音色未達門檻|Voice similarity below threshold
音色相似度|Voice similarity\x20
預估用量超過設定上限|Estimated usage exceeds the configured limit
預計使用|Expected usage
預設安排|Default placement
顯示更多任務|Show more tasks
首尾幀模式需要 1–2 張圖片|First-and-last-frame mode requires 1–2 images
首尾幀生影片|First-and-last-frame to video
點數上限須為 5–2000；執行時間須為 5–180 分鐘|Credit limit must be 5–2000; execution time must be 5–180 minutes
點數以帳號餘額變化監測，可能含其他執行階段的用量；這是停止門檻，並非 Google 的硬性扣款上限。環境準備也會使用點數。|Credits are monitored through account balance changes and may include other runtimes. This is a stop threshold, not a hard Google spending limit. Setup also uses credits.
點數停止門檻|Credit stop threshold
點數及時間上限必須是數字|Credit and time limits must be numeric
（原價）；離峰|(regular price); off-peak\x20
（手動）|(manual)
（未連線）|(not connected)
（配置|(allocated\x20
（類型待確認）|(type unconfirmed)
，未達|, below\x20
；來源：|; source:\x20
；各工作另列。|; each job is listed separately.
；提交時會再次檢查可用條件。|; availability will be checked again on submission.
；本次可更改。|; you can change it for this request.
；離峰折扣可能適用，非保證|; off-peak discounts may apply, but are not guaranteed
？失敗歷史保留，每案三次上限不重設。|? Failure history is kept; the three-attempt limit per case is not reset.
相同圖|Same graph
相同圖（替代模型）|Same graph (substitute model)
替代模型|Substitute model
聲音執行環境尚未支援|The voice execution environment is not supported yet
GPU：|GPU:\x20
使用中|In use
A100 明確未獲配；至少五分鐘後只重試一次，不更換 GPU|A100 was explicitly not allocated; retry only once after at least five minutes, without changing the GPU
Colab 連線未完成，請重新整理狀態；既有任務會保留。|Colab connection is incomplete. Refresh status; existing tasks will be kept.
GPU 明確未獲配；已停止申請|GPU was explicitly not allocated; allocation requests stopped
SCAIL 原權重；影片 loader 改上傳型，須先收藏模型|Original SCAIL weights; video loader changed to upload mode. Save the models to your account first
下載影音成果需要本機安裝 ffmpeg／ffprobe|Downloading audio and video outputs requires local ffmpeg/ffprobe
不可清除或改綁已配置的 runtime|An allocated runtime cannot be cleared or rebound
不支援的帳號操作|Unsupported account operation
不支援的平台|Unsupported platform
不支援：尚無 VoxCPM 聲音執行契約|Unsupported: no VoxCPM voice execution contract
仍在確認未回應的 GPU 申請，尚未宣告釋放|Still checking the unresponsive GPU allocation request; release has not been confirmed
任務已要求停止|Task stop requested
任務缺少固定的執行器版本，請重新建立|The task has no pinned runner version. Create a new task
使用權必須是布林值|Access must be a boolean
使用狀態必須是布林值|Usage status must be a boolean
停止監測程式驗證失敗|Stop monitor verification failed
共用環境未提供 Castle 聲音節點；須另建 Build|The shared environment has no Castle voice nodes; create a separate Build
原 BreezyVoice 權重移入自己的執行器；需擁有者同意|Original BreezyVoice weights moved to your own runner; owner consent required
原 SCAIL 圖綁定帳號素材；模型與節點版本待確認|Original SCAIL graph bound to account inputs; model and node versions unconfirmed
原 VoxCPM2／LoRA 與 speaker gate 移入自己的執行器|Original VoxCPM2/LoRA and speaker gate moved to your own runner
原請求不可重用|The original request cannot be reused
原請求已結案或不可重用；請建立新請求|The original request is closed or cannot be reused. Create a new request
可上傳私人模型；缺相同聲音節點與專屬權重綁定契約|Private models can be uploaded; matching voice nodes and dedicated weight bindings are missing
同工作流|Same workflow
同工作流＋替換|Same workflow with substitutions
執行器未成功啟動，正在釋放 GPU|The runner did not start successfully; releasing GPU
完成，工作階段保留|Completed; session retained
尚未確認|Unconfirmed
工作階段關聯遺失；請檢查原請求|Session association lost; check the original request
已要求停止並釋放 GPU|Stop and GPU release requested
已要求停止；正在確認 GPU 釋放|Stop requested; checking GPU release
已達時間上限，正在釋放 GPU|Time limit reached; releasing GPU
已達點數停止門檻，正在釋放 GPU|Credit stop threshold reached; releasing GPU
平台自有模型，近似；採樣、尺寸與音色由服務決定|Approximate provider model; sampling, size and voice are determined by the service
影音檢查失敗或超時|Audio/video inspection failed or timed out
成果內容與清單不符|Output content does not match the manifest
成果尚未通過下載驗證，會在時間上限內重新取得|Output has not passed download verification; it will be retrieved again within the time limit
成果已驗證，正在釋放 GPU|Output verified; releasing GPU
成果格式無效|Invalid output format
成果檔案未通過驗證|Output file verification failed
成果清單、格式或內容驗證失敗，停止重試並釋放 GPU|Output manifest, format or content verification failed; retries stopped and GPU is being released
成果清單無效|Invalid output manifest
成果清單身分不符|Output manifest identity mismatch
成果種類與請求不符|Output type does not match the request
成果路徑無效|Invalid output path
成果驗證資料無效|Invalid output verification data
我的 AutoIP|My AutoIP
找不到原請求|Original request not found
找不到這個任務|Task not found
找不到這個成果|Output not found
操作識別碼不正確|Invalid operation ID
暫時無法確認原請求狀態|The original request status cannot be confirmed temporarily
正在確認已送出的啟動指令|Checking the launch command already sent
每位使用者最多建立 10 個帳號設定|Each user can create at most 10 account configurations
無法確認雲端停止期限，正在釋放 GPU|Cloud stop deadline is unconfirmed; releasing GPU
無法確認點數，正在停止 GPU|Credit balance is unconfirmed; stopping GPU
相同圖、權重與參數；不同 GPU 結果仍需校準|Same graph, weights and parameters; results on different GPUs still require calibration
私人權重可上傳收藏；BreezyVoice 執行節點尚未確認|Private weights can be uploaded and saved; BreezyVoice execution nodes are unconfirmed
素材傳輸失敗，正在確認 GPU 釋放|Input transfer failed; checking GPU release
素材傳輸未完成，稍後重試同一區塊|Input transfer incomplete; the same block will be retried later
舊連線仍有待回收的 GPU，且尚無已驗證身分；請先在 Google 確認執行階段已結束|The legacy connection has a GPU awaiting cleanup and no verified identity. Confirm the runtime has ended in Google first
設定已更新，請重新整理|Settings changed; refresh
請填寫 1–64 字的帳號名稱|Enter an account name of 1–64 characters
請求欄位不正確；只能管理自己的連線|Invalid request fields; you can manage only your own connections
請由管理員確認既有 AutoIP 帳號綁定|Ask an administrator to confirm the existing AutoIP account binding
請稍候再測試連線|Wait before testing the connection again
近似配方|Approximate recipe
這個平台不使用 API 金鑰|This platform does not use API keys
這個平台不接受 API 金鑰|This platform does not accept API keys
連線暫時中斷；保留任務識別碼，正在確認狀態|Connection interrupted; keeping the task ID and checking status
連線結果未確認；保留原配置 ID 查回，不重送|Connection outcome is unconfirmed; looking up the original allocation ID without resubmitting
遠端環境缺少必要元件，尚未開始生成|The remote environment is missing required components; generation has not started
雲端停止期限未確認|Cloud stop deadline unconfirmed
雲端執行器已停止，正在釋放 GPU|Cloud runner stopped; releasing GPU
雲端執行環境尚未回應，正在確認同一台 GPU 的停止監測|The cloud runtime has not responded; checking the stop monitor on the same GPU
雲端生成未完成；保留紀錄並釋放 GPU|Cloud generation incomplete; keeping the record and releasing GPU
請查看表單內的運算任務|Check the compute tasks in the form
保留 H3 的畫面、環境聲與配樂描述，改以 AutoIP 影片配方執行。|Preserving H3 scene, ambient sound and music descriptions; using the AutoIP video recipe.
尚未設定對應模組|Module not configured
工具目前尚未就緒|This tool is not ready
必要元件尚未安裝完整|Required components are not fully installed
必要模型尚未安裝完整|Required models are not fully installed
必要模型與元件尚未安裝完整|Required models and components are not fully installed
這項功能只開放給指定操作人|This feature is available only to designated operators
工作階段關閉中或帳號不符|The session is closing or belongs to a different account
工作階段關閉中，請等候釋放|The session is closing. Wait until it has been released
已開啟工作階段的帳號與估價不符|The open session belongs to a different account than the estimate
找不到已驗證的模型目錄，無法開啟雲端工作階段；請通知管理員。|The verified model catalogue is missing, so the cloud session cannot open. Contact an administrator.
沒有已登入且 CU 足以涵蓋估價的 Colab 帳號|No signed-in Colab account has enough CU to cover the estimate
請先確認 Google 帳號身分|Confirm the Google account identity first
這個帳號仍有待回收的工作階段|This account still has a session waiting to be released
閒置時間須為 10–60 分鐘，CU 上限須為正數；工作階段最長六小時|Idle time must be 10–60 minutes and the CU limit must be positive; a session lasts at most six hours
`;
  const map = Object.fromEntries(pairs.trim().split('\n').map(line => {const i=line.indexOf('|');return [line.slice(0,i),line.slice(i+1)];}));
  // These server notices have finite supported inputs. Register every exact
  // output; unknown server/user prose still follows the existing matcher.
  const variants=(groups,zh,en,suffix='',ending='')=>{for(const keys of groups)for(let mask=1;mask<(1<<keys.length);mask++){
    const controls=keys.filter((_,index)=>mask&(1<<index)).join(', ');map[zh+controls+suffix]=en+controls+ending;
  }};
  variants([['steps','cfg','batchSize','useDopsd'],['steps','guidance','denoise'],['acceleration']],
    '改用 AutoIP 服務配方；已轉換本機預設控制：','Using the AutoIP service recipe; converted local default controls: ',
    '。自訂控制與尺寸不會自動捨棄。','. Custom controls and dimensions are preserved.');
  variants([['negative','batchSize','useDopsd','cfg','steps','guidance','denoise','quality → 124 frames'],['negative','batchSize','useDopsd','cfg','acceleration','quality → 124 frames']],
    '改用 PRISM / P-H3 的固定推論配方；本機預設選項已轉換：','Using the fixed PRISM / P-H3 inference recipe; converted local default options: ');
  for(const size of ['1024x1024','1024x768','768x1024','960x540','540x960'])map['Qwen 畫面設定已換算為相同的 '+size+' 像素；執行模型改為 AutoIP 服務配方。']='Qwen canvas settings were converted to the same '+size+' pixels; using the AutoIP service recipe.';
  for(let seconds=2;seconds<=15;seconds++)for(const resolution of ['480p','768p','2k'])for(const aspect of ['16:9','9:16'])map[`已明確選用 AutoIP 輸出：${seconds} 秒、${resolution}、${aspect}；取代本機幀數與畫布設定。`]=`Explicit AutoIP output: ${seconds} s, ${resolution}, ${aspect}; replaces local frame count and canvas settings.`;
  for(const key of ['steps','cfg','batchSize','useDopsd','denoise'])map[`P-H3 無法保留 ${key}；請使用相容的配方設定。`]=`P-H3 cannot preserve ${key}; use compatible recipe settings.`;
  // Compose exact dictionary entries for dynamic UI labels. The existing i18n
  // layer still owns matching, DOM/attribute translation and language switching.
  const composed = new Map(Object.entries(map));
  // Suffixes in a template have different spacing and case from standalone headings.
  const fragments = new Map([['來源',' source'],['檔案',' file'],['成果類型',' output type']]);
  const fragment = part => {
    const core=part.trim();
    if(!core)return part;
    const translated=fragments.get(core)??composed.get(core)??core;
    return part.replace(core,/^\s/.test(part)&&/^\s/.test(translated)?translated.trimStart():translated);
  };
  const english = value => {
    const text=String(value??'');
    return window.WebComfyI18n?.toEnglish(text)??fragment(text);
  };
  const register = (zh,en) => {
    const core=zh.trim(),translated=en.trim();
    if(!Object.hasOwn(map,core)&&composed.get(core)!==translated){composed.set(core,translated);window.WebComfyI18n?.register({[core]:translated});}
    return zh;
  };
  const phrase = (parts,...values) => register(
    parts.reduce((text,part,index)=>text+part+(index<values.length?values[index]:''),''),
    parts.reduce((text,part,index)=>text+fragment(part)+(index<values.length?english(values[index]):''),''));
  phrase.join=(values,separator)=>register(values.join(separator),values.map(english).join(separator));
  phrase.date=(date,options)=>register(date.toLocaleString('zh-TW',options),date.toLocaleString('en-US',options));
  window.WebComfyEnglishPhrase=phrase;
  window.WebComfyEnglish = Object.freeze(map);
  if (window.WebComfyI18n) window.WebComfyI18n.register(map);
})();
