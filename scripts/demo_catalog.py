"""Bilingual forms with recorded GPU results, never browser-side model execution.

Recorded results require provenance-bound runs. Other features offer explicitly
labeled prepared interface examples whose media retains its true source.
"""
from __future__ import annotations

from copy import deepcopy

from scripts.recorded_demo_catalog import RECORDED_DEMOS
from scripts.prepared_demo_catalog import PREPARED_DEMOS

NOTE = '模擬展示：預先準備的插圖／文案，不會依輸入即時生成，也不是所列模型的實測或品質保證。'
NOTE_EN = 'Simulation: prepared illustrations or copy, not generated from your input and not a benchmark or quality claim for the listed models.'
NOTE_CASES = '預跑案例：選擇案例後按下生成，就會顯示該案例的實跑紀錄或預製示範；成果不會依輸入即時生成。'
NOTE_CASES_EN = 'Prerecorded cases: pick a case and press Generate to see its recorded run or prepared example. Results are not generated from your input.'
TITLE_CASES = '示範案例'
TITLE_CASES_EN = 'Demo cases'
PROMPT_CASES = '先選一個示範案例；表單會填入它實際使用的輸入。'
PROMPT_CASES_EN = 'Pick a demo case first; the form is filled with the inputs it really used.'
# Unverified tools retain editable examples of input text only. Verified runs
# override these fields with the exact executed settings and recorded outputs.
UNRECORDED_FEATURES = frozenset(('music-minimax3', 'music-yue2', 'index-tts25'))

