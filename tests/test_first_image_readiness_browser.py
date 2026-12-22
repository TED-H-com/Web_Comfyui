"""Test localized prerequisites for a first local image using loopback ComfyUI."""
import pytest
from fixtures.local_first_image import write_fixture_asset, MODEL_OPTIONS
from test_compute_browser import compute_page as compute_page

@pytest.mark.parametrize("test_server", ["local_first_image"], indirect=True)
@pytest.mark.parametrize("language,width", [("zh-Hant",390),("en",1440)])
def test_local_requirements(compute_page, test_server, language, width):
    from playwright.sync_api import expect

    page, errors=compute_page
    base,_,_=test_server
    upstream=test_server.first_image_comfy
    page.set_viewport_size({'width':width,'height':900})
    page.add_init_script(f"localStorage.setItem('webcomfy.language', '{language}')")
    for stage in ('both','node','ready'):
        marker=upstream.root/'missing-latent-node'
        if stage=='both':
            marker.touch()
            (upstream.root/'models'/'ae.safetensors').unlink(missing_ok=True)
        if stage=='node': write_fixture_asset(upstream.root, MODEL_OPTIONS['VAELoader'][1])
        if stage=='ready': marker.unlink()
        with page.expect_response(lambda r:r.url==base+'/api/features') as response:
            page.goto(base+'/?probe='+stage+'#/studio/text2img')
        status=next(z for z in response.value.json()['features'] if z['id']=='text2img')
        form=page.locator('form.gen-form:has(.compute-placement)')
        form.locator('textarea[data-field-id=positive]').fill('Test illustration of a paper kite.')
        form.locator('select.compute-placement-select, .compute-placement select').first.select_option('local')
        missing = form.locator('.missing-box')
        if stage == 'both':
            expect(missing).to_contain_text('Missing models: ae.safetensors' if language == 'en' else '缺少模型：ae.safetensors')
        if stage != 'ready':
            expect(missing).to_contain_text('Missing nodes: EmptySD3LatentImage' if language == 'en' else '缺少節點：EmptySD3LatentImage')
            expect(form.locator('button[type=submit]')).to_be_disabled()
        else:
            expect(missing).to_have_count(0)
            expect(form.locator('button[type=submit]')).to_be_enabled()
        assert ('EmptySD3LatentImage' in status['missingNodes']) is (stage!='ready')
        assert ('ae.safetensors' in status['missingModels']) is (stage=='both')
        assert upstream.prompts==[]
        assert errors==[]
