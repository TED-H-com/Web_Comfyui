"""Current catalog and reused-session admission, with real isolated SQLite stores."""
import copy
import json
import uuid
from types import SimpleNamespace

import pytest

from review_r38_fixture import rig as rig, session, submit
from colab_service import ColabError
from compute_parity.contracts import digest
from compute_parity.materials import Materials


def test_indexed_catalog_ignores_unrelated_json_but_checks_listed_bundles(rig):
    r=rig
    catalog=r.root/'compute-parity/bundles-r29'
    before=r.s.sessions.approved_catalog_bundles()
    # Public fixtures are generated locally and have no private material index.
    (catalog/'catalog.json').write_text(json.dumps({'schema_version':1,'materials_sha256':'0'*64,
        'cases':[{'case_id':b['case_id'],'ready':True,'bundle_sha256':b['bundle_sha256']} for b in before]}))
    (catalog/'unrelated-backup.json').write_text('{')
    assert r.s.sessions.approved_catalog_bundles()==before
    (catalog/(before[0]['case_id']+'.json')).unlink()
    with pytest.raises(ColabError):r.s.sessions.approved_catalog_bundles()


@pytest.mark.parametrize('parent',[False,True])
def test_readiness_rejects_the_same_symlinked_catalog_as_admission(rig,parent):
    r=rig;catalog=r.root/'compute-parity/bundles-r29'
    target=catalog.parent if parent else catalog
    moved=r.root/'moved';target.rename(moved);target.symlink_to(moved,target_is_directory=True)
    materials=Materials(SimpleNamespace(),catalog)
    assert materials.catalog()['cases']==[]
    with pytest.raises(ColabError):r.s.sessions.approved_catalog_bundles()


@pytest.mark.parametrize('entry',['open','native'])
def test_old_remote_runner_refuses_new_admission_without_touching_session(rig,entry):
    r=rig;st=session(r)
    r.s.sessions.save(st['id'],uploads=[{'path':'runner/remote_job.py','size':1,'sha256':'0'*64}])
    r.b.calls.clear()
    with pytest.raises(ColabError):
        if entry=='open':r.s.sessions.open(r.owner,r.account)
        else:submit(r)
    assert r.b.calls==[]
    assert r.s.sessions.get(st['id'])['phase']=='ready'
    with r.s.db() as db:assert db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0]==0


def test_unlisted_native_plan_refused_before_journal_and_request_claim(rig):
    r=rig;b=copy.deepcopy(r.bundle)
    b['core']['commit']='0'*40;b.pop('bundle_sha256');b['bundle_sha256']=digest(b)
    rid=str(uuid.uuid4())
    with pytest.raises(ColabError):submit(r,rid=rid,bundle=b)
    assert r.j.get(r.owner,rid) is None
    with r.s.db() as db:assert db.execute('SELECT COUNT(*) FROM request_claims').fetchone()[0]==0


def test_new_native_session_checks_shipped_models_once(rig,monkeypatch):
    r=rig;checks=[];check=r.s.sessions._require_shipped_sources
    def counted():
        checks.append(True)
        return check()
    monkeypatch.setattr(r.s.sessions,'_require_shipped_sources',counted)
    result=submit(r)
    assert result['state']=='running'
    assert checks==[True]


def test_admission_deadline_uses_injected_monotonic_clock(rig):
    r=rig;calls=[]
    def slow_identity(op,kw):
        calls.append(op)
        if op=='account_status':r.t[0]+=9
    r.b.hook=slow_identity
    result=submit(r)
    assert result['state']=='rejected'
    assert calls==['account_status']
    assert not any(op=='runtime_allocate' for op,_ in r.b.calls)