CONTENT = {
    'text2img': ('高山茶屋的清晨', 'Morning at a mountain tea house',
        '高山湖畔的木造茶屋，清晨薄霧、暖金色陽光，前景一杯冒著熱氣的茶，電影感構圖。',
        'A timber tea house beside an alpine lake, morning mist, warm golden sunlight, a steaming tea cup in the foreground, cinematic composition.', 'image', 'tea'),
    'img2img': ('把場景改成海岸天文台', 'Imagine a coastal observatory',
        '把建築改成石造圓頂天文台，保留海岸與草地的自然氣氛，加入藍紫色暮光。',
        'Reimagine the building as a stone-domed observatory, keeping the natural coastal landscape and adding lavender twilight.', 'image', 'coast'),
    'anime-scene-card': ('角色與場景的素材卡', 'Character and scene references',
        '準備一位穿青綠外套的虛構探險家與海岸天文台場景，確認角色與場景素材後再製作場景卡。',
        'Prepare a fictional explorer in a teal jacket and a coastal observatory scene; review both references before building a scene card.', 'gallery', 'explorer'),
    'image-blend': ('保留人物原貌、更換背景', 'Keep the original person and replace the background',
        'person', 'person', 'image', None),
    'character-angles': ('虛構探險家的肖像', 'Portrait of a fictional explorer',
        '原創成年探險家，青綠外套、橘色圍巾，三分之二側面肖像，柔和海岸夕陽。',
        'An original adult explorer in a teal jacket and orange scarf, three-quarter portrait in soft coastal sunset light.', 'image', 'explorer'),
    'clipmode-character-photoshoot': ('海岸探險家寫真', 'Coastal explorer portrait session',
        '讓虛構角色穿青綠外套站在海岸，保留橘色圍巾、短髮與親切神情，溫暖傍晚光線。',
        'A fictional character in a teal jacket by the coast, with an orange scarf, short hair, a friendly expression, and warm evening light.', 'image', 'explorer'),
    'img2video': ('天文台鏡頭示意', 'Observatory camera preview',
        '從海岸天文台圖片開始，鏡頭緩慢推近，保持安靜的暮色氣氛。',
        'Begin with the coastal observatory image and slowly push the camera in, keeping the quiet twilight mood.', 'video', 'coast'),
    'first-last-frame': ('首尾構圖示意', 'Opening and closing composition preview',
        '首格為海岸天文台全景，尾格為稍近的構圖；示範從全景推向細節的鏡頭安排。',
        'Start with a wide observatory view and finish slightly closer; preview a camera move from the overall scene toward its details.', 'video', 'coast'),
    'dance': ('動作影片的預覽位置', 'Motion-video preview placement',
        '以虛構探險家作為角色參考，規劃輕鬆的舞步；本站只展示預先製作的角色鏡頭動畫。',
        'Use the fictional explorer as a character reference for relaxed dance steps; this site shows only a prepared camera animation of the portrait.', 'video', 'explorer'),
    'lipsync': ('對嘴工具的影片預覽', 'Lip-sync tool video preview',
        '台詞：今天的旅程從海邊開始。此示範只介紹人物影片與語音的操作位置，不合成口型或音訊。',
        'Line: Today our journey begins by the sea. This example shows the placement of portrait-video and speech controls; it does not synthesize lip movement or audio.', 'video', 'explorer'),
    'face-swap': ('人物結果的示意肖像', 'Illustrative portrait result',
        '使用原創虛構角色理解換人流程的結果檢視位置；本範例沒有替換任何真人臉部。',
        'Use an original fictional character to explore where a face-swap result would appear; this example does not replace any real person’s face.', 'image', 'explorer'),
    'video-loop': ('短片循環播放示意', 'Short-clip playback preview',
        '選擇海岸天文台短片，觀察重複播放的預覽位置；實際循環次數由本機工具處理。',
        'Choose the coastal observatory clip to explore the playback preview; the installed tool handles actual repeat counts.', 'video', 'coast'),
    'voice-speak': ('一段旅程旁白', 'A short journey narration',
        '今天的旅程從海邊開始。沿著石階走上天文台，等第一顆星慢慢出現。',
        'Today our journey begins by the sea. Follow the stone path to the observatory and wait for the first star to appear.', 'audio', None),
    'voice-batch': ('三頁簡報旁白', 'Three-slide narration draft',
        '第一頁：介紹海岸天文台。第二頁：說明觀景路線。第三頁：邀請觀眾留下自己的旅行計畫。',
        'Slide one: Introduce the coastal observatory. Slide two: Explain the viewing route. Slide three: Invite viewers to share their travel plans.', 'audio', None),
    'voice-clone': ('參考聲音操作示意', 'Reference-voice workflow example',
        '請先確認參考音訊的使用權與逐字稿。示範台詞：帶著好奇心出發，讓風景慢慢展開。',
        'First confirm permission to use the reference audio and verify its transcript. Example line: Set out with curiosity and let the landscape unfold.', 'audio', None),
    'voxcpm-tts': ('溫暖清楚的旁白稿', 'A warm, clear narration script',
        '用溫暖、清楚、稍慢的節奏朗讀：歡迎來到山湖茶屋，今天讓我們留一點時間給自己。',
        'Read warmly, clearly, and a little slowly: Welcome to the mountain tea house. Today, let us leave a little time for ourselves.', 'audio', None),
    'voice-library': ('聲音庫的逐字稿範例', 'Voice-library transcript example',
        '參考逐字稿：沿著海岸的小路散步，遠處的天文台亮起一盞燈。',
        'Reference transcript: We walk along the coastal path as a light comes on in the distant observatory.', 'audio', None),
    'post-generator': ('山湖茶屋的貼文草稿', 'Mountain tea house social post',
        '為山湖茶屋寫一則溫暖、簡短的旅行貼文，描述晨霧、茶香與放慢腳步的感受。',
        'Write a warm, brief travel post about a mountain tea house: morning mist, the aroma of tea, and slowing down.', 'text', 'tea'),
    'h3-text-video': ('海岸天文台的分鏡示意', 'Coastal observatory shot preview',
        '畫面：暮色中的海岸天文台，鏡頭緩慢推近。聲景：規劃輕柔海浪。配樂：規劃低調鋼琴；本站範例沒有音軌。',
        'Visual: Slowly push toward a coastal observatory at dusk. Soundscape plan: gentle waves. Music plan: understated piano. This prepared example has no audio track.', 'video', 'coast'),
    'h3-image-video': ('從參考圖開始規劃鏡頭', 'Plan a shot from a reference image',
        '以海岸天文台為首格，鏡頭緩慢接近石造圓頂；保持構圖與安靜的暮色。',
        'Use the coastal observatory as the opening frame and slowly approach its stone dome while preserving the quiet twilight composition.', 'video', 'coast'),
    'h3-reference-video': ('多參考角色鏡頭示意', 'Multiple-reference character shot preview',
        'Picture 1 定義虛構探險家的外觀，Picture 2 定義海岸場景；規劃平穩的角色介紹鏡頭。',
        'Picture 1 defines the fictional explorer and Picture 2 defines the coastal setting; plan a steady character-introduction shot.', 'video', 'explorer'),
    'qwen21-text2img': ('原創陶瓷機器人', 'Original ceramic robot',
        '原創奶油色陶瓷桌面機器人，青綠關節、暖黃色眼睛，手拿一片葉子，柔和產品攝影，無文字或商標。',
        'An original cream ceramic desk robot with teal joints and warm amber eyes, holding a leaf, soft product photography, no text or logos.', 'image', 'robot'),
    'qwen21-edit': ('把建築改成天文台', 'Reimagine a building as an observatory',
        '將 <image1> 的建築改成石造圓頂天文台，保留海岸地形，加入溫暖窗光與藍紫色天空。',
        'Reimagine the building in <image1> as a stone-domed observatory, preserving the coastline and adding warm window lights and a lavender sky.', 'image', 'coast'),
}

