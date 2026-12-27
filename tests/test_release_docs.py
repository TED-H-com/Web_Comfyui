"""Lock the bilingual release boundary and explicit integration configuration."""
from __future__ import annotations

import ast
from html.parser import HTMLParser
from pathlib import Path
import re

import pytest
from webui.config_env import public_name

ROOT = Path(__file__).resolve().parents[1]
# Explicit local paths, limits, process controls and internal authentication.
# NOVEL_SCENE_ART_WORKER_TOKEN is refused by the specialist worker, not an API key.
# Internal service tokens and their files do not enable an external provider.
# Adding any new environment read requires documentation or an explicit review here.
NON_SECRET_TUNING_ENV = {
    'WEB_COMFYUI_DATA_DIR', 'WEB_COMFYUI_TMP_DIR',
    'PYTEST_DISK_TMP_ROOT',  # developer test runner scratch root (scripts/dev)
    'CPU_SUITE_TIMEOUT_SECONDS',  # developer test runner partition timeout
    'WEB_COMFYUI_INDEXTTS_OFFLINE_SANDBOX',  # child-only launch marker; bwrap enforces the network namespace
    'CHAMPION', 'COMFYUI_BROWSER_URL', 'COMFYUI_INPUT_DIR',
    'COMFYUI_MODELS_DIR', 'COMFYUI_OUTPUT_DIR', 'COMFYUI_TEMP_DIR',
    'COMFYUI_URL', 'COMFY_HOME', 'FFMPEG_BIN',
    'H3JOB_COMFY', 'H3JOB_COMFY_INPUT', 'H3JOB_COMFY_URL',
    'H3JOB_DIR', 'H3JOB_FETCH', 'H3JOB_LOCAL_TEST',
    'H3JOB_TTS_LORA', 'LANG', 'PATH',
    'WEB_COMFYUI_AI_SISTER_ASSEMBLE_XFADE', 'WEB_COMFYUI_ANIME_SCENE_ROOT', 'WEB_COMFYUI_AUDIO_EXPORT_CACHE_DIR',
    'WEB_COMFYUI_AUDIO_EXPORT_CACHE_MAX_AGE_SECONDS', 'WEB_COMFYUI_AUDIO_EXPORT_CACHE_MAX_BYTES', 'WEB_COMFYUI_AUDIO_EXPORT_CACHE_MAX_FILES',
    'WEB_COMFYUI_AUDIO_EXPORT_MAX_ACTIVE_REQUESTS', 'WEB_COMFYUI_AUDIO_EXPORT_MAX_CONCURRENT', 'WEB_COMFYUI_AUDIO_EXPORT_MAX_DURATION_SECONDS',
    'WEB_COMFYUI_AUDIO_EXPORT_MAX_FILE_BYTES', 'WEB_COMFYUI_AUDIO_EXPORT_MAX_SOURCE_BYTES', 'WEB_COMFYUI_AUDIO_EXPORT_TEMP_MAX_AGE_SECONDS',
    'WEB_COMFYUI_AUDIO_EXPORT_TIMEOUT_SECONDS', 'WEB_COMFYUI_AUDIO_EXPORT_VIDEO_THREADS', 'WEB_COMFYUI_AUTOIP_INPUT_GEOMETRY_ROOT',
    'WEB_COMFYUI_BREEZY_PERSONA_CACHE_SECONDS', 'WEB_COMFYUI_CACHE_DIR', 'WEB_COMFYUI_CAMPPLUS_ONNX',
    'WEB_COMFYUI_CHARACTER_ASSET_ROOTS', 'WEB_COMFYUI_CHARACTER_DIR', 'WEB_COMFYUI_CHARACTER_PERSONA_REFS_ROOT',
    'WEB_COMFYUI_CHARACTER_PORTRAIT_ROOT', 'WEB_COMFYUI_CHARACTER_PUBLIC_ROOT', 'WEB_COMFYUI_CHARACTER_RIGHTS_DB',
    'WEB_COMFYUI_CHECKPOINT_REEXEC', 'WEB_COMFYUI_CLIPMODE_PHOTOSHOOT_GENERATION_TIMEOUT_SECONDS', 'WEB_COMFYUI_CLIPMODE_PHOTOSHOOT_INSIGHTFACE_ROOT',
    'WEB_COMFYUI_CLIPMODE_PHOTOSHOOT_MAX_UTIL', 'WEB_COMFYUI_CLIPMODE_PHOTOSHOOT_MIN_FREE_MB', 'WEB_COMFYUI_CLIPMODE_PHOTOSHOOT_QUALITY_PYTHON',
    'WEB_COMFYUI_CLIPMODE_PHOTOSHOOT_QUEUE_INTERVAL', 'WEB_COMFYUI_CLIPMODE_PHOTOSHOOT_STATE_ROOT', 'WEB_COMFYUI_CLIPMODE_PHOTOSHOOT_TIMEOUT_SECONDS',
    'WEB_COMFYUI_COLAB_DB_NESTING', 'WEB_COMFYUI_COLAB_ROOT', 'WEB_COMFYUI_COMFY_ADMISSION_LOCK',
    'WEB_COMFYUI_COMFY_AUTH_PATH', 'WEB_COMFYUI_COMFY_MODELS_DIR', 'WEB_COMFYUI_COMFY_SESSION_MAX_RECORDS',
    'WEB_COMFYUI_COMFY_SESSION_STORE_PATH', 'WEB_COMFYUI_COMFY_USERS_PATH', 'WEB_COMFYUI_COMPUTE_RECEIPT_COLLECTOR',
    'WEB_COMFYUI_CRAWL_DIR', 'WEB_COMFYUI_CRAWL_OWNER', 'WEB_COMFYUI_CRAWL_VIDEO_MAX_ITEMS',
    'WEB_COMFYUI_CRAWL_VIDEO_ROOT', 'WEB_COMFYUI_CUSTOM_ENGLISH_LORA', 'WEB_COMFYUI_CUSTOM_ENGLISH_REFERENCE_AUDIO',
    'WEB_COMFYUI_CUSTOM_ENGLISH_REFERENCE_TEXT', 'WEB_COMFYUI_CUSTOM_ENGLISH_ULTRACLEAN_LORA', 'WEB_COMFYUI_DANCE_LIBRARY_CACHE',
    'WEB_COMFYUI_DANCE_LIBRARY_CACHE_MAX_AGE_SECONDS', 'WEB_COMFYUI_DANCE_LIBRARY_CACHE_MAX_BYTES', 'WEB_COMFYUI_DANCE_LIBRARY_CACHE_MAX_FILES',
    'WEB_COMFYUI_DANCE_LIBRARY_CATALOG', 'WEB_COMFYUI_DANCE_LIBRARY_FFMPEG_TIMEOUT_SECONDS', 'WEB_COMFYUI_DANCE_LIBRARY_MAX_CONCURRENT',
    'WEB_COMFYUI_DANCE_LIBRARY_PREPARE_WAIT_SECONDS', 'WEB_COMFYUI_DANCE_TEMPLATE_ROOT', 'WEB_COMFYUI_GOOGLE_TOKEN_PATH',
    'WEB_COMFYUI_GPU_LOCK_PATH', 'WEB_COMFYUI_GPU_MAX_UTIL', 'WEB_COMFYUI_GPU_MIN_FREE_MB',
    'WEB_COMFYUI_GPU_QUEUE_INTERVAL', 'WEB_COMFYUI_GPU_QUEUE_PYTHON', 'WEB_COMFYUI_GPU_QUEUE_SCRIPT',
    'WEB_COMFYUI_GUARDED_JOB_DIR', 'WEB_COMFYUI_GUARDED_MAX_UTIL', 'WEB_COMFYUI_GUARDED_MIN_FREE_MB',
    'WEB_COMFYUI_GUARDED_QUEUE_INTERVAL', 'WEB_COMFYUI_GUARD_CER', 'WEB_COMFYUI_GUARD_HELD',
    'WEB_COMFYUI_GUARD_MAX_LEN_RATIO', 'WEB_COMFYUI_GUARD_MIN_LEN_RATIO', 'WEB_COMFYUI_GUARD_REP',
    'WEB_COMFYUI_GUARD_TRIES', 'WEB_COMFYUI_GUARD_WHISPER_MODEL', 'WEB_COMFYUI_H3_COMFY_DIR',
    'WEB_COMFYUI_H3_WEB_STATE_ROOT', 'WEB_COMFYUI_H3_WEB_TIMEOUT_SECONDS', 'WEB_COMFYUI_HIDDEN_PATH',
    'WEB_COMFYUI_HOST', 'WEB_COMFYUI_LEGACY_WEB_HOSTS', 'WEB_COMFYUI_LOCAL_JOB_DONE_TTL',
    'WEB_COMFYUI_MEDIA_CATALOG', 'WEB_COMFYUI_NOVEL_SCENE_ART_MODE', 'WEB_COMFYUI_NOVEL_SCENE_ART_WORKER_ID',
    'WEB_COMFYUI_ORCH_ADOPT_ALLOWED_ROOTS', 'WEB_COMFYUI_ORCH_ARTIFACT_ROOT', 'WEB_COMFYUI_ORCH_CACHE_ROOT',
    'WEB_COMFYUI_ORCH_DATA_ROOT', 'WEB_COMFYUI_ORCH_DB', 'WEB_COMFYUI_ORCH_LOCK',
    'WEB_COMFYUI_ORCH_PAUSE_PATH', 'WEB_COMFYUI_ORCH_PYTHON', 'WEB_COMFYUI_ORCH_RESOURCE_RESERVATIONS',
    'WEB_COMFYUI_ORCH_WORKER_INTERVAL', 'WEB_COMFYUI_ORCH_WORK_ROOT', 'WEB_COMFYUI_PARITY_CACHE',
    'WEB_COMFYUI_PICTURE_ROOT', 'WEB_COMFYUI_PORT', 'WEB_COMFYUI_PRODUCTION_STATE_DB',
    'WEB_COMFYUI_PROJECT_DAG_ADMIN', 'WEB_COMFYUI_PROVENANCE_KEY_PATH', 'WEB_COMFYUI_PROVIDER_CREDENTIAL_ROOT',
    'WEB_COMFYUI_PROVIDER_DATABASE_PATH', 'WEB_COMFYUI_REEL5_SOURCE_ROOT', 'WEB_COMFYUI_REEL_BREEZYVOICE_CACHE_ROOT',
    'WEB_COMFYUI_REEL_NATIVE_PYTHON', 'WEB_COMFYUI_REEL_QC_PY', 'WEB_COMFYUI_REEL_QC_SCRIPT',
    'WEB_COMFYUI_REEL_RUNTIME_ARCHIVE_ROOT', 'WEB_COMFYUI_REEL_SYNC_ON_COMPLETE', 'WEB_COMFYUI_REEL_SYNC_STATE',
    'WEB_COMFYUI_REEL_WEB_AVATARS_ROOT', 'WEB_COMFYUI_REEL_WHISPER_CACHE_ROOT', 'WEB_COMFYUI_REFERENCE_CACHE',
    'WEB_COMFYUI_SERIES_CONTINUITY_DB', 'WEB_COMFYUI_TTS_NORMALIZER', 'WEB_COMFYUI_VOICE_BREATH_GROUP_MAX_CHARS',
    'WEB_COMFYUI_VOICE_BREATH_GROUP_MAX_COUNT', 'WEB_COMFYUI_VOICE_CHUNK_PAUSE_SECONDS', 'WEB_COMFYUI_VOICE_CLONE_MAX_CHARS',
    'WEB_COMFYUI_VOICE_DIR', 'WEB_COMFYUI_VOICE_EN_WORDS_PER_SECOND', 'WEB_COMFYUI_VOICE_LAB_PYTHON',
    'WEB_COMFYUI_VOICE_MAX_TTS_CHUNKS', 'WEB_COMFYUI_VOICE_SAMPLE_MAX_CHARS', 'WEB_COMFYUI_VOICE_SCRIPT_MAX_SECONDS',
    'WEB_COMFYUI_VOICE_SPEAK_MAX_CHARS', 'WEB_COMFYUI_VOICE_TTS_CHUNK_MAX_CHARS', 'WEB_COMFYUI_VOICE_TTS_CHUNK_MAX_WORDS',
    'WEB_COMFYUI_VOICE_TTS_CHUNK_MIN_CHARS', 'WEB_COMFYUI_VOICE_TTS_CHUNK_MIN_WORDS', 'WEB_COMFYUI_VOXCPM_MODEL_PATH',
    'WEB_COMFYUI_VOXCPM_PYTHON', 'WEB_COMFYUI_VOXCPM_ROOT', 'WEB_COMFYUI_VOXCPM_SPEAKER_ATTEMPTS',
    'WEB_COMFYUI_VOXCPM_SPEAKER_THRESHOLD', 'WEB_COMFYUI_WARDROBE_ALIASES', 'WEB_COMFYUI_WARDROBE_APPROVAL',
    'WEB_COMFYUI_WARDROBE_CACHE_SECONDS', 'WEB_COMFYUI_WARDROBE_ROOT', 'WEB_COMFYUI_WEB_PYTHON',
    'WEB_COMFYUI_YT_DLP', 'XDG_CACHE_HOME', 'XDG_DATA_HOME',
}
INTERNAL_AUTH_ENV = {
    'NOVEL_SCENE_ART_WORKER_TOKEN', 'NOVEL_SCENE_ART_WORKER_TOKEN_FILE', 'WEB_COMFYUI_ORCH_SERVICE_TOKEN',
    'WEB_COMFYUI_ORCH_SERVICE_TOKEN_PATH', 'WEB_COMFYUI_PRESENTER_VOICE_TOKEN', 'WEB_COMFYUI_PRESENTER_VOICE_TOKEN_PATH',
}
NON_SERVICE_ENV = NON_SECRET_TUNING_ENV | INTERNAL_AUTH_ENV


