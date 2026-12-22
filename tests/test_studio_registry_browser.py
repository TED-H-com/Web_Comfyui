"""Recover the first studio visit after a partial ComfyUI outage."""
import pytest

from test_compute_browser import compute_page as compute_page


@pytest.mark.parametrize('test_server', ['local_registry_unavailable'], indirect=True)
@pytest.mark.parametrize('language,width,badge,retry', [
    ('zh-Hant', 390, '創作工具暫時無法載入', '重新檢查'),
    ('en', 1440, 'Creation tools unavailable', 'Check again'),
])
def test_studio_recovers_without_reloading_and_never_submits_during_outage(
    compute_page, test_server, language, width, badge, retry,
):
    page, errors = compute_page
    (test_server.root / 'object-info-available').unlink(missing_ok=True)
    page.set_viewport_size({'width': width, 'height': 900})
    page.evaluate('(language) => localStorage.setItem("webcomfy.language", language)', language)
    base, _, _ = test_server
    path = base + '/#/studio/text2img'
    features_url = base + '/api/features'
    workspace = page.locator('#workspace')
    service = page.locator('#servicePill')
    with page.expect_response(lambda r: r.url == features_url) as tools, \
            page.expect_response(lambda r: r.url.startswith(base + '/api/queue?') and r.ok):
        page.goto(path)
    assert tools.value.status == 502
    from playwright.sync_api import expect

    expect(service).to_have_text(badge, timeout=3000)
    action = workspace.get_by_role('button', name=retry, exact=True)
    expect(action).to_be_visible()
    expect(workspace.get_by_role('status')).to_contain_text('ComfyUI')
    assert not (test_server.root / 'received-prompt').exists()
    assert workspace.locator('form.gen-form').count() == 0

    with page.expect_response(lambda r: r.url == features_url) as still_down:
        action.click()
    assert still_down.value.status == 502
    expect(action).to_be_enabled()
    expect(service).to_have_text(badge)

    # Restore only node metadata. No weights or GPU: unavailable models stay unavailable.
    (test_server.root / 'object-info-available').touch()
    with page.expect_response(lambda r: r.url == features_url) as restored:
        action.click()
    assert restored.value.ok
    zimage = next(f for f in restored.value.json()['features'] if f['id'] == 'text2img')
    assert zimage['ready'] is False
    assert 'ae.safetensors' in zimage['missingModels']
    expect(workspace.locator('form.gen-form')).to_be_visible()
    expect(service).not_to_have_text(badge)
    expect(action).to_have_count(0)
    assert page.url == path
    assert not (test_server.root / 'received-prompt').exists()
    assert errors == []