# Translations follow the three source-guide stages. The Chinese stages below
# are copied from the actual guide catalog passed by the caller.
STEPS_EN = {
    'text2img': ['Enter a scene and aspect ratio; defaults are 1088×1920, 8 steps, CFG 1.', 'Load Z-Image Turbo, the Qwen 3 4B lumina2 text encoder, and AE.', 'Sample with res_multistep / simple and save; DOPSD adds the white-backdrop LoRA only when selected.'],
    'img2img': ['Upload an image and enter an editing instruction.', 'Scale with FluxKontextImageScale, encode with AE, and supply ReferenceLatent.', 'Apply FluxGuidance, sample, decode, and save.'],
    'anime-scene-card': ['Choose an approved character outfit and scene from the character page.', 'Read the character alpha mask and invert it for compositing.', 'Composite with ImageCompositeMasked and save.'],
    'image-blend': ['Upload the original subject and a target background, then name the subject to keep.', 'SAM3 detects the subject and creates a binary mask; resize only the background to match the original.', 'Composite the original subject pixels over the background; no diffusion sampler redraws the face or clothing.'],
    'character-angles': ["Upload one clear, near-frontal photo of a real person's face, then enter the scene/angle description and the number of candidates (1–6).", 'Every candidate uses the original photo as <image1> plus one fixed view, in this order: left-facing three-quarter, right-facing three-quarter, frontal, left profile, right profile, frontal with the head slightly raised (camera just below eye level).', 'Each candidate is sampled at the 1024 resolution setting, decoded and saved on its own, with the seed increased by 1 per candidate; a generated image is never used as the reference for the next one.'],
    'clipmode-character-photoshoot': ['Choose a character, scene, aspect ratio, and seed on the character page.', 'The installed server binds identity references and models, using InstantID / ReActor or a configured character LoRA.', 'Generate locally, check identity and person consistency, and keep accepted results.'],
    'img2video': ['Upload an opening image and describe motion and aspect ratio.', 'Encode with CLIP Vision, create WanImageToVideo conditioning, and load LightX2V LoRA.', 'Defaults are 81 frames, 16 FPS, and 6 steps; decode and assemble MP4.'],
    'first-last-frame': ['The graph builder accepts an opening and closing frame.', 'Create video latents from both image conditions and LightX2V LoRA.', 'Sample and decode video frames.'],
    'dance': ['Provide a character reference and motion video for the exposed animate mode.', 'Track with SAM3 and construct SCAIL masks, references, and motion frames.', 'Sample with Wan SCAIL, LightX2V, and context windows; retain source motion-video audio.'],
    'lipsync': ['Provide a clearly visible face video and authorized speech audio.', 'Wav2Lip processes frames and audio in sequential or repetitive mode.', 'Assemble a 30 FPS MP4 with the driving audio.'],
    'face-swap': ['The graph builder takes a target video and a source-face image.', 'ReActor uses inswapper_128 with optional GFPGAN or CodeFormer restoration.', 'The configured graph exports animated WebP.'],
    'video-loop': ['Upload a clip and select repeats or ping-pong playback.', 'Read the original frame rate and frames.', 'Assemble repeated MP4 at the original speed without audio.'],
    'voice-speak': ['Select a configured character voice or an authorized library sample and transcript.', 'The installed voice configuration selects CastleBreezyVoiceTTS, BreezyVoice, or F5.', 'Generate segments locally, add pauses, merge, and optionally check transcription.'],
    'voice-batch': ['Prepare a long script or PPTX speaker notes.', 'Configure Custom English voice and batch helpers in the installed environment.', 'Use the administrator workflow to generate, check, and merge narration segments.'],
    'voice-clone': ['Choose authorized reference audio and verify its transcript.', 'Select the F5 language model or the configured BreezyVoice service.', 'Synthesize text segments in the installed environment and join the output.'],
    'voxcpm-tts': ['Configure the voice backend, LoRA profile, and reference audio.', 'Choose Voice Design, Reference, Ultimate, or local LoRA mode.', 'The installed worker synthesizes and performs configured speaker or ASR checks.'],
    'voice-library': ['Upload reference audio you have permission to use to the installed app.', 'Check its transcript and display name.', 'Select the sample in speech or lip-sync forms.'],
    'post-generator': ['Enter a topic and choose platform, tone, length, and backend.', 'The installed app uses configured Claude CLI or provider APIs.', 'Review and reuse the text yourself; the documentation site sends no provider requests.'],
    'h3-text-video': ['Write separate visual, soundscape, and music descriptions.', 'Choose canvas, supported frame count, and acceleration mode.', 'Stock defaults are 20 steps with res_multistep / simple; decode video and audio and save at 24 FPS.'],
    'h3-image-video': ['Write separate visual, soundscape, and music descriptions.', 'Choose canvas, supported frame count, and acceleration; provide an opening or closing frame.', 'Stock defaults are 20 steps with res_multistep / simple; decode video and audio and save at 24 FPS.'],
    'h3-reference-video': ['Write six prompt sections and match Picture, Video, and Audio tags to references.', 'Provide at least one reference, up to 9 images, 3 videos, and 3 audio clips.', 'Stock defaults are 20 steps with res_multistep / simple; decode video and audio and save at 24 FPS.'],
    'qwen21-text2img': ['Describe the image and quote any exact text.', 'ResolutionSelector sets the canvas and TextEncodeQwenImage21 encodes conditions.', 'Sample with euler / simple, default 25 steps and CFG 1, then decode to PNG.'],
    'qwen21-edit': ['Upload images in order and refer to <image1> through <image4>.', 'TextEncodeQwenImage21 builds image conditions and latents; QwenImage21Cache wraps the model.', 'Sample at the selected size, decode, and save; do not leave gaps between image slots.'],
}


