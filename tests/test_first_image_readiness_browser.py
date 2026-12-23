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


@pytest.mark.parametrize("test_server", ["local_first_image"], indirect=True)
@pytest.mark.parametrize("language,width", [("zh-Hant",390),("en",1440)])
@pytest.mark.parametrize("remote_ready", [False,True])
def test_recheck_keeps_draft_and_updates_local_requirements(compute_page, test_server, language, width, remote_ready):
    from playwright.sync_api import expect

    page,errors=compute_page
    base,_,_=test_server
    upstream=test_server.first_image_comfy
    marker=upstream.root/'missing-latent-node'
    marker.touch()
    (upstream.root/'models'/'ae.safetensors').unlink(missing_ok=True)
    if remote_ready:
        def preview(route):
            data=route.fetch().json()
            for candidate in data['candidates']:
                if candidate['lane']=='colab': candidate.update(eligible=True,reasons=[])
            data['selected_lane']='colab'
            route.fulfill(json=data)
        page.route('**/api/compute/preview',preview)
    page.set_viewport_size({'width':width,'height':900})
    page.add_init_script(f"localStorage.setItem('webcomfy.language', '{language}')")
    page.goto(base+'/#/studio/text2img')
    form=page.locator('form.gen-form:has(.compute-placement)')
    positive=form.locator('textarea[data-field-id=positive]')
    prompt='A paper kite against a cloudy sky.'
    positive.fill(prompt)
    placement=form.locator('.compute-placement select').first
    placement.select_option('colab' if remote_ready else 'local')
    page.wait_for_function("""() => {
      const state=window.ComputePlacement.getState(document.querySelector('form.gen-form'));
      return state && !state.loading;
    }""")
    missing=form.locator('.missing-box')
    expect(missing).to_contain_text('ae.safetensors')
    expect(missing).to_contain_text('EmptySD3LatentImage')
    original=form.element_handle()
    # Include a picked file so an accidental form remount cannot restore only text.
    form.evaluate("""form => {
      const input=document.createElement('input');input.type='file';input.id='draft-file-probe';
      const transfer=new DataTransfer();transfer.items.add(new File(['synthetic'],'draft.txt',{type:'text/plain'}));
      input.files=transfer.files;form.append(input);
    }""")
    requests=[]
    page.on('request',lambda request:requests.append(request.url))
    refresh=form.locator('.compute-toolbar button').first
    for stage in ('model','ready'):
        if stage=='model': marker.unlink()
        else: write_fixture_asset(upstream.root,MODEL_OPTIONS['VAELoader'][1])
        positive.focus()
        positive.evaluate('(input) => input.setSelectionRange(2,9)')
        draft=form.evaluate("""form => [...form.querySelectorAll('input,textarea,select')].map(el=>[el.value,el.checked,[...(el.files||[])].map(f=>[f.name,f.size])])""")
        scroll=page.evaluate('({x:scrollX,y:scrollY,workspace:document.querySelector("#workspace").scrollTop})')
        requests.clear()
        with page.expect_response(lambda response:response.url==base+'/api/compute/preview'):
            # Activate the real button while keeping the draft field's keyboard focus.
            refresh.evaluate('(button) => button.click()')
        if stage=='model':
            expect(missing).to_contain_text('Missing models: ' if language=='en' else '缺少模型：')
            expect(missing).to_contain_text('ae.safetensors')
            expect(missing).not_to_contain_text('EmptySD3LatentImage')
        else:
            expect(missing).to_have_count(0)
        assert form.evaluate('(form, original) => form === original',original)
        assert form.evaluate("""form => [...form.querySelectorAll('input,textarea,select')].map(el=>[el.value,el.checked,[...(el.files||[])].map(f=>[f.name,f.size])])""")==draft
        expect(positive).to_have_value(prompt)
        expect(positive).to_be_focused()
        assert positive.evaluate('(input) => [input.selectionStart,input.selectionEnd]')==[2,9]
        assert page.evaluate('({x:scrollX,y:scrollY,workspace:document.querySelector("#workspace").scrollTop})')==scroll
        assert requests.count(base+'/api/features')<=1
        if remote_ready or stage=='ready': expect(form.locator('button[type=submit]')).to_be_enabled()
        else: expect(form.locator('button[type=submit]')).to_be_disabled()
        assert upstream.prompts==[]
        assert errors==[]
