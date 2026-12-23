"""Host admission and offline operator approval, with no provider access."""
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import colab_inputs
import colab_service
from colab_service import ColabError,ColabService
from compute_parity.colab import ColabNative,submit_native
from compute_parity.contracts import validate_bundle
from compute_parity.journal import Journal
from compute_parity.product import ProductRuntime
from test_compute_parity_p1 import bundle as bundle,files,oid,seal

ROOT=Path(__file__).resolve().parents[1]
RUNNER=ROOT/'scripts/colab_remote'
CODE='runner_pin_mismatch'

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def test_runner_cache(tmp_path,monkeypatch):
    from colab_runner_pins import mismatches
    path=tmp_path/'main.py';path.write_bytes(b'abc')
    pins={path.name:pin(b'abc')}
    read=Mock(wraps=hashlib.sha256)
    monkeypatch.setattr(hashlib,'sha256',read)
    assert mismatches(pins,tmp_path)==mismatches(pins,tmp_path)==[]
    assert read.call_count==1
    now=path.stat().st_mtime_ns+1000000000
    path.write_bytes(b'xyz');os.utime(path,ns=(now,now))
    assert mismatches(pins,tmp_path)==[path.name] and read.call_count==2
    path.write_bytes(b'longer')
    assert mismatches(pins,tmp_path)==[path.name]

def test_runner_cache_restored_mtime(tmp_path):
    from colab_runner_pins import mismatches
    path=tmp_path/'main.py';path.write_bytes(b'abc')
    pins={path.name:pin(b'abc')}
    info=path.stat()
    assert mismatches(pins,tmp_path)==[]
    time.sleep(.02)  # Let the filesystem clock advance before the in-place edit.
    path.write_bytes(b'xyz');os.utime(path,ns=(info.st_atime_ns,info.st_mtime_ns))
    assert path.stat().st_ctime_ns!=info.st_ctime_ns
    assert mismatches(pins,tmp_path)==[path.name]

def test_runner_inventory(tmp_path):
    from colab_runner_pins import mismatches
    target=tmp_path/'real';target.write_bytes(b'a')
    (tmp_path/'link').symlink_to(target)
    (tmp_path/'directory').mkdir()
    names=['missing','link','directory','.hidden','','../real','a\\b','/root','bad\0name']
    assert mismatches(dict.fromkeys(names,pin(b'a')),tmp_path)==sorted(names)
    for invalid in [None,[],{},dict(pin(b'a'),bytes=True),dict(pin(b'a'),sha256='g'*64)]:
        assert mismatches({'real':invalid},tmp_path)==['real']
    for invalid in [[],False,'']:assert mismatches(invalid,tmp_path)==['runner_sources']
    assert mismatches(None)==mismatches({})==[]

@pytest.fixture
def host(tmp_path,monkeypatch,bundle):
    bridge=Mock(installed=True,side_effect=AssertionError('unexpected bridge call'))
    svc=ColabService(tmp_path/'colab',bridge)
    monkeypatch.setattr(svc,'start',lambda:None)
    account=svc.create_account('a','offline')['id']
    catalog=tmp_path/'compute-parity/bundles-r29';catalog.mkdir(parents=True)
    bundle['runner_sources']={'native_runner.py':pin(b'old')};seal(bundle)
    (catalog/'case.json').write_text(json.dumps(bundle))
    return svc,bridge,catalog,{'request_id':oid(),'account_id':account,'gpu':'A100'}

def refused(action,host):
    with pytest.raises(ColabError) as exc:action()
    assert exc.value.code==CODE
    assert_no_admission(host)

def assert_no_admission(host):
    svc,bridge,_,_=host
    bridge.assert_not_called()
    assert not (svc.root/'jobs').exists()
    with svc.db() as db:
        for table in ('request_claims','jobs','work_sessions','session_attempts'):
            assert not db.execute('SELECT 1 FROM '+table).fetchone()

def allow_offline(svc,monkeypatch):
    monkeypatch.setattr(svc,'admission_account',lambda *args:(
        {'authenticated':True,'balance_compute_units':100},{'bound':True,'subject_key':'a'*64}))
    monkeypatch.setattr(colab_service,'validate_media',lambda *a,**kw:None)
    monkeypatch.setattr(colab_inputs,'input_name',lambda name,*a:name)

