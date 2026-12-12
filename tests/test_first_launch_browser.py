"""Exercise the actual local setup and library UI with a synthetic ComfyUI API."""

import json
from pathlib import Path
import shutil

import pytest


@pytest.mark.parametrize(
    'test_server,width',
    [('first_launch_mobile', 390), ('first_launch_desktop', 1440)],
    indirect=['test_server'],
    ids=['mobile', 'desktop'],
)
def test_first_launch_sets_password_and_downloads_a_workflow(test_server, width):
    pw = pytest.importorskip('playwright.sync_api')
    binary = shutil.which('chromium') or shutil.which('chromium-browser')
    if not binary:
        pytest.skip('Chromium unavailable')

    base, _, _ = test_server
    password = 'synthetic-first-launch-password'
    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=binary, args=['--no-sandbox', '--disable-dev-shm-usage'],
        )
        try:
            page = browser.new_page(viewport={'width': width, 'height': 900})
            page.goto(base)
            pw.expect(page.get_by_role('heading', name='設定本機管理密碼')).to_be_visible()
            page.locator('#authPassword').fill(password)
            page.get_by_role('button', name='設定並進入').click()
            pw.expect(page.locator('#authGate')).to_be_hidden()

            if width == 1440:
                page.locator('#languageSelect').select_option('en')
                tab, search, availability, download_label = (
                    'Workflows', 'Search workflows', 'Availability', 'Download JSON',
                )
            else:
                tab, search, availability, download_label = (
                    '工作庫', '搜尋工作流', '收錄狀態', '下載 JSON',
                )
            page.get_by_role('button', name=tab, exact=True).click()
            pw.expect(page.get_by_label(search, exact=True)).to_be_visible()
            page.get_by_label(availability, exact=True).select_option('local')
            page.locator('.workflow-card').first.click()
            dialog = page.get_by_role('dialog')
            download = dialog.get_by_role('link', name=download_label, exact=True)
            with page.expect_download() as requested:
                download.click()
            file = requested.value
            assert file.suggested_filename.endswith('.json')
            assert isinstance(json.loads(Path(file.path()).read_bytes()), dict)

            # A fresh browser session must log in, not set a new password.
            fresh_page = browser.new_page(viewport={'width': width, 'height': 900})
            fresh_page.goto(base)
            pw.expect(fresh_page.get_by_role('heading', name='本機管理登入')).to_be_visible()
            fresh_page.locator('#authPassword').fill(password)
            fresh_page.get_by_role('button', name='登入', exact=True).click()
            pw.expect(fresh_page.locator('#authGate')).to_be_hidden()
        finally:
            browser.close()