def environment_reads(source):
    tree = ast.parse(source)
    constants = {node.targets[0].id: node.value.value for node in ast.walk(tree)
                 if isinstance(node, ast.Assign) and len(node.targets) == 1
                 and isinstance(node.targets[0], ast.Name) and node.targets[0].id.isupper() and isinstance(node.value, ast.Constant)
                 and isinstance(node.value.value, str)}
    names = set()
    for node in ast.walk(tree):
        key = None
        if isinstance(node, ast.Call) and ast.unparse(node.func) in {'os.environ.get', 'os.getenv', '_lab_secret', '_absolute_setting'} and node.args:
            key = node.args[0]
        if isinstance(node, ast.Subscript) and ast.unparse(node.value) == 'os.environ' and isinstance(node.ctx, ast.Load):
            key = node.slice
        value = key.value if isinstance(key, ast.Constant) else constants.get(key.id) if isinstance(key, ast.Name) else None
        if isinstance(value, str): names.add(public_name(value))
    return names


def test_external_environment_reads_are_documented_empty_and_explained():
    lines = (ROOT / '.env.example').read_text().splitlines()
    settings = {match[1]: match[2] for line in lines if (match := re.fullmatch(r'(?:# )?([A-Z][A-Z0-9_]*)=(.*)', line))}
    # These defaults reject an active empty value; the template must leave them unset.
    for name in ('WEB_COMFYUI_AUTOIP_WEBHOOK_ACCOUNT_ID', 'WEB_COMFYUI_POST_OPENAI_MODEL', 'WEB_COMFYUI_POST_GEMINI_MODEL'):
        assert '# ' + name + '=' in lines and name + '=' not in lines, name
    reads = set()
    for path in [ROOT / 'run.py', *ROOT.glob('webui/**/*.py'), *ROOT.glob('scripts/**/*.py')]:
        if not path.name.startswith('test_'): reads.update(environment_reads(path.read_text()))
    assert not reads - NON_SERVICE_ENV - settings.keys(), sorted(reads - NON_SERVICE_ENV - settings.keys())
    for name in settings.keys() - NON_SERVICE_ENV:
        assert settings[name] == '', name
        position = next(i for i, line in enumerate(lines) if line in {name + '=', '# ' + name + '='})
        assert lines[position - 1].startswith('# ') and 'empty' in lines[position - 1], name
        for filename in ('README.md', 'README.zh-TW.md'):
            assert name in (ROOT / filename).read_text(), (filename, name)