def test_native_pin_gate(host,bundle,monkeypatch):
    svc,_,catalog,body=host
    body['files']=[{'name':Path(i['name']).name,'data':base64.b64encode(i['slot'].encode()).decode()} for i in bundle['inputs']]
    (catalog/'case.json').unlink()  # The submitted bundle must be checked independently.
    refused(lambda:svc._submit('a',body,_native={'bundle':bundle,'engine':'castle_native_p1','type':'video'}),host)
    refused(lambda:submit_native(svc,'a',body,bundle),host)
    allow_offline(svc,monkeypatch)
    old=bundle['runner_sources']
    bundle['runner_sources']={'native_runner.py':pin((RUNNER/'native_runner.py').read_bytes())};seal(bundle)
    (catalog/'case.json').write_text(json.dumps(bundle))
    result=submit_native(svc,'a',body,bundle)
    assert result['phase']=='queued'
    bundle['runner_sources']=old;seal(bundle)
    (catalog/'case.json').write_text(json.dumps(bundle))
    assert submit_native(svc,'a',body,bundle)['id']==result['id']

def test_before_reservation(host,bundle,tmp_path):
    svc,_,_,body=host
    journal=Journal(tmp_path/'compute-parity/journal.sqlite3')
    adapter=ColabNative(svc,journal)
    refused(lambda:adapter.submit('a',body['request_id'],bundle,files(bundle),
        account_id=body['account_id'],quote={'unit':'CU','amount':10}),host)
    assert journal.get('a',body['request_id']) is None

def test_other_catalog_pins_before_reservation(host,bundle,tmp_path):
    svc,_,_,body=host
    bundle.pop('runner_sources');seal(bundle)
    journal=Journal(tmp_path/'compute-parity/journal.sqlite3')
    adapter=ColabNative(svc,journal)
    refused(lambda:adapter.submit('a',body['request_id'],bundle,files(bundle),
        account_id=body['account_id'],quote={'unit':'CU','amount':10}),host)
    assert journal.get('a',body['request_id']) is None

def test_ordinary_pin_gate(host,monkeypatch):
    svc,_,catalog,body=host
    body['job']={'type':'image','prompt':'red square'}
    refused(lambda:svc.submit('a',body),host)
    (catalog/'case.json').write_text('{')
    with pytest.raises(ColabError,match='找不到已驗證的模型目錄'):svc._submit('a',body)
    shutil.rmtree(catalog)
    allow_offline(svc,monkeypatch)
    job=svc.submit('a',body)
    assert job['phase']=='queued'
    catalog.mkdir();(catalog/'case.json').write_text('{')
    assert svc.submit('a',body)['id']==job['id']

def test_ordinary_symlink_parent(host,tmp_path):
    svc,bridge,catalog,body=host
    shutil.rmtree(catalog.parent);catalog.parent.symlink_to(tmp_path/'missing')
    with pytest.raises(ColabError,match='找不到已驗證的模型目錄'):svc._submit('a',body)
    bridge.assert_not_called()

def test_session_pin_gate(host):
    svc,_,_,body=host
    refused(lambda:svc.sessions.open('a',body['account_id']),host)

def test_preview_pin_gate(host,bundle):
    svc,bridge,_,_=host
    runtime=ProductRuntime.__new__(ProductRuntime)
    runtime.web=SimpleNamespace(colab=svc)
    runtime.materials=SimpleNamespace(bundle=lambda *_:bundle,read=Mock(side_effect=AssertionError))
    runtime.journal=Mock()
    assert runtime.inspect('a','colab',{}, {})=={'eligible':False,'auto_eligible':False,'reasons':[CODE]}
    runtime.materials.read.assert_not_called();bridge.assert_not_called()

@pytest.fixture
def product(host,bundle,tmp_path):
    svc,_,_,body=host
    runtime=ProductRuntime.__new__(ProductRuntime)
    runtime.web=SimpleNamespace(owner='a',colab=svc)
    runtime.materials=lambda *_:(bundle,files(bundle))
    runtime.voice_consent=lambda *_:True
    runtime.evidence=lambda *_:{'quote':{'unit':'CU','amount':10},'account_id':body['account_id']}
    runtime.journal=Journal(tmp_path/'compute-parity/journal.sqlite3')
    runtime.adapters={('a','colab'):ColabNative(svc,runtime.journal)}
    return runtime

