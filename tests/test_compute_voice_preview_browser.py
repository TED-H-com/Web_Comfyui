"""Synthetic loopback browser snapshots for the Colab voice release boundary."""
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import shutil
import threading

import pytest

HTML = '<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n<link rel="stylesheet" href="/static/styles.css"><link rel="stylesheet" href="/static/compute-placement.css">\n<script src="/static/compute-placement.js"></script></head><body>\n<main style="max-width:880px;margin:24px auto;padding:16px;background:var(--panel)">\n<h1 style="font-size:var(--text-xl)">合成測試：共用生成表單</h1>\n<form id="generation"><label class="field">內容描述<textarea id="prompt">A synthetic blue paper kite.</textarea></label>\n<button id="generate" type="button" class="primary small" disabled>開始生成</button></form>\n<script>\nwindow.receipts=[];window.failures=[];window.availability=[];\nwindow.transport=async(path,options={})=>{\n const response=await fetch(path,{headers:{\'Content-Type\':\'application/json\'},...options});\n const body=await response.json();if(!response.ok||body.ok===false){const error=new Error(body.error?.message||\'HTTP failure\');error.errorCode=body.error?.code;error.submissionState=body.submission_state;throw error;}return body;\n};\nconst form=document.querySelector(\'#generation\');\nwindow.request=()=>({featureId:\'text-to-image\',settings:{positive:document.querySelector(\'#prompt\').value},\n files:{image:{name:\'synthetic.png\',size:3,type:\'image/png\',data:\'synthetic-private-pixels\'}}});\nwindow.mountCompute=()=>window.ComputePlacement.mount(form,{id:\'text-to-image\'},{api:window.transport,getRequest:window.request,\n onAvailability:value=>{window.availability.push(value);document.querySelector(\'#generate\').disabled=!value.eligible;}});\nwindow.submitCompute=()=>window.ComputePlacement.submit(form,window.request(),window.transport).then(value=>{window.receipts.push(value);return value;}).catch(error=>{window.failures.push(error.message);return null;});\ndocument.querySelector(\'#generate\').onclick=window.submitCompute;\n</script></main></body></html>'

@pytest.fixture
def compute_page(tmp_path):
    pw=pytest.importorskip('playwright.sync_api')
    chromium=shutil.which('chromium') or shutil.which('chromium-browser')
    if not chromium:pytest.skip('Chromium unavailable')
    static=Path(__file__).resolve().parents[1]/'webui/static'
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            if self.path=='/compute-fixture':data=HTML.encode();kind='text/html'
            else:
                name=self.path.removeprefix('/static/')
                if '/' in name or not name.endswith(('.js','.css')):self.send_error(404);return
                data=(static/name).read_bytes();kind='text/javascript' if name.endswith('.js') else 'text/css'
            self.send_response(200);self.send_header('Content-Type',kind);self.end_headers();self.wfile.write(data)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
    try:
        with pw.sync_playwright() as browser_api:
            browser=browser_api.chromium.launch(executable_path=chromium,downloads_path=str(tmp_path/'downloads'),args=['--no-sandbox','--disable-dev-shm-usage'])
            page=browser.new_page();errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto('http://127.0.0.1:'+str(server.server_port)+'/compute-fixture')
            yield page,errors
            browser.close()
    finally:server.shutdown();server.server_close();worker.join()


def fake_router(page):
    def respond(route):
        if route.request.url.endswith('/preferences'):route.fulfill(json={'default_placement':'local','feature_placements':{}})
        elif route.request.url.endswith('/jobs'):route.fulfill(json={'jobs':[]})
        else:route.fulfill(json={})
    page.route('**/api/compute/**',respond)


@pytest.mark.parametrize('language', ['zh-Hant', 'en'])
@pytest.mark.parametrize('role', ['admin', 'operator', 'user'])
@pytest.mark.parametrize('parity', [False, True])
def test_colab_voice_preview_badge_reason_and_disabled_choice(compute_page, language, role, parity):
    page, errors = compute_page
    fake_router(page)
    allowed = role == 'admin'
    row = {'lane': 'colab', 'eligible': allowed, 'preview': True, 'auto_eligible': False,
        'reasons': [] if allowed else ['preview_admin_only']}
    if parity: row.update(recipe_mode_label='相同圖', recipe_difference='')
    page.route('**/api/compute/preview', lambda route: route.fulfill(json={
        'selected_lane': 'local', 'candidates': [row, {'lane': 'local', 'eligible': True}]}))
    page.add_script_tag(url='/static/translations-en.js')
    page.add_script_tag(url='/static/i18n.js')
    page.add_script_tag(url='/static/compute-parity.js')
    page.evaluate('(language)=>{WebComfyI18n.setLanguage(language);window.mountCompute();}', language)
    page.wait_for_function('window.availability.some(value=>!value.loading)')
    page.locator('.compute-compatibility summary').click()
    lane = page.locator('[data-compute-lane="colab"]')
    badge = 'Preview mode' if language == 'en' else 'Preview / 試演模式'
    note = ('Preview mode: the Colab voice lane has not passed qualification yet. Admin only.'
        if language == 'en' else '試演模式：Colab 語音線路尚未通過驗證，僅限管理員試用。')
    page.wait_for_function('(badge)=>document.querySelector(".preview-badge")?.textContent===badge', arg=badge, timeout=1500)
    assert lane.locator('.preview-badge').inner_text() == badge
    assert note in lane.inner_text()
    assert page.locator('option[value="colab"]').is_disabled() is (not allowed)
    if not allowed:
        assert ('Preview mode is available to admins only' if language == 'en' else '試演模式僅限管理員使用') in lane.inner_text()
    assert page.locator('[data-compute-lane="local"] .preview-badge').count() == 0
    # Language changes and repeated previews retain the badge and its exact text.
    page.evaluate('WebComfyI18n.setLanguage("zh-Hant");WebComfyI18n.setLanguage("en")')
    page.wait_for_function('document.querySelector(".preview-badge")?.textContent==="Preview mode"')
    assert not errors


