"""Verify an open task tray picks up a delayed result on the next history response."""

from io import BytesIO
from pathlib import Path
import shutil
import time

import pytest
from PIL import Image


def png_bytes(color):
    buffer = BytesIO()
    Image.new('RGB', (2, 2), color).save(buffer, format='PNG')
    return buffer.getvalue()


def test_open_task_tray_shows_result_when_history_catches_up(test_server):
    pw = pytest.importorskip('playwright.sync_api')
    chromium = shutil.which('chromium') or shutil.which('chromium-browser')
    if not chromium:
        pytest.skip('Chromium unavailable')

    base, _, cookie = test_server
    name, value = cookie.split('=', 1)
    completed = {'promptId': 'synthetic-completed', 'state': 'completed',
                 'feature': '合成結果測試', 'timestamp': time.time()}
    def history_image(prompt_id, filename):
        url = f'/api/view?filename={filename}&type=output&promptId={prompt_id}'
        return {'promptId': prompt_id, 'kind': 'image', 'type': 'output',
                'filename': filename, 'url': url, 'downloadUrl': url + '&dl=1'}

    matching = history_image(completed['promptId'], 'matching.png')
    decoy = history_image('synthetic-other', 'decoy.png')
    expected_image = png_bytes('green')
    output_dir = test_server.root / 'comfy' / 'output'
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / 'decoy.png').write_bytes(png_bytes('red'))
    items = [decoy]
    history_jobs = []
    waiting = {**completed, "state": "running"}

    with pw.sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=chromium, args=['--no-sandbox', '--disable-dev-shm-usage'],
        )
        try:
            context = browser.new_context(viewport={'width': 390, 'height': 900})
            context.add_cookies([{'name': name, 'value': value, 'url': base}])
            page = context.new_page()
            page.route('**/api/history?*', lambda route: route.fulfill(
                json={'images': items, 'jobs': history_jobs},
            ))
            # The queue still reports the same running job after history completes.
            page.route('**/api/queue?*', lambda route: route.fulfill(json={'jobs': [waiting]}))
            page.add_init_script("""
                window.EventSource = class extends EventTarget {
                    constructor(url) { super(); this.url = url; }
                    close() {}
                };
            """)
            page.goto(base + '/#/workflows')
            pw.expect(page.get_by_label('搜尋工作流', exact=True)).to_be_visible()
            # Trigger a single normal history refresh at a controlled time.
            page.evaluate('() => Promise.all([refreshQueue(), refreshHistory()])')
            page.locator('#statusPill').click()
            tray = page.locator('.task-sheet')
            title = tray.get_by_role('button', name='工具 · 合成結果測試')
            pw.expect(title).to_be_disabled()
            row = tray.locator(".consumer-task-row")
            pw.expect(row).to_have_attribute("data-terminal", "false")
            page.evaluate("""() => {
              startQueueEvents();
              queueEventSource.onmessage({data: JSON.stringify({
                type: "castle_preview", data: {prompt_id: "synthetic-completed",
                  url:"data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="}
              })});
            }""")
            pw.expect(row.locator("img")).to_have_count(1)
            scope = tray.locator(".task-scope button").first
            scope.focus()
            history_jobs.append(completed)
            page.evaluate('() => refreshHistory()')
            pw.expect(row).to_have_count(1)
            pw.expect(row).to_have_attribute("data-terminal", "true")
            pw.expect(row.locator("img")).to_have_count(0)
            pw.expect(row.locator("xpath=ancestor::section/h3")).to_have_text("最近 48 小時")
            pw.expect(scope).to_be_focused()
            pw.expect(title).to_be_disabled()

            (output_dir / matching['filename']).write_bytes(expected_image)
            items.append(matching)
            page.evaluate('() => refreshHistory()')
            pw.expect(title).to_be_enabled(timeout=1500)
            title.click()
            result = page.get_by_role('dialog', name='matching.png')
            preview = result.locator('.result-detail-preview img')
            pw.expect(preview).to_have_attribute('src', matching['url'])
            page.wait_for_function('(img) => img.complete && img.naturalWidth === 2',
                                   arg=preview.element_handle())
            with page.expect_download() as requested:
                result.get_by_role('link', name='下載', exact=True).click()
            download = requested.value
            assert download.suggested_filename == matching['filename']
            assert Path(download.path()).read_bytes() == expected_image
        finally:
            browser.close()