def test_product_refusal_before_dispatch(host,product):
    from compute_routing import ComputeRejected
    _,bridge,_,body=host
    runtime=product
    with pytest.raises(ComputeRejected) as exc:runtime.submit('a','colab',body['request_id'],{},{})
    assert exc.value.code==CODE and str(exc.value)==colab_inputs.ADMISSION_MESSAGES[CODE]
    assert runtime.journal.get('a',body['request_id']) is None
    bridge.assert_not_called()

@pytest.fixture
def pinned(host,bundle):
    _,_,catalog,_=host
    bundle['runner_sources']={'native_runner.py':pin((RUNNER/'native_runner.py').read_bytes())}
    (catalog/'case.json').write_text(json.dumps(seal(bundle)))
    return bundle

def test_product_invalid_sibling(host,product,pinned):
    from compute_routing import ComputeRejected
    _,_,catalog,body=host
    (catalog/'notes.json').write_text('{}')
    for _ in range(2):
        with pytest.raises(ComputeRejected,match='找不到已驗證的模型目錄') as exc:
            product.submit('a','colab',body['request_id'],{},{})
        assert exc.value.code=='admission_unavailable'
        assert product.journal.get('a',body['request_id']) is None
        assert_no_admission(host)

def test_product_bridge_error_before_and_after_reserve(host,product,bundle,monkeypatch):
    from compute_routing import ComputeRejected
    _,_,_,body=host
    rid=body['request_id']
    adapter=product.adapter('a','colab')
    def submit(*args,**kwargs):
        if reserve:product.journal.reserve('a',rid,'colab',body['account_id'],bundle['case_id'],'identity',kwargs['quote'])
        raise colab_service.BridgeError('account_busy')
    monkeypatch.setattr(adapter,'submit',submit)
    for reserve in (False,True):
        with pytest.raises(colab_service.BridgeError if reserve else ComputeRejected) as exc:
            product.submit('a','colab',rid,{},{})
        assert exc.value.code=='account_busy'
        assert bool(product.journal.get('a',rid))==reserve
        assert_no_admission(host)

@pytest.mark.parametrize('entry',['open','ordinary','native','adapter'])
def test_index_only_catalog(host,pinned,product,entry,monkeypatch):
    svc,_,catalog,body=host
    (catalog/'case.json').unlink()
    (catalog/'catalog.json').write_text(json.dumps({'schema_version':1,'materials_sha256':'f'*64,'cases':[]}))
    select=Mock(side_effect=AssertionError('selected account'))
    claim=Mock(side_effect=AssertionError('claimed request'))
    monkeypatch.setattr(svc.sessions,'select_account',select)
    monkeypatch.setattr(svc,'claim_request',claim)
    with pytest.raises(ColabError,match='找不到已驗證的模型目錄') as exc:
        if entry=='open':svc.sessions.open('a',body['account_id'])
        elif entry=='ordinary':svc.submit('a',dict(body,job={'type':'image','prompt':'red square'}))
        elif entry=='native':submit_native(svc,'a',body,pinned)
        else:product.adapter('a','colab').submit('a',body['request_id'],pinned,files(pinned),
            account_id=body['account_id'],quote={'unit':'CU','amount':10})
    assert exc.value.code=='admission_unavailable'
    select.assert_not_called();claim.assert_not_called()
    assert product.journal.get('a',body['request_id']) is None
    assert_no_admission(host)

def test_native_plan_admission(host,pinned,monkeypatch):
    svc,bridge,catalog,body=host
    body['files']=[{'name':Path(i['name']).name,'data':base64.b64encode(i['slot'].encode()).decode()} for i in pinned['inputs']]
    other=seal({**pinned,'core':{'commit':'d'*40}})
    validate_bundle(other)
    (catalog/'case.json').write_text(json.dumps(other))
    allow_offline(svc,monkeypatch)
    with pytest.raises(ColabError,match='找不到已驗證的模型目錄') as exc:submit_native(svc,'a',body,pinned)
    assert exc.value.code=='admission_unavailable'
    assert_no_admission(host)
    (catalog/'case.json').write_text(json.dumps(seal({**pinned,'case_id':'same-plan'})))
    assert submit_native(svc,'a',body,pinned)['phase']=='queued'
    bridge.assert_not_called()