@pytest.mark.parametrize('role', ['admin', 'operator', 'user'])
def test_colab_panel_voice_preview_uses_server_flag(compute_page, role):
    page, errors = compute_page
    page.route('**/api/colab', lambda route: route.fulfill(json={'installed': True, 'accounts': [], 'jobs': [],
        'voice_lane': {'preview': True, 'eligible': role == 'admin', 'reasons': [] if role == 'admin' else ['preview_admin_only']}}))
    page.add_script_tag(url='/static/colab.js')
    page.evaluate('''() => {
      WebComfyColab.mount(document.body,{api:window.transport,openSheet:({content})=>document.body.append(content)});
    }''')
    page.get_by_role('button', name='開啟 Colab', exact=True).click()
    page.wait_for_selector('.colab-voice-preview .preview-badge', timeout=1500)
    assert page.locator('.colab-voice-preview .preview-badge').inner_text() == 'Preview / 試演模式'
    assert '試演模式：Colab 語音線路尚未通過驗證，僅限管理員試用。' in page.locator('.colab-voice-preview').inner_text()
    assert page.locator('option[value="tts"]').is_disabled() is (role != 'admin')
    assert not errors


@pytest.mark.parametrize('role', ['admin', 'operator', 'user'])
def test_feature_preference_colab_voice_preview_uses_capability_flag(compute_page, role):
    page, errors = compute_page
    page.add_script_tag(url='/static/compute-settings.js')
    page.evaluate('''role=>{
      const lane={preview:true,reasons:role==='admin'?[]:['preview_admin_only']};
      const snapshot={owner:'synthetic',preferences:{default_placement:'local',auto_order:['colab'],feature_placements:{'voice-speak':'colab'},revision:1},
        connections:[{provider:'colab',use_enabled:true,can_enable:true,status_message:'Synthetic'}]};
      const api=async path=>path==='/api/compute/connections'?snapshot:path==='/api/compute/capabilities'
        ?{features:[{id:'voice-speak',title:'Synthetic voice',providers:{colab:lane}},{id:'text2img',title:'Synthetic image',providers:{colab:{}}}]}
        :{session:{phase:'closed'}};
      ComputeSettings.open(document.querySelector('#generate'),{api,openSheet:({content,onOpen})=>{document.body.append(content);onOpen();}});
    }''', role)
    page.locator('.console-exceptions summary').click()
    choice = page.get_by_label('功能預設平台', exact=True)
    choice.wait_for()
    assert choice.locator('option[value="colab"]').is_disabled() is (role != 'admin')
    page.locator('.console-exceptions .preview-badge').first.wait_for(timeout=1500)
    assert page.locator('.console-exceptions .preview-badge').count() == 2
    assert page.locator('.console-exceptions .preview-badge').first.inner_text() == 'Preview / 試演模式'
    assert '試演模式：Colab 語音線路尚未通過驗證，僅限管理員試用。' in page.locator('.console-exceptions').inner_text()
    page.get_by_label('指定功能', exact=True).select_option('text2img')
    assert not choice.locator('option[value="colab"]').is_disabled()
    assert page.locator('.console-exceptions .preview-badge').count() == 1
    assert not errors


@pytest.mark.parametrize('eligible',[True,False])
def test_member_default_cannot_strand_voice_on_admin_preview(compute_page,eligible):
    from playwright.sync_api import expect
    page,errors=compute_page
    fake_router(page)
    page.route('**/api/compute/preferences',lambda route:route.fulfill(json={'default_placement':'colab','auto_order':['colab','local']}))
    requests=[]
    def preview(route):
        body=route.request.post_data_json;requests.append(body)
        route.fulfill(json={'selected_lane':'local' if eligible and body['placement']=='local' else None,'candidates':[
            {'lane':'colab','eligible':False,'preview':True,'reasons':['preview_admin_only']},
            {'lane':'local','eligible':eligible}]})
    page.route('**/api/compute/preview',preview)
    page.evaluate('mountCompute()')
    page.wait_for_function('window.availability.some(value=>!value.loading)')
    expect(page.get_by_label('執行位置',exact=True)).to_have_value('local' if eligible else '')
    assert page.locator('#generate').is_enabled() is eligible
    assert [request['placement'] for request in requests]==(['colab','local'] if eligible else ['colab'])
    assert errors==[]
