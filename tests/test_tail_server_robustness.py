"""Loopback-only regressions for readiness and compute route boundaries."""
import contextlib
import json
from pathlib import Path
import socket
import struct
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace as NS
import urllib.error
import urllib.request

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'webui')]
import server
from compute_web import ComputeWeb
from compute_parity.materials import Materials
from compute_parity.contracts import ParityError


@contextlib.contextmanager
def serving(handler):
    http=ThreadingHTTPServer(('127.0.0.1',0),handler)
    thread=threading.Thread(target=http.serve_forever,daemon=True);thread.start()
    try:yield f'http://127.0.0.1:{http.server_port}'
    finally:http.shutdown();http.server_close();thread.join(5)


@pytest.fixture
def catalog(monkeypatch):
    features=[{'id':'image','studio':'image','title':'Image','builder':'image','requiredNodes':['Loader']},
              {'id':'direct','studio':'voice','title':'Voice','builder':'voxcpm_direct'}]
    monkeypatch.setattr(server,'FEATURES',features)
    monkeypatch.setattr(server,'FEATURE_BY_ID',{f['id']:f for f in features})
    monkeypatch.setattr(server,'feature_fields_for_client',lambda *a:[])
    getattr(server,'invalidate_object_info_cache',lambda:None)()
    yield features
    getattr(server,'invalidate_object_info_cache',lambda:None)()


@pytest.mark.parametrize('reply',['truncated','invalid','list','http500','reset'])
def test_object_info_outage_survives_readiness_and_http(monkeypatch,catalog,reply):
    class Upstream(BaseHTTPRequestHandler):
        def log_message(self,*a):pass
        def do_GET(self):
            if self.path=='/queue':raw=b'{}'
            elif reply=='reset':
                self.connection.setsockopt(socket.SOL_SOCKET,socket.SO_LINGER,struct.pack('ii',1,0));self.connection.close();return
            else:raw=b'[' if reply in {'truncated','invalid'} else b'[]'
            self.send_response(500 if reply=='http500' and self.path!='/queue' else 200)
            self.send_header('Content-Length',str(len(raw)+(20 if reply=='truncated' and self.path!='/queue' else 0)))
            self.end_headers();self.wfile.write(raw)
    with serving(Upstream) as origin:
        monkeypatch.setattr(server,'DEFAULT_COMFY',origin)
        rows=server.feature_status()
        assert not rows[0]['ready'] and rows[0]['runtimeReason'] and rows[0]['missingNodes']==[]
        assert rows[1]['ready']
        web=object.__new__(ComputeWeb);web.s=server;web.user={};web.console=NS(gate=lambda *a:None)
        assert not web.inspect_local('owner',{'featureId':'image'}, {})['eligible']
        assert web.inspect_local('owner',{'featureId':'direct'}, {})['eligible']
        class Handler(server.Handler):
            def log_message(self,*a):pass
            def do_GET(self):self.api_features()
        # The studio's recovery panel depends on this refusal; the rows above stay for internal readers.
        with serving(Handler) as app:
            with pytest.raises(urllib.error.HTTPError) as refused:
                urllib.request.urlopen(app+'/api/features',timeout=5)
            with refused.value as answer:
                assert answer.code==502 and json.load(answer)['ok'] is False


def test_empty_object_info_lists_unavailable_features_and_is_never_cached(monkeypatch,catalog):
    calls=[]
    def fetch(path):calls.append(path);return {}
    monkeypatch.setattr(server,'request_json',fetch)
    class Handler(server.Handler):
        def log_message(self,*a):pass
        def do_GET(self):self.api_features()
    with serving(Handler) as app:
        for _ in range(2):
            with urllib.request.urlopen(app+'/api/features',timeout=5) as response:
                rows=json.load(response)['features']
            assert response.status==200 and not rows[0]['ready'] and rows[0]['runtimeReason'] and rows[1]['ready']
    assert calls==['/object_info']*2 and server.object_info_warm() is None


def test_joined_callers_get_an_empty_answer_as_given(monkeypatch,catalog):
    calls=[];entered=threading.Event();release=threading.Event();waiting=threading.Event();lock=threading.Lock()
    class ObservedLock:
        count=0
        def __enter__(self):lock.acquire()
        def __exit__(self,*a):
            self.count+=1
            if self.count==2:waiting.set()
            lock.release()
    monkeypatch.setattr(server,'_OBJECT_INFO_LOCK',ObservedLock(),raising=False)
    def fetch(path):
        calls.append(path);entered.set();assert release.wait(5)
        return {}
    monkeypatch.setattr(server,'request_json',fetch)
    with ThreadPoolExecutor(max_workers=2) as pool:
        fetching=pool.submit(server.object_info_snapshot)
        assert entered.wait(5)
        joined=pool.submit(server.object_info_answer)
        try:assert waiting.wait(5)
        finally:release.set()
        assert fetching.result(5) is None and joined.result(5)=={}
    assert calls==['/object_info'] and server.object_info_warm() is None