def test_catalog_expected(tmp_path,monkeypatch):
    from colab_runner_pins import catalog_expected
    catalog=tmp_path/'compute-parity/bundles-r29'
    assert not catalog_expected(catalog)
    catalog.parent.symlink_to(tmp_path/'missing')
    assert catalog_expected(catalog)
    catalog.parent.unlink();catalog.parent.mkdir()
    Journal(catalog.parent/'journal.sqlite3')
    (catalog.parent/'bundles-r290.backup-old').touch()
    assert not catalog_expected(catalog)
    for suffix in ('.backup-old','.new-123','.replaced-old','.other'):
        sibling=catalog.with_name(catalog.name+suffix)
        sibling.touch()
        assert catalog_expected(catalog)
        sibling.unlink()
    catalog.symlink_to(tmp_path/'missing')
    assert catalog_expected(catalog)
    catalog.unlink();catalog.mkdir()
    assert catalog_expected(catalog)
    catalog.rmdir()
    monkeypatch.setattr(Path,'lstat',Mock(side_effect=PermissionError))
    assert catalog_expected(catalog)

@pytest.mark.skipif(hasattr(os,'geteuid') and os.geteuid()==0,reason='root can list unreadable directories')
def test_catalog_expected_unreadable_parent(tmp_path):
    from colab_runner_pins import catalog_expected
    parent=tmp_path/'compute-parity';parent.mkdir(mode=0o100)
    try:
        with pytest.raises(FileNotFoundError):(parent/'bundles-r29').lstat()
        with pytest.raises(PermissionError):list(parent.iterdir())
        assert catalog_expected(parent/'bundles-r29')
    finally:parent.chmod(0o700)

def test_ordinary_interrupted_approval(host,monkeypatch):
    svc,_,catalog,body=host
    body['job']={'type':'image','prompt':'red square'}
    backup=catalog.rename(catalog.with_name('bundles-r29.backup-20261222T000000Z'))
    allow_offline(svc,monkeypatch)
    with pytest.raises(ColabError,match='找不到已驗證的模型目錄'):svc.submit('a',body)
    assert_no_admission(host)
    shutil.rmtree(backup)
    Journal(catalog.parent/'journal.sqlite3')
    assert svc.submit('a',body)['phase']=='queued'

def test_reason_translation():
    placement=(ROOT/'webui/static/compute-placement.js').read_text()
    english=(ROOT/'webui/static/translations-en.js').read_text()
    title='Colab 執行器尚未經管理員核准，暫不可用（不會配置 GPU）'
    assert CODE+":'"+title+"'" in placement
    assert title+'|The Colab runner has not been approved' in english
    assert colab_inputs.ADMISSION_MESSAGES[CODE]+'|The Colab runner does not match' in english

@pytest.fixture
def catalog(tmp_path,bundle):
    catalog=tmp_path/'bundles-r29';catalog.mkdir()
    second=seal({**bundle,'case_id':'other'})
    bundle['runner_sources']={'native_runner.py':pin(b'old')}
    seal(bundle)
    cases=[]
    for item in (bundle,second):
        (catalog/(item['case_id']+'.json')).write_text(json.dumps(item,indent=2)+'\n')
        cases.append({key:item[key] for key in ('case_id','bundle_sha256')})
    index={'schema_version':1,'materials_sha256':'f'*64,'cases':cases}
    (catalog/'catalog.json').write_text(json.dumps(index))
    return catalog

def cli(catalog,*args):
    from scripts import colab_runner_repin as tool
    return tool.main(['--catalog',str(catalog),'--colab-root',str(catalog.parent/'colab'),*map(str,args)])

def inventory(directory):return {p.name:pin(p.read_bytes()) for p in directory.iterdir()}

def test_check(catalog,tmp_path,capsys):
    assert cli(tmp_path/'absent')==2
    assert cli(catalog)==3
    out=capsys.readouterr().out
    assert out.endswith('MISMATCH\n') and 'native_runner.py' in out
    (catalog/'catalog.json').write_text('{}')
    assert cli(catalog,'--check')==2

def test_check_unpinned(host,pinned,capsys):
    _,_,catalog,_=host
    other=seal({k:v for k,v in dict(pinned,case_id='other').items() if k!='runner_sources'})
    (catalog/'other.json').write_text(json.dumps(other))
    cases=[{k:b[k] for k in ('case_id','bundle_sha256')} for b in (pinned,other)]
    (catalog/'catalog.json').write_text(json.dumps({'schema_version':1,'materials_sha256':'f'*64,'cases':cases}))
    assert cli(catalog,'--check')==0
    assert capsys.readouterr().out.splitlines()==['other.json: no runner pins','MATCH']

