"""Real compute screens with synthetic loopback data and reversible language changes."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import threading

import pytest

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture
def language_page(tmp_path):
    pw=pytest.importorskip('playwright.sync_api')
    chromium=shutil.which('chromium') or shutil.which('chromium-browser')
    if not chromium:pytest.skip('Chromium unavailable')
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers()
            self.wfile.write(b'<!doctype html><html><head><meta charset="utf-8"></head><body><main id="screens"></main></body></html>')
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
    try:
        with pw.sync_playwright() as driver:
            browser=driver.chromium.launch(executable_path=chromium,downloads_path=str(tmp_path/'downloads'),args=['--no-sandbox','--disable-dev-shm-usage'])
            page=browser.new_page();page.set_default_timeout(4000);errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(f'http://127.0.0.1:{server.server_port}/')
            page.route('**/*',lambda route:pytest.fail('Compute fixture must not access the network'))
            for name in ('translations-en.js','i18n.js','compute-placement.js','compute-parity.js','compute-settings.js','compute-pipeline.js','colab.js'):
                page.add_script_tag(content=(ROOT/'webui/static'/name).read_text())
            source=(ROOT/'webui/static/app.js').read_text()
            chunks=[]
            # Include only readiness and compute callbacks, not application boot.
            for start,end in [('function featureReadyForContext(', '\nfunction characterCapabilities('),('const computePhrase=' if 'const computePhrase=' in source else 'function computeActionReason(', '\nfunction renderFeaturePanel('),('function renderMissing(', '\nfunction renderGatedPanel(')]:
                chunks.append(source[source.index(start):source.index(end,source.index(start))])
            # Baseline app versions have no composition helper.
            page.add_script_tag(content=SETUP)
            page.add_script_tag(content='\n'.join(chunks))
            yield page,errors
            browser.close()
    finally:server.shutdown();server.server_close();worker.join()


SETUP=r'''
window.screens=document.querySelector('#screens');
window.h=(tag,attrs={},children=[])=>{const node=document.createElement(tag);for(const [key,value] of Object.entries(attrs)){if(key==='text')node.textContent=value;else if(key==='dataset')Object.assign(node.dataset,value);else if(key.startsWith('on'))node.addEventListener(key.slice(2),value);else if(value!==false&&value!=null)node.setAttribute(key,value);}node.append(...children);return node;};
window.openSheet=({content,title,onOpen})=>{const sheet=h('section',{},[h('h2',{text:title}),content]);screens.append(sheet);onOpen?.();};
window.featureReadyForContext=feature=>feature.ready;
window.isOperator=()=>false;window.featureUnavailableReason=()=>'';window.featureMissingNodesForContext=feature=>feature.missingNodes||[];
window.syntheticPreferences={default_placement:'local',auto_order:['local','colab','autoip','comfy_cloud','runninghub'],feature_placements:{'voice-speak':'colab'},revision:1};
window.syntheticConnections=['local','colab','autoip','comfy_cloud','runninghub'].map(provider=>({provider,revision:1,use_enabled:true,can_enable:true,credential_present:true,test_available:true,status_message:provider==='local'?'本機使用權已開放':'已連線',checked_at:1734650000,credential_saved_at:1734650000,balances:[],key_type_label:'會員點數'}));
window.syntheticFeature={id:'voice-speak',title:'語音',providers:{colab:{preview:true,reasons:[]}}};
window.sessionPhase='ready';window.sessionAttempt=2;
window.session=()=>({session:{phase:sessionPhase,gpu:'A100',gpu_name:'Synthetic GPU',units_observed:1.25,idle_seconds:300,attempts:sessionAttempt,retry_at:1734650000},settings:{idle_minutes:20,max_units:120},session_ledger:[{usage_unknown:true,observed_amount:2}]});
window.job={request_id:'10000000-0000-4000-8000-000000000001',lane:'local',state:'quality_rejected',gpu:'A100',gpu_name:'Synthetic GPU',session_id:'synthetic-session',diagnostics:{stage:'speaker_gate',best_similarity:0.2,threshold:0.8,attempts:3},estimated_cost:{amount:3,unit:'CU',upper_bound:true},actual_cost:{amount:4,unit:'CU'},actual_minus_quote:1,artifacts:[{url:'/api/compute/output',name:''}]};
window.preview={selected_lane:'local',candidates:[{lane:'local',eligible:true,queue_depth:2},{lane:'colab',eligible:false,preview:true,recipe_mode_label:'相同圖',recipe_difference:'聲音執行環境尚未支援',reasons:['preview_admin_only','quote_unavailable']},{lane:'autoip',eligible:false,reasons:['insufficient_balance']}],accounts:[{id:'synthetic-account',label:'Synthetic account',authenticated:true,balance_compute_units:42}],recipes:{local:'本機既有工作流程'},colab_warnings:[]};
window.colab={installed:true,accounts:[{id:'synthetic-account',label:'Synthetic account',authenticated:true,balance_compute_units:42}],voice_lane:{preview:true,eligible:true},jobs:[{id:'synthetic-job',phase:'running',status_label:'雲端執行中',created_at:1734650000,requested_gpu:'A100',assigned_gpu:'A100',gpu_name:'Synthetic GPU',remote_phase:'installing',artifacts:[{name:'synthetic.wav',url:'/api/colab/output'}]}]};
window.recipes=[{id:'synthetic-recipe',label:'文字生圖 → 影片',description:'先生成一張圖片，驗證完成後交給下一步製作影片。',fields:[{id:'prompt',type:'textarea',label:'內容描述'}],steps:[{id:'image',label:'圖片製作',featureId:'text2img'},{id:'video',label:'影片製作',depends_on:['image']}]}];
window.registry=[{id:'text2img',label:'文字生圖',output_kind:'image',uploads:[{id:'image',label:'參考圖片',required:true,media_kinds:['image']}],fields:[{id:'positive',label:'內容描述',type:'textarea'}],settings:[],controls:[],slots:[{id:'image',label:'參考圖片',required:true,media_kinds:['image']}]}];
window.pipeline={pipeline_id:'10000000-0000-4000-8000-000000000002',state:'failed',steps:[{id:'image',label:'圖片製作',state:'completed',placement:'local',artifacts:[{url:'/api/compute/output',name:''}]},{id:'video',label:'影片製作',state:'failed',placement:'colab',depends_on:['image'],attempts:1}]};
window.api=async(path,options={})=>{
 if(path==='/api/compute/preferences')return syntheticPreferences;
 if(path==='/api/compute/connections')return {owner:'synthetic-account',preferences:syntheticPreferences,connections:syntheticConnections};
 if(path==='/api/compute/platform-admin')return {users:[{email:'synthetic-account',local_allowed:true,connections:syntheticConnections}]};
 if(path==='/api/compute/capabilities')return {features:[syntheticFeature]};
 if(path==='/api/compute/preview')return preview;
 if(path==='/api/compute/jobs')return {jobs:[job]};
 if(path==='/api/compute/parity/cases')return {cases:[{feature:'voice-speak',case_id:'synthetic-case',label:'校準素材',ready:true}]};
 if(path==='/api/compute/parity/refresh')return {results:[{lane:'autoip',quote:{amount:2,unit:'credits',off_peak_amount:1}},{lane:'runninghub',quote:{amount:3,unit:'POINT',is_estimate:true,measurement:{wall_seconds:4}}}]};
 if(path==='/api/colab/session')return session();
 if(path==='/api/colab')return colab;
 if(path.endsWith('/login'))return {authorization_url:'https://accounts.google.com/synthetic',flow_id:'synthetic-flow'};
 if(path==='/api/compute/pipeline-recipes')return {recipes,features:registry};
 if(path==='/api/compute/pipelines')return {pipelines:[pipeline]};
 if(path==='/api/compute/pipeline-features')return {features:registry};
 return {};
};
window.mountPlacement=()=>{const form=h('form',{id:'generation'},[h('textarea',{id:'user-prompt'}),h('button',{type:'submit',text:'開始生成'})]);screens.append(form);form.querySelector('textarea').value='使用者內容';ComputePlacement.mount(form,{id:'voice-speak'},{api,getRequest:()=>({featureId:'voice-speak',settings:{}}),isAdmin:true});};
window.resetScreens=()=>{ComputePlacement.reset();ComputeSettings.reset();ComputePipeline.reset();screens.replaceChildren();};
window.scanCompute=()=>{const values=[];const walker=document.createTreeWalker(screens,NodeFilter.SHOW_TEXT);let node;while(node=walker.nextNode()){if(!node.parentElement.closest('script,style,textarea'))values.push(node.data);}for(const element of screens.querySelectorAll('*'))for(const name of ['placeholder','title','aria-label'])if(element.hasAttribute(name))values.push(element.getAttribute(name));return values;};
'''


def check_screen(page,language):
    # Wait for the real MutationObserver, then inspect text nodes (including
    # options/hidden panels) and every translated accessibility attribute.
    page.evaluate('WebComfyI18n.translate(document.body)')
    values=page.evaluate('scanCompute()')
    if language=='en':
        import re
        missing=[value for value in values if re.search(r'[\u3400-\u9fff]',value)]
        assert not missing, f'{len(missing)} untranslated rendered values: {missing}'
    else:
        assert any(any('\u3400'<=char<='\u9fff' for char in value) for value in values)
        # Compare every text node and attribute, not a text-only screenshot.
        page.evaluate('WebComfyI18n.setLanguage("en");WebComfyI18n.setLanguage("zh-Hant")')
        assert page.evaluate('scanCompute()')==values


@pytest.mark.parametrize('language',['en','zh-Hant'])
def test_all_compute_screens_are_bilingual(language_page,language):
    page,errors=language_page
    page.evaluate('(language)=>WebComfyI18n.setLanguage(language)',language)
    page.evaluate('mountPlacement()')
    page.wait_for_function('ComputePlacement.getState(document.querySelector("#generation"))?.loading===false')
    check_screen(page,language)
    assert page.locator('#user-prompt').input_value()=='使用者內容'
    if language=='zh-Hant':
        assert page.locator('.compute-toolbar label span').inner_text()=='執行位置'
        assert page.locator('.compute-tasks strong').first.inner_text()=='運算任務'
        assert '音色相似度 0.200，未達 0.800（3 次候選）' in page.locator('.compute-job').inner_text()
    page.get_by_label('Calibration inputs' if language=='en' else '校準素材',exact=True).select_option('synthetic-case')
    page.get_by_role('button',name='Refresh account quote' if language=='en' else '更新帳號報價',exact=True).click()
    check_screen(page,language)
    page.evaluate('job.state="submission_uncertain";job.downstream_id="synthetic-downstream";document.querySelector(".compute-task-heading button").click()')
    page.wait_for_selector('.compute-job button')
    dialogs=[]
    page.on('dialog',lambda dialog:(dialogs.append(dialog.message),dialog.dismiss()))
    page.get_by_role('button',name='Close with unknown outcome' if language=='en' else '以結果未知結案',exact=True).click()
    assert len(dialogs)==1
    if language=='en':assert not any('\u3400'<=char<='\u9fff' for char in dialogs[0])
    else:assert dialogs[0]=='授權查核此原任務並以執行結果未知結案？不會宣稱未執行，也不會重送。首次查核後至少等 60 秒再操作一次。'
    page.evaluate('resetScreens();preview.accounts.push({id:"unconnected",label:"Unconnected account",authenticated:false});preview.candidates.find(row=>row.lane==="autoip").eligible=true;preview.selected_lane="autoip";syntheticPreferences.feature_placements["voice-speak"]="autoip";preview.autoip_warnings=["已明確選用 AutoIP 輸出：5 秒、480p、16:9；取代本機幀數與畫布設定。","改用 AutoIP 服務配方；已轉換本機預設控制：steps, cfg。自訂控制與尺寸不會自動捨棄。","改用 PRISM / P-H3 的固定推論配方；本機預設選項已轉換：negative, cfg"];mountPlacement()')
    page.wait_for_function('ComputePlacement.getState(document.querySelector("#generation"))?.loading===false')
    check_screen(page,language)
    page.evaluate('resetScreens();ComputeSettings.open(null,{api,openSheet,isAdmin:true})')
    page.wait_for_selector('.console-card')
    check_screen(page,language)
    page.locator('.console-exceptions').evaluate('(node)=>node.open=true')
    page.wait_for_selector('.console-exceptions select')
    check_screen(page,language)
    page.get_by_role('button',name='Replace key' if language=='en' else '更換金鑰',exact=True).first.click()
    check_screen(page,language)
    page.locator('.console-card[data-provider="colab"] button').filter(has_text='Google').first.click()
    page.wait_for_selector('input[aria-label="Google authorization code"],input[aria-label="Google 授權碼"]')
    check_screen(page,language)
    page.get_by_role('button',name='Platform administration' if language=='en' else '平台管理',exact=True).click()
    page.wait_for_selector('.console-admin-row')
    check_screen(page,language)
    page.evaluate('resetScreens();ComputePipeline.mount(screens,{api,onBack:()=>{}})')
    page.wait_for_selector('.compute-production-steps li')
    check_screen(page,language)
    page.locator('.compute-production-form select').first.select_option('custom')
    page.wait_for_selector('.compute-custom-selectors select')
    page.locator('.compute-custom-selectors select').first.select_option('text2img')
    check_screen(page,language)
    page.evaluate('resetScreens();WebComfyColab.mount(screens,{api,openSheet})')
    page.get_by_role('button',name='Open Colab' if language=='en' else '開啟 Colab',exact=True).click()
    page.wait_for_selector('.colab-job')
    check_screen(page,language)
    page.locator('.colab-form select').first.select_option('video')
    check_screen(page,language)
    page.locator('.colab-account-settings').evaluate('(node)=>node.open=true')
    page.get_by_role('button',name='Reconnect' if language=='en' else '重新連接',exact=True).click()
    page.wait_for_selector('.colab-authorization a')
    check_screen(page,language)
    page.evaluate('resetScreens();colab.installed=false;colab.accounts=[];colab.jobs=[];WebComfyColab.mount(screens,{api,openSheet})')
    page.get_by_role('button',name='Open Colab' if language=='en' else '開啟 Colab',exact=True).click()
    page.wait_for_selector('.colab-form')
    check_screen(page,language)
    page.evaluate('resetScreens();sessionPhase="opening";syntheticConnections.forEach(connection=>{connection.use_enabled=false;connection.can_enable=false;connection.credential_present=false;connection.disabled_reason="尚未開啟使用";connection.balances=[{value:1,unit:"credits",observed_at:1734650000}];});ComputeSettings.open(null,{api,openSheet,isAdmin:false})')
    page.wait_for_selector('.console-card')
    check_screen(page,language)
    page.evaluate('resetScreens();WebComfyColab.openAccounts(null,{api,openSheet})')
    page.wait_for_selector('.colab-account-settings')
    check_screen(page,language)
    page.evaluate('resetScreens();screens.append(renderMissing({id:"text2img",ready:false,missingModels:["SyntheticModel"],missingNodes:["SyntheticNode"]}))')
    check_screen(page,language)
    if language=='zh-Hant':assert '缺少節點：SyntheticNode' in page.locator('.missing-box').inner_text()
    assert not errors