def test_object_info_single_document_ttl_and_invalidation(monkeypatch,catalog):
    calls=[];clock=[10.0]
    monkeypatch.setattr(server,'time',NS(monotonic=lambda:clock[0]))
    def fetch(path):
        calls.append(path)
        return {'Loader':{},'UNETLoader':{'input':{'required':{'unet_name':[['model.safetensors']]}}}}
    monkeypatch.setattr(server,'request_json',fetch)
    for _ in range(5):
        assert server.feature_status()[0]['ready']
        assert server.available_model_names()=={'model.safetensors'}
    assert calls==['/object_info']
    clock[0]+=5.01;server.feature_status()
    assert calls==['/object_info']*2
    server.invalidate_object_info_cache();server.feature_status()
    assert calls==['/object_info']*3


def test_model_options_reads_one_class_when_the_snapshot_is_cold(monkeypatch,catalog):
    calls=[];doc={'UNETLoader':{'input':{'required':{'unet_name':[['model.safetensors']]}}},'Loader':{}}
    def fetch(path):
        calls.append(path)
        return doc
    monkeypatch.setattr(server,'request_json',fetch)
    assert server.model_options('UNETLoader','unet_name')==['model.safetensors']
    assert calls==['/object_info/UNETLoader']
    shared=server.object_info_snapshot()
    assert shared is doc and server.object_info_snapshot() is shared and server.object_info_warm() is shared
    assert server.model_options('UNETLoader','unet_name')==['model.safetensors']
    assert calls==['/object_info/UNETLoader','/object_info']
    server.invalidate_object_info_cache()
    assert server.object_info_warm() is None
    assert server.model_options('Missing','name')==[] and calls[-1]=='/object_info/Missing'


def test_object_info_concurrent_callers_share_fetch(monkeypatch,catalog):
    calls=[];entered=threading.Event();release=threading.Event();barrier=threading.Barrier(8)
    waiting=threading.Event();lock=threading.Lock()
    class ObservedLock:
        count=0
        def __enter__(self):lock.acquire()
        def __exit__(self,*a):
            self.count+=1
            if self.count==8:waiting.set()
            lock.release()
    monkeypatch.setattr(server,'_OBJECT_INFO_LOCK',ObservedLock(),raising=False)
    def fetch(path):
        calls.append(path);entered.set();assert release.wait(5)
        return {'Loader':{}}
    monkeypatch.setattr(server,'request_json',fetch)
    def status():
        barrier.wait(5)
        return server.feature_status()[0]['ready']
    with ThreadPoolExecutor(max_workers=8) as pool:
        pending=[pool.submit(status) for _ in range(8)]
        try:assert entered.wait(5) and waiting.wait(5)
        finally:release.set()
        assert all(f.result(5) for f in pending)
    assert calls==['/object_info']


def test_object_info_failure_is_not_cached(monkeypatch,catalog):
    calls=[]
    def fetch(path):
        calls.append(path)
        if len(calls)==1:raise ValueError('malformed')
        return {'Loader':{}}
    monkeypatch.setattr(server,'request_json',fetch)
    assert not server.feature_status()[0]['ready']
    assert server.feature_status()[0]['ready']
    assert calls==['/object_info']*2


@pytest.mark.parametrize('outage',['transport','timeout','invalid','shape'])
@pytest.mark.parametrize('builder',['image','voxcpm_direct'])
def test_queue_outage_preserves_only_direct_voice(outage,builder):
    def queue(path):
        assert path=='/queue'
        if outage=='transport':raise ConnectionResetError('reset')
        if outage=='timeout':raise TimeoutError('timeout')
        if outage=='invalid':raise json.JSONDecodeError('bad','',0)
        return []
    invalidations=[]
    web=object.__new__(ComputeWeb);web.user={};web.console=NS(gate=lambda *a:None)
    web.s=NS(FEATURE_BY_ID={'feature':{'id':'feature','builder':builder}},
        feature_status=lambda:[{'id':'feature','ready':True}],request_json=queue,
        invalidate_object_info_cache=lambda:invalidations.append(True),
        local_job_snapshot=lambda:[{'promptId':'direct-running','state':'running'}])
    result=web.inspect_local('owner',{'featureId':'feature'}, {})
    assert result['eligible']==(builder=='voxcpm_direct')
    assert result['reasons']==([] if builder=='voxcpm_direct' else ['local_not_ready'])
    assert result['queue_depth']==1 and invalidations==[True]