@pytest.mark.parametrize('staged',[False,True])
def test_restore_missing_catalog(catalog,tmp_path,capsys,staged):
    before=inventory(catalog)
    backup=catalog.rename(tmp_path/'bundles-r29.backup-20261222T000000Z')
    if staged:shutil.copytree(backup,tmp_path/'bundles-r29.new-123')
    assert cli(catalog,'--restore',tmp_path/'bundles-r29.new-123')==5
    bad=tmp_path/'bundles-r29.backup-bad';bad.mkdir()
    assert cli(catalog,'--restore',bad)==5
    assert not catalog.exists()
    assert cli(catalog,'--restore',backup)==0
    assert inventory(catalog)==before and not backup.exists()
    assert capsys.readouterr().out.splitlines()==['Restored '+str(catalog),'No restart needed']

@pytest.mark.parametrize('action',['--check','--apply','--emit-mapping'])
def test_missing_catalog_hint(catalog,tmp_path,capsys,action):
    args=[action]+([tmp_path/'links.json'] if action=='--emit-mapping' else [])
    backup=catalog.rename(tmp_path/'bundles-r29.backup-20261222T000000Z')
    code=2 if action=='--check' else 5
    assert cli(catalog,*args)==code
    message='Invalid catalogue or failed runner operation.\n'
    assert capsys.readouterr().err==message+'Catalogue missing. Restore a backup with --restore BACKUP_DIR.\n'
    backup.rename(tmp_path/'bundles-r29.new-123')
    assert cli(catalog,*args)==code
    assert capsys.readouterr().err==message

@pytest.mark.parametrize('action',['--apply','--restore'])
@pytest.mark.parametrize('source',['option','environment'])
def test_approval_state_root(catalog,tmp_path,monkeypatch,capsys,action,source):
    from scripts import colab_runner_repin as tool
    monkeypatch.setattr(tool,'DEFAULT_ROOT',tmp_path/'default')
    monkeypatch.delenv('CASTLE_COLAB_ROOT',raising=False)
    backup=tmp_path/'bundles-r29.backup-original'
    if action=='--restore':shutil.copytree(catalog,backup)
    before=inventory(catalog)
    args=['--catalog',str(catalog),action]+([str(backup)] if action=='--restore' else [])
    capsys.readouterr()
    assert tool.main(args)==4
    assert capsys.readouterr().err=='Refused. No Colab state at the default location; pass --colab-root.\n'
    assert inventory(catalog)==before and backup.exists()==(action=='--restore')
    assert not list(tmp_path.glob('bundles-r29.*-*Z'))
    monkeypatch.setenv('CASTLE_COLAB_ROOT','')
    assert tool.main(args)==4
    svc=ColabService(tmp_path/'busy')
    with svc.db() as db:db.execute('INSERT INTO jobs VALUES (?,?,?,?,?)',(oid(),'a','acct','hash','{"phase":"queued"}'))
    monkeypatch.setenv('CASTLE_COLAB_ROOT',str(svc.root))
    assert tool.main(args)==4
    assert inventory(catalog)==before
    if source=='environment':monkeypatch.setenv('CASTLE_COLAB_ROOT',str(tmp_path/'explicit'))
    else:args.extend(['--colab-root',str(tmp_path/'explicit')])
    assert tool.main(args)==0
    assert (not backup.exists() if action=='--restore' else inventory(catalog)!=before)

def test_default_root_uses_data_home(tmp_path,monkeypatch):
    import runpy,sys
    monkeypatch.setattr(sys,'path',list(sys.path))
    monkeypatch.setenv('XDG_DATA_HOME',str(tmp_path))
    tool=runpy.run_path(str(ROOT/'scripts/colab_runner_repin.py'))
    assert tool['DEFAULT_ROOT']==tmp_path/'web-comfyui/colab'

