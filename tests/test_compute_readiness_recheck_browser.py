"""Actual placement panel and app warning callbacks; synthetic in-memory status only."""
from pathlib import Path
import shutil

import pytest


@pytest.fixture
def readiness_page(tmp_path):
    pw=pytest.importorskip('playwright.sync_api')
    chromium=shutil.which('chromium') or shutil.which('chromium-browser')
    if not chromium: pytest.skip('Chromium unavailable')
    root=Path(__file__).resolve().parents[1]/'webui/static'
    source=(root/'app.js').read_text()
    mount=source[source.index('function mountComputeForm('):source.index('\nfunction renderFeaturePanel(')]
    missing=source[source.index('function renderMissing('):source.index('\nfunction renderGatedPanel(')]
    helpers=source[source.index('function featureReadyForContext('):source.index('\nfunction characterCapabilities(')]
    with pw.sync_playwright() as driver:
        browser=driver.chromium.launch(executable_path=chromium,downloads_path=str(tmp_path/'downloads'),
            args=['--no-sandbox','--disable-dev-shm-usage'])
        page=browser.new_page(viewport={'width':390,'height':900})
        errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
        page.route('**/*',lambda route:pytest.fail('Readiness callback must not use the network'))
        page.set_content('''<form class="gen-form"><textarea id="positive">A synthetic paper kite.</textarea>
          <input type="number" id="seed" value="42"><input type="checkbox" checked><input type="file" id="reference">
          <button type="submit">開始生成</button></form><div style="height:2000px"></div>''')
        page.add_script_tag(content='''
          window.feature={id:'text2img',ready:false,missingModels:['synthetic-model'],missingNodes:['SyntheticNode'],uploads:[]};
          window.latest={...feature};window.featureReads=0;window.remoteReady=false;window.readFailure=false;window.epoch=1;
          const form=document.querySelector('form');
          function h(tag,attrs={},children=[]) {
            const node=document.createElement(tag);
            for(const [key,value] of Object.entries(attrs)) {
              if(key==='dataset')Object.assign(node.dataset,value);
              else if(key==='text')node.textContent=value;
              else node.setAttribute(key,value);
            }
            node.append(...children);return node;
          }
          function activeCharacter(){return null;}
          function isOperator(){return false;}
          function isAdmin(){return false;}
          function collectSettings(){return {positive:document.querySelector('#positive').value};}
          function computeUploadMetadata(){return {};}
          function captureSessionContext(){return epoch;}
          function sessionContextIsCurrent(value){return value===epoch;}
          async function api(path,options={}) {
            if(path==='/api/compute/preferences')return {default_placement:'local'};
            if(path==='/api/compute/jobs')return {jobs:[]};
            if(path==='/api/compute/preview') {
              if(window.localPreview)return localPreview(JSON.parse(options.body));
              const lane=remoteReady?'colab':'local';
              return {selected_lane:remoteReady||latest.ready?lane:null,candidates:[
                {lane:'local',eligible:latest.ready},{lane:'colab',eligible:remoteReady}]};
            }
            if(path==='/api/features') {
              featureReads++;
              if(window.localFeatures)return localFeatures();
              if(readFailure)throw Error('Synthetic offline status');
              if(window.deferRead)return new Promise(resolve=>{window.finishRead=resolve;});
              return {features:[latest]};
            }
            throw Error('Unexpected request '+path);
          }
        ''')
        page.add_script_tag(content=helpers+'\n'+missing+'\n'+mount)
        page.add_script_tag(content=(root/'compute-placement.js').read_text())
        page.evaluate("form.append(renderMissing(feature));mountComputeForm(form,feature)")
        page.wait_for_function('!ComputePlacement.getState(form).loading')
        yield page,errors
        browser.close()


@pytest.mark.parametrize('remote_ready',[False,True])
def test_recheck_updates_local_warning_without_remount(readiness_page,remote_ready):
    from playwright.sync_api import expect
    page,errors=readiness_page
    form=page.locator('form.gen-form');original=form.element_handle()
    prompt=page.locator('#positive');prompt.fill('Keep this synthetic draft.')
    page.locator('#reference').set_input_files({'name':'synthetic.txt','mimeType':'text/plain','buffer':b'synthetic'})
    page.evaluate('(ready)=>{remoteReady=ready;}',remote_ready)
    page.get_by_label('執行位置',exact=True).select_option('colab' if remote_ready else 'local')
    page.wait_for_function('!ComputePlacement.getState(form).loading')
    prompt.focus();page.evaluate('scrollTo(0,100)')
    scroll=page.evaluate('scrollY')
    for ready in (False,True):
        page.evaluate('(ready)=>{latest={...latest,ready,missingNodes:[],missingModels:ready?[]:["synthetic-model"]};}',ready)
        page.get_by_role('button',name='更新可用狀態',exact=True).evaluate('(button)=>button.click()')
        page.wait_for_function('(reads)=>featureReads===reads',arg=2 if ready else 1,timeout=5000)
        if ready: expect(form.locator('.missing-box')).to_have_count(0)
        else:
            expect(form.locator('.missing-box')).to_contain_text('synthetic-model')
            expect(form.locator('.missing-box')).not_to_contain_text('SyntheticNode')
        assert form.evaluate('(node,original)=>node===original',original)
        expect(prompt).to_have_value('Keep this synthetic draft.')
        expect(prompt).to_be_focused()
        assert page.evaluate('scrollY')==scroll, ('local ready',ready)
        assert page.locator('#reference').evaluate('(input)=>input.files[0].name')=='synthetic.txt'
        expect(page.locator('#seed')).to_have_value('42')
        expect(form.locator('input[type=checkbox]')).to_be_checked()
        if ready or remote_ready: expect(form.locator('button[type=submit]')).to_be_enabled()
        else: expect(form.locator('button[type=submit]')).to_be_disabled()
    assert page.evaluate('featureReads')==2
    assert errors==[]