@pytest.mark.parametrize('path,method,status',[('/api/compute/recipe-catalog','GET',200),
    ('/api/compute/providers/local','POST',409),('/api/compute/missing','GET',404),
    ('/api/compute/jobs','GET',503),('/api/compute/collector-health','GET',403)])
def test_compute_json_is_private_no_store(monkeypatch,path,method,status):
    def unavailable(*a,**kw):raise RuntimeError('unavailable')
    import compute_web
    monkeypatch.setattr(compute_web,'ComputeWeb',lambda *a:NS(user={},owner='owner',router=NS(list_jobs=unavailable)))
    class Handler(server.Handler):
        def log_message(self,*a):pass
        def current_user(self):return {'email':'owner','role':'user'}
        def read_provider_json(self,*a):return {}
        def do_GET(self):self.api_compute(self.path,False)
        def do_POST(self):self.api_compute(self.path,True)
    with serving(Handler) as app:
        request=urllib.request.Request(app+path,method=method,data=b'{}' if method=='POST' else None)
        try:response=urllib.request.urlopen(request,timeout=5)
        except urllib.error.HTTPError as error:response=error
        with response:
            assert response.status==status
            assert response.headers.get('Cache-Control')=='private, no-store'
            assert json.load(response)['ok']==(status==200)


@pytest.mark.parametrize('reason',['use_disabled','recipe_not_ready'])
def test_colab_session_gate_prevents_rows_and_allocation(monkeypatch,reason):
    from provider_console import REASONS
    rows=[];allocations=[];gates=[]
    def open_session(owner):rows.append(owner);allocations.append(owner)
    service=NS(sessions=NS(open=open_session,snapshot=lambda owner:{'session_ledger':rows}))
    monkeypatch.setattr(server,'get_colab_service',lambda:service)
    class Handler(server.Handler):
        def log_message(self,*a):pass
        def current_user(self):return {'email':'owner'}
        def read_provider_json(self,*a):return {}
        def _provider_console(self):return NS(gate=lambda lane:gates.append(lane) or reason)
        def do_POST(self):self.api_colab(self.path,True)
    with serving(Handler) as app:
        request=urllib.request.Request(app+'/api/colab/session/open',method='POST',data=b'{}')
        with pytest.raises(urllib.error.HTTPError) as error:urllib.request.urlopen(request,timeout=5)
        with error.value as response:
            assert response.status==400
            assert json.load(response)['error']==REASONS.get(reason,'平台暫時不可用')
    assert gates==['colab'] and rows==[] and allocations==[]


VOICE_BRANCHES=[('voice-speak',False)]
@pytest.mark.parametrize('feature,borrowed',VOICE_BRANCHES)
def test_materials_stale_voice_capability_is_typed(tmp_path,monkeypatch,feature,borrowed):
    def stale(*a):raise ValueError('private stale capability details')
    character={'kind':'ai_sister','voice':{'persona':'gemini'}}
    m=Materials(NS(user={},s=NS(character_entry_for_generation=lambda *a:character,
        resolve_character_capability=stale)),tmp_path)
    reads=[];monkeypatch.setattr(m,'read',lambda item:reads.append(item))
    bundle={'feature':feature,'request_context':{'material_character':'synthetic'},'material_settings':{}}
    if borrowed:bundle['voice_selection']={'scope':'calibration-test','character_id':'ai-sister-gemini','voice_id':'gemini','label':'Synthetic'}
    with pytest.raises(ParityError) as error:m.local_request(bundle,{})
    assert error.value.code=='parity_material_owner' and 'private' not in str(error.value)
    assert reads==[]


def test_local_connection_recheck_invalidates_object_info(monkeypatch,catalog):
    calls=[];document=[{'Loader':{}}];checks=[]
    def fetch(path):calls.append(path);return document[0]
    monkeypatch.setattr(server,'request_json',fetch)
    assert server.feature_status()[0]['ready']
    document[0]={}
    assert server.feature_status()[0]['ready']
    class Handler(server.Handler):
        def log_message(self,*a):pass
        def require_auth(self):return True
        def origin_allowed(self):return True
        def read_provider_json(self,*a):return {}
        def _provider_console(self):return NS(test=lambda provider,body:checks.append(provider) or {})
        def do_POST(self):assert self._handle_provider_console('POST')
    with serving(Handler) as app:
        request=urllib.request.Request(app+'/api/compute/connections/local/test',method='POST',data=b'{}')
        with urllib.request.urlopen(request,timeout=5) as response:assert json.load(response)['ok']
    assert not server.feature_status()[0]['ready']
    assert calls==['/object_info']*2 and checks==['local']
