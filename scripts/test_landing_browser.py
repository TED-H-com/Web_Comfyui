"""Verify the project homepage, nested demo and legacy entry links in a browser."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import threading
from urllib.parse import urlsplit

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_docs import build


def assert_mobile_install_handoff(page, tmp_path):
    # Simulate both clipboard availability and browser denial without an OS clipboard.
    page.evaluate("""() => {
      Object.defineProperty(navigator, 'clipboard', {value: {writeText: async value => {
        if (window.rejectCopy) throw new Error('Clipboard unavailable');
        window.copiedCommands = value;
      }}});
    }""")
    step = page.locator('#install')
    source = step.get_by_role('heading', name='2. Get the WebUI source: ZIP or Git')
    assert source.is_visible()
    assert step.get_by_role('link', name='Download main source ZIP').get_attribute('href').endswith('/refs/heads/main.zip')
    assert step.get_by_text('No Git clone is needed.', exact=False).is_visible()
    assert step.get_by_text('~/projects', exact=False).is_visible()
    git_commands = step.locator('#git-commands').text_content().splitlines()
    assert git_commands[0].startswith('git clone ')
    assert git_commands[1] == 'cd Web_Comfyui'
    shared = step.locator('#install-commands')
    button = step.get_by_role('button', name='Copy commands', exact=True)
    button.click()
    commands = shared.text_content()
    assert page.evaluate('window.copiedCommands') == commands
    assert 'git clone' not in commands and 'cd Web_Comfyui' not in commands

    # Run just the actual copied config guard in isolated scratch storage.
    sandbox = tmp_path / 'config'
    sandbox.mkdir()
    template = sandbox / '.env.example'
    template.write_text('COMFY_HOME=/synthetic/new\n')
    env = sandbox / '.env'
    guard = commands[commands.index('if ['):]
    for guide in ('README.md', 'README.zh-TW.md', 'docs/installation.md'):
        assert guard in (ROOT / guide).read_text()
    subprocess.run(['sh', '-ec', guard], cwd=sandbox, check=True)
    assert env.read_bytes() == template.read_bytes()
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    env.write_text('COMFY_HOME=/synthetic/existing\n')
    original = env.read_bytes()
    subprocess.run(['sh', '-ec', guard], cwd=sandbox, check=True)
    assert env.read_bytes() == original

    page.select_option('#languageSelect', 'zh-Hant')
    page.evaluate('window.rejectCopy = true')
    step.get_by_role('button', name='複製指令', exact=True).click()
    page.get_by_role('status').get_by_text('無法自動複製，請選取上方指令手動複製。', exact=True).wait_for()
    assert shared.is_visible()
    assert shared.text_content() == commands
    page.select_option('#languageSelect', 'en')


def test_project_homepage_and_demo_entry(tmp_path):
    playwright = pytest.importorskip('playwright.sync_api')
    output = tmp_path / 'Web_Comfyui'
    build(ROOT, output)
    served = []
    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_GET(self):
            served.append(urlsplit(self.path).path)
            super().do_GET()
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(tmp_path)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{server.server_port}/Web_Comfyui/'
    try:
        with playwright.sync_playwright() as driver:
            executable = shutil.which('chromium') or driver.chromium.executable_path
            if not Path(executable).is_file(): pytest.skip('Chromium unavailable')
            with driver.chromium.launch(executable_path=executable, args=['--no-sandbox', '--disable-dev-shm-usage']) as browser:
                for width in (390, 768, 1440):
                    with browser.new_context(viewport={'width': width, 'height': 900}) as context:
                        page = context.new_page(); errors = []; requests = []
                        page.on('pageerror', lambda error, *, errors=errors: errors.append(str(error)))
                        page.on('console', lambda message, *, errors=errors: errors.append(message.text) if message.type == 'error' else None)
                        page.on('request', lambda request, *, requests=requests: requests.append(request.url))
                        page.goto(base); page.wait_for_selector('h1')
                        assert page.evaluate('innerWidth') == width
                        assert not page.locator('#workspace').count(), 'Homepage must introduce the project'
                        assert not any(url.endswith('/app.js') or '/app-guide.json' in url for url in requests)
                        assert page.evaluate('document.documentElement.scrollWidth') <= width + 1
                        assert '尚未驗證：WSL2' in page.locator('#release').inner_text()
                        assert '僅管理員' in page.locator('#release').inner_text()
                        page.select_option('#languageSelect', 'en')
                        page.wait_for_timeout(80)
                        assert page.locator('html').get_attribute('lang') == 'en'
                        assert 'Not yet verified: WSL2' in page.locator('#release').inner_text()
                        assert 'admins only' in page.locator('#release').inner_text()
                        assert page.get_by_role('link', name='Tool guide index', exact=True).get_attribute('href').endswith('#/about')
                        if width == 390:
                            assert_mobile_install_handoff(page, tmp_path)
                        assert page.evaluate('document.documentElement.scrollWidth') <= width + 1
                        referral = page.locator('a[href*="ref=TEDH2FND"]').first
                        assert 'utm_campaign=TEDH2FND' in referral.get_attribute('href')
                        assert 'sponsored' in referral.get_attribute('rel')
                        assert page.locator('img[src$="autoip-referral.svg"]').count()
                        qr = page.locator('img[src$="autoip-referral.svg"]')
                        qr.scroll_into_view_if_needed()
                        for _ in range(100):
                            if qr.evaluate('(image) => image.complete && image.naturalWidth > 0'): break
                            page.wait_for_timeout(20)
                        assert qr.evaluate('(image) => image.complete && image.naturalWidth > 0'), 'Referral QR renders'
                        running = page.locator('a[href="https://www.runninghub.ai?inviteCode=qqgzxufp"]').first
                        assert 'qqgzxufp' in page.content()
                        assert 'sponsored' in running.get_attribute('rel')
                        rh = page.locator('img[src$="runninghub-referral.svg"]')
                        rh.scroll_into_view_if_needed()
                        for _ in range(100):
                            if rh.evaluate('(image) => image.complete && image.naturalWidth > 0'): break
                            page.wait_for_timeout(20)
                        assert rh.evaluate('(image) => image.complete && image.naturalWidth > 0'), 'RunningHub QR renders'
                        assert page.evaluate('document.documentElement.scrollWidth') <= width + 1
                        page.locator('a[href^="./demo/"]').first.click()
                        page.wait_for_selector('form[data-demo-id="text2img"]')
                        assert urlsplit(page.url).path == '/Web_Comfyui/demo/'
                        assert page.locator('html').get_attribute('lang') == 'en'
                        assert 'Not a live service' in page.locator('#docsBanner').inner_text()
                        banner_links = page.locator('#docsBanner a[target="_blank"]')
                        assert banner_links.count() >= 2
                        for index in range(banner_links.count()):
                            assert 'sponsored' in banner_links.nth(index).get_attribute('rel')
                            assert banner_links.nth(index).get_attribute('target') == '_blank'
                        hrefs = [banner_links.nth(index).get_attribute('href') for index in range(banner_links.count())]
                        assert any('ref=TEDH2FND' in href for href in hrefs)
                        assert any('inviteCode=qqgzxufp' in href for href in hrefs)
                        assert page.locator('#hardwareSelect').count()
                        assert not any('/api/' in url or urlsplit(url).netloc != urlsplit(base).netloc for url in requests)
                        page.locator('#docsHelpButton').click()
                        page.wait_for_selector('[data-guide-index]')
                        assert page.locator('[data-guide-index] a').count() == 24
                        assert 'Not yet verified: WSL2' in page.locator('[data-release-notes]').inner_text()
                        assert 'admins only' in page.locator('[data-release-notes]').inner_text()
                        page.locator('.sheet-close').click()
                        page.select_option('#languageSelect', 'zh-Hant')
                        page.locator('#docsHelpButton').click()
                        page.wait_for_selector('[data-guide-index]')
                        assert '尚未驗證：WSL2' in page.locator('[data-release-notes]').inner_text()
                        assert '僅管理員' in page.locator('[data-release-notes]').inner_text()
                        assert page.evaluate('document.documentElement.scrollWidth') <= width + 1
                        assert not errors, errors
                with browser.new_context(viewport={'width': 390, 'height': 900}) as context:
                    page = context.new_page()
                    page.goto(base + '#/studio/text2img?guide=1')
                    page.wait_for_selector('.app-feature-guide')
                    assert urlsplit(page.url).path == '/Web_Comfyui/demo/'
        # A page that declares no icon makes the browser ask the host root for one.
        assert '/favicon.ico' not in served
    finally:
        server.shutdown(); server.server_close()
