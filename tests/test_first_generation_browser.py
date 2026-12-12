"""Standalone text-to-image through the real WebUI with synthetic compute responses."""

from io import BytesIO
from pathlib import Path
import time

from PIL import Image

from test_compute_browser import compute_page, fake_router


def test_first_local_image_without_a_character_can_be_downloaded(compute_page, test_server):
    page, errors = compute_page
    page.set_viewport_size({'width': 390, 'height': 900})
    _, submissions, _, jobs, _, _ = fake_router(page)
    base, _, _ = test_server
    terminal = []
    images = []
    page.route('**/api/queue?*', lambda route: route.fulfill(json={'jobs': terminal}))
    page.route('**/api/history?*', lambda route: route.fulfill(
        json={'images': images, 'jobs': terminal},
    ))
    page.route('**/api/events', lambda route: None)

    page.goto(base + '/#/studio/text2img')
    page.wait_for_function('window.castleTimers && foregroundRefreshes.size === 0')
    form = page.locator('form.gen-form:has(.compute-placement)')
    prompt = 'One blue paper kite, synthetic onboarding test.'
    form.locator('textarea[data-field-id=positive]').fill(prompt)
    form.get_by_label('執行位置', exact=True).select_option('local')
    page.wait_for_function('window.ComputePlacement.getState(document.querySelector("form.gen-form")).eligible')
    with page.expect_response(lambda response:
            response.url == base + '/api/compute/jobs' and response.request.method == 'POST') as submitted:
        form.locator('button[type=submit]').click()
    receipt = submitted.value.json()
    assert len(submissions) == 1
    job_request = submissions[0]
    assert job_request['placement'] == 'local'
    assert job_request['request']['featureId'] == 'text2img'
    assert job_request['request']['settings']['positive'] == prompt
    assert job_request['request']['characterId'] == ''
    assert receipt['lane'] == 'local'
    prompt_id = receipt['downstream_id']

    output = BytesIO()
    Image.new('RGB', (2, 2), 'blue').save(output, 'PNG')
    expected = output.getvalue()
    folder = test_server.root / 'comfy' / 'output'
    folder.mkdir(parents=True, exist_ok=True)
    filename = 'synthetic-first-image.png'
    (folder / filename).write_bytes(expected)
    url = f'/api/view?filename={filename}&type=output&promptId={prompt_id}'
    images.append({'promptId': prompt_id, 'filename': filename, 'type': 'output',
                   'kind': 'image', 'url': url, 'downloadUrl': url + '&dl=1'})
    terminal.append({'promptId': prompt_id, 'state': 'completed',
                     'feature': '文生圖', 'timestamp': time.time()})
    jobs[job_request['request_id']]['state'] = 'completed'

    # Wait for the studio's existing history refresh, not a second submission.
    page.wait_for_function('(id) => historyItems.some(item => item.promptId === id)',
                           arg=prompt_id, timeout=15000)
    page.locator('#statusPill').click()
    row = page.locator('.task-sheet .consumer-task-row').filter(has_text='工具 · 文生圖')
    row.get_by_role('button', name='工具 · 文生圖').click()
    result = page.get_by_role('dialog', name=filename)
    preview = result.locator('.result-detail-preview img')
    assert preview.get_attribute('src') == url
    page.wait_for_function('(img) => img.complete && img.naturalWidth === 2',
                           arg=preview.element_handle())
    with page.expect_download() as requested:
        result.get_by_role('link', name='下載', exact=True).click()
    download = requested.value
    assert download.suggested_filename == filename
    assert Path(download.path()).read_bytes() == expected
    assert len(submissions) == 1
    assert errors == []