CONTENT.update({'music-minimax3': ('MiniMax-Music3', 'MiniMax-Music3', '請在本機安裝後使用。', 'Install locally to use this model.', 'unavailable', None), 'music-yue2': ('YuE2', 'YuE2', '請在本機安裝後使用。', 'Install locally to use this model.', 'unavailable', None), 'index-tts25': ('IndexTTS 2.5', 'IndexTTS 2.5', '請在本機安裝後使用。', 'Install locally to use this model.', 'unavailable', None)})
STEPS_EN.update({'music-minimax3': ['Confirm models and nodes are installed; this page only documents source and starts no model.', 'Complete the local form, select the model explicitly and submit once.', 'Inspect your account’s job result and audio; incomplete jobs do not display an output.'], 'music-yue2': ['Confirm models and nodes are installed; this page only documents source and starts no model.', 'Complete the local form, select the model explicitly and submit once.', 'Inspect your account’s job result and audio; incomplete jobs do not display an output.'], 'index-tts25': ['Confirm models and nodes are installed; this page only documents source and starts no model.', 'Complete the local form, select the model explicitly and submit once.', 'Inspect your account’s job result and audio; incomplete jobs do not display an output.']})

def demos(app_catalog, case_features=None):
    """Return fresh examples for exactly the current app registry plus creation."""
    features = {row['id']: row for row in app_catalog['features']}
    guides = {row['id']: row for row in app_catalog['guides']}
    if set(features) != set(CONTENT) or set(guides) != set(CONTENT) or set(STEPS_EN) != set(CONTENT):
        raise ValueError('Demo content must match every app feature and source guide')
    if case_features is None:
        from pathlib import Path
        from scripts.demo_set import load_demo_set
        ds = load_demo_set(Path(__file__).resolve().parents[1])
        case_features = {c['feature_id'] for c in ds.get('cases', []) if c.get('display')}
    else:
        case_features = set(case_features)
    result = {}
    for feature_id, spec in CONTENT.items():
        title, title_en, prompt, prompt_en, kind, asset = spec
        output = {'kind': 'unavailable', 'images': [],
                  'reason': '這個工作流尚未完成可公開的實測，暫不展示成品。流程與模型說明仍可查看。',
                  'reason_en': 'This workflow has no publishable recorded run yet. No result is shown; its workflow and model guide remain available.'}
        note = '介面示範，不會依輸入即時生成；尚未實測的功能不展示替代成品。'
        note_en = 'Interface demonstration, not generated from your input. Untested workflows do not display substitute results.'
        result[feature_id] = {'id': feature_id, 'title': title, 'title_en': title_en,
            'prompt': prompt, 'prompt_en': prompt_en, 'steps': list(guides[feature_id]['steps']),
            'steps_en': list(STEPS_EN[feature_id]), 'output': output, 'note': note, 'note_en': note_en}
    result['character-create'] = {
        'id': 'character-create',
        'steps': ['確認範例名字與參考照片，或填入自己的角色資料。', '模擬建立角色，加入此分頁的角色列表與素材工作區。', '查看不同的預製換裝、肖像與影片案例，或回角色列表繼續操作。'],
        'steps_en': ['Review the example name and photo, or enter your own character details.', 'Simulate creation and add the character to this tab’s list and media workspace.', 'Explore distinct prerecorded outfit, portrait and video examples, or return to the character list.'],
    }
    for identifier, recorded in {**PREPARED_DEMOS, **RECORDED_DEMOS}.items():
        if identifier not in result:
            raise ValueError('Recorded example does not match an app feature')
        result[identifier].update(deepcopy(recorded))
    for identifier, row in result.items():
        if row['output']['kind'] == 'unavailable' and identifier in case_features:
            row['output'] = {'kind': 'demo-cases', 'images': []}
            row['evidence'] = {'kind': 'demo-cases'}
            row['note'] = NOTE_CASES
            row['note_en'] = NOTE_CASES_EN
            row['title'] = TITLE_CASES
            row['title_en'] = TITLE_CASES_EN
            row['prompt'] = PROMPT_CASES
            row['prompt_en'] = PROMPT_CASES_EN
    for identifier in UNRECORDED_FEATURES:
        if result[identifier]['output']['kind'] != 'unavailable':
            raise ValueError('Unrecorded model must not show substitute media')
        result[identifier]['evidence'] = {'kind':'not-recorded'}
    if any(row['output']['kind'] == 'unavailable' and identifier not in UNRECORDED_FEATURES for identifier,row in result.items()):
        raise ValueError('Every public tool needs a recorded result or an explicitly labeled prepared example')
    return result