def test_recheck_sees_new_node_before_cached_preview_expires(readiness_page,monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock
    from playwright.sync_api import expect
    import server
    from compute_web import ComputeWeb

    page,errors=readiness_page
    nodes={'OtherNode':{}}
    monkeypatch.setattr(server,'_OBJECT_INFO_CACHE',None)
    monkeypatch.setattr(server,'_OBJECT_INFO_EXPIRES',0)
    monkeypatch.setattr(server,'_OBJECT_INFO_FLIGHT',None)
    monkeypatch.setattr(server,'FEATURES',[{'id':'text2img','studio':'image','title':'Image',
        'builder':'image','requiredNodes':['SyntheticNode']}])
    monkeypatch.setattr(server,'feature_fields_for_client',lambda *args:[])
    monkeypatch.setattr(server,'request_json',lambda path:dict(nodes))
    h=object.__new__(server.Handler);h.send_json=Mock()
    def features():
        h.api_features()
        return h.send_json.call_args.args[0]
    def preview(owner,request,placement,limits):
        ready=server.feature_status()[0]['ready']
        return {'selected_lane':'local' if ready else None,'candidates':[{'lane':'local','eligible':ready}]}
    web=object.__new__(ComputeWeb);web.s=server;web.owner='owner'
    web.router=SimpleNamespace(preview=preview)
    web.colab=SimpleNamespace(snapshot=lambda owner:{'accounts':[]})
    web._colab_plan=Mock(side_effect=ValueError);web._autoip_inputs=Mock(side_effect=ValueError)
    requests=[]
    def local_preview(body):
        requests.append(body)
        return web.preview(body)
    page.expose_function('localPreview',local_preview)
    page.expose_function('localFeatures',features)
    prompt=page.locator('#positive');prompt.fill('A blue paper kite.')
    page.wait_for_function('!ComputePlacement.getState(form).loading')
    submit=page.locator('button[type=submit]')
    expect(submit).to_be_disabled()
    assert 'SyntheticNode' not in server.object_info_warm()
    nodes['SyntheticNode']={}
    page.locator('.compute-toolbar button').first.click()
    expect(page.locator('.missing-box')).to_have_count(0)
    expect(submit).to_be_enabled()
    expect(prompt).to_have_value('A blue paper kite.')
    prompt.fill('A red paper kite.')
    page.wait_for_function('!ComputePlacement.getState(form).loading')
    assert len(requests)==3 and requests[1].get('refresh') is True
    assert 'refresh' not in requests[0] and 'refresh' not in requests[2]
    assert errors==[]


def test_recheck_retains_warning_on_failed_or_stale_status(readiness_page):
    from playwright.sync_api import expect
    page,errors=readiness_page
    warning=page.locator('.missing-box')
    page.evaluate('readFailure=true')
    refresh=page.get_by_role('button',name='更新可用狀態',exact=True)
    refresh.click();page.wait_for_function('featureReads===1',timeout=5000)
    expect(warning).to_contain_text('synthetic-model')
    page.evaluate('readFailure=false;window.deferRead=true')
    refresh.click();page.wait_for_function('featureReads===2 && Boolean(window.finishRead)',timeout=5000)
    page.evaluate('epoch++;finishRead({features:[{...feature,ready:true,missingModels:[],missingNodes:[]}]})')
    expect(warning).to_contain_text('synthetic-model')
    assert errors==[]


def test_recheck_adds_prerequisites_without_inline_submit(readiness_page):
    from playwright.sync_api import expect
    page,errors=readiness_page
    page.evaluate("form.querySelector('[type=submit]').remove();form.querySelector('.missing-box').remove()")
    page.get_by_role('button',name='更新可用狀態',exact=True).click()
    expect(page.locator('.missing-box')).to_contain_text('synthetic-model')
    page.evaluate('latest={...latest,ready:true,missingModels:[],missingNodes:[]}')
    page.get_by_role('button',name='更新可用狀態',exact=True).click()
    expect(page.locator('.missing-box')).to_have_count(0)
    assert errors==[]


def test_failed_request_does_not_reuse_manual_refresh(readiness_page):
    page,errors=readiness_page
    page.evaluate("""() => {
      window.requests=[];window.failRequest=true;
      ComputePlacement.mount(form,feature,{api,getRequest:()=>{if(failRequest)throw Error('invalid draft');return {featureId:feature.id,settings:{}};}});
      window.localPreview=body=>{requests.push(body);return {candidates:[]};};
    }""")
    page.wait_for_function('!ComputePlacement.getState(form).loading')
    page.get_by_role('button',name='更新可用狀態',exact=True).click()
    page.wait_for_function('featureReads===1 && !ComputePlacement.getState(form).loading')
    page.evaluate("failRequest=false;document.querySelector('#positive').value='Valid draft';form.dispatchEvent(new Event('change',{bubbles:true}))")
    page.wait_for_function('requests.length===1 && !ComputePlacement.getState(form).loading')
    assert 'refresh' not in page.evaluate('requests[0]')
    assert errors==[]


@pytest.mark.parametrize('feature_id,label',[('dance','依影片動作生成'),('video-replace','開始替換人物')])
def test_submit_label_matches_action(readiness_page,feature_id,label):
    from playwright.sync_api import expect
    page,errors=readiness_page
    page.evaluate('(id)=>{feature.id=id;latest={...feature,ready:true};form.dispatchEvent(new Event("change",{bubbles:true}));}',feature_id)
    expect(page.locator('button[type=submit]')).to_have_text(label)
    assert errors==[]