@pytest.mark.parametrize('source', [
    'import os; os.getenv("NEW_EXTERNAL_API_KEY")',
    'import os; os.environ.get("NEW_EXTERNAL_API_KEY")',
    'import os; key = os.environ["NEW_EXTERNAL_API_KEY"]',
    'import os; KEY = "NEW_EXTERNAL_API_KEY"; os.environ.get(KEY)',
    '_lab_secret("NEW_EXTERNAL_API_KEY")',
])
def test_environment_read_detection(source):
    assert environment_reads(source) == {'NEW_EXTERNAL_API_KEY'}


@pytest.mark.parametrize(('filename', 'headings', 'verification'), [
    ('README.md', ['Features', 'Start locally', 'Verification status', 'Preview', 'Use the workflow library', 'External services and keys', 'Your configuration and data', 'Development', 'License'],
     'Verified on native Linux with the automated CPU test suite and browser tests. Not yet verified: WSL2, and end-to-end runs on a real GPU for this exact release. Treat both as unverified until a later release note says otherwise.'),
    ('README.zh-TW.md', ['功能', '本機快速開始', '驗證狀態', '試演模式', '使用工作庫', '外部服務與金鑰', '設定與資料', '開發', '授權'],
     '已驗證：原生 Linux 上的自動化 CPU 測試與瀏覽器測試。尚未驗證：WSL2，以及本版本在真實 GPU 上的完整執行。在後續版本說明更新之前，請將這兩項視為未驗證。'),
])
def test_readme_release_sections(filename, headings, verification):
    text = (ROOT / filename).read_text()
    assert re.findall(r'^## (.+)$', text, re.M) == headings
    assert verification in text
    for required in ('v1.1.1', 'https://github.com/TED-H-com/Web_Comfyui/releases',
                     'https://ted-h-com.github.io/Web_Comfyui/', 'https://ted-h-com.github.io/Web_Comfyui/demo/',
                     'Preview / 試演模式', '`Preview mode`', 'docs/development.md', 'make lint', 'make typecheck', 'make test', 'make check',
                     'run.py --check', 'requirements-webui.txt', 'NOTICE.md'):
        assert required in text, required
    assert ('admins only' if filename == 'README.md' else '僅管理員') in text
    assert ('never starts on its own' if filename == 'README.md' else '不會自行啟動') in text
    assert ('[Changelog](CHANGELOG.md)' if filename == 'README.md' else '[更新紀錄](CHANGELOG.md)') in text