def test_round_trip(catalog,tmp_path,capsys):
    before=inventory(catalog)
    mapping=tmp_path/'links.json'
    assert cli(catalog,'--emit-mapping',mapping)==0
    assert inventory(catalog)==before and json.loads(mapping.read_text())['links']
    assert cli(catalog,'--apply')==0
    backup,=tmp_path.glob('bundles-r29.backup-*')
    assert inventory(backup)==before
    out=capsys.readouterr().out
    assert str(backup) in out and '--restore' in out and 'No restart needed' in out
    assert cli(catalog,'--check')==0 and capsys.readouterr().out.endswith('MATCH\n')
    assert catalog.stat().st_mode&0o777==0o700
    for path in catalog.iterdir():
        assert path.stat().st_mode&0o777==0o600
        if path.name=='catalog.json':continue
        old=json.loads((backup/path.name).read_text());new=json.loads(path.read_text())
        validate_bundle(new)
        if 'runner_sources' not in old:
            assert before[path.name]==pin(path.read_bytes());continue
        assert len(new['runner_sources'])==7
        for key in ('runner_sources','bundle_sha256'):old.pop(key);new.pop(key)
        assert old==new
    updated=inventory(catalog)
    assert cli(catalog,'--restore',catalog)==5
    assert cli(catalog,'--restore',backup)==0 and inventory(catalog)==before
    replaced,=tmp_path.glob('bundles-r29.replaced-*')
    assert inventory(replaced)==updated

@pytest.mark.parametrize('table',['jobs','work_sessions'])
def test_busy(catalog,tmp_path,table):
    before=inventory(catalog)
    svc=ColabService(tmp_path/'colab')
    with svc.db() as db:
        if table=='jobs':db.execute('INSERT INTO jobs VALUES (?,?,?,?,?)',(oid(),'a','acct','hash','{"phase":"cleanup_pending"}'))
        else:db.execute('INSERT INTO work_sessions VALUES (?,?,?)',(oid(),'a','{"phase":"ready"}'))
    assert cli(catalog,'--apply')==cli(catalog,'--restore',catalog)==4
    assert inventory(catalog)==before and not list(tmp_path.glob('bundles-r29.*'))
    with svc.db() as db:
        db.execute('UPDATE '+table+' SET state=?',(json.dumps({'phase':'closed' if table=='work_sessions' else 'completed'}),))
    assert cli(catalog,'--apply')==0

def test_validation_failure(catalog,tmp_path,monkeypatch):
    from scripts import colab_runner_repin as tool
    before=inventory(catalog)
    monkeypatch.setattr(tool,'mismatches',lambda *_:['changed.py'])
    assert cli(catalog,'--apply')==5
    assert inventory(catalog)==before and not list(tmp_path.glob('bundles-r29.*'))

def test_rollback(catalog,tmp_path,monkeypatch):
    from scripts import colab_runner_repin as tool
    before=inventory(catalog);rename=Path.rename
    def fail_second(path,dest):
        if '.new-' in path.name:raise OSError('swap failed')
        return rename(path,dest)
    monkeypatch.setattr(tool.Path,'rename',fail_second)
    assert cli(catalog,'--apply')==5
    assert inventory(catalog)==before and not list(tmp_path.glob('bundles-r29.*'))

def test_missing_links_warn(catalog,capsys):
    assert cli(catalog,'--apply')==0
    assert 'measurements' in capsys.readouterr().err
    assert cli(catalog)==0

def test_journal_mapping_version(tmp_path,bundle,monkeypatch):
    from compute_parity import measurement_mapping as mapping
    from compute_parity.hosted_estimates import measurement_from_journal
    source=bundle['bundle_sha256']
    monkeypatch.setattr(mapping,'sources',lambda _: {source:{'version':'runner-repin-v1.0.0'}})
    journal=Journal(tmp_path/'journal.sqlite3');rid=oid()
    journal.reserve('a',rid,'local','account',bundle['case_id'],'identity',{'unit':'local','amount':0})
    journal.update('a',rid,state='completed',bundle_sha256=source,completed_at=1000,wall_seconds=1)
    target=seal({**bundle,'runner_sources':{'worker.py':pin(b'new')}})
    assert measurement_from_journal(journal.path,'a',target)['mapping_version']=='runner-repin-v1.0.0'

def test_ordinary_unreadable_catalog(host,monkeypatch):
    svc,bridge,catalog,body=host
    original=Path.exists
    monkeypatch.setattr(Path,'exists',lambda path:False if path==catalog else original(path))
    monkeypatch.setattr(Path,'lstat',Mock(side_effect=PermissionError))
    monkeypatch.setattr(Path,'iterdir',Mock(side_effect=PermissionError))
    with pytest.raises(ColabError,match='找不到已驗證的模型目錄'):svc._submit('a',body)
    bridge.assert_not_called()