def test_changelog_records_the_release_boundary():
    text = (ROOT / 'CHANGELOG.md').read_text()
    assert re.findall(r'^## \[(.+?)\]', text, re.M) == ['Unreleased', '1.1.1', '1.1.0', '1.0.0']
    for required in ('Preview / 試演模式', 'Not yet verified:', 'WSL2', '尚未驗證：WSL2', 'administrators only',
                     'has not been run on real Colab hardware', 'scripts/colab_runner_repin.py --apply',
                     'https://github.com/TED-H-com/Web_Comfyui/releases/tag/v1.1.1'):
        assert required in text, required


class ReleaseHTML(HTMLParser):
    def __init__(self):
        super().__init__(); self.messages = []; self.links = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if 'data-i18n-zh' in attrs: self.messages.append((attrs['data-i18n-zh'], attrs['data-i18n-en']))
        if tag == 'a': self.links.append(attrs.get('href', ''))


def test_site_release_notes_and_navigation_are_bilingual():
    landing = ReleaseHTML(); landing.feed((ROOT / 'webui/docs/landing.html').read_text())
    assert any('v1.1.1' in zh and 'v1.1.1' in en for zh, en in landing.messages)
    assert any('尚未驗證：WSL2' in zh and 'Not yet verified: WSL2' in en for zh, en in landing.messages)
    assert any('僅管理員' in zh and 'admins only' in en and 'Preview / 試演模式' in en for zh, en in landing.messages)
    assert './demo/' in landing.links and './demo/#/about' in landing.links
    adapter = (ROOT / 'webui/docs/docs.js').read_text()
    for required in ('v1.1.1', 'Not yet verified: WSL2', '尚未驗證：WSL2', 'Preview / 試演模式', 'admins only', "new URL('../', demoBase)", "new URL('./#/workflows', demoBase)"):
        assert required in adapter, required
