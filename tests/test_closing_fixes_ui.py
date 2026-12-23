"""Both preference handlers must enforce preview access on changed overrides."""
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize('route',['console','compute'])
def test_voice_preview_preferences(tmp_path,monkeypatch,route):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/'webui'))
    import compute_web,server
    from provider_console import ProviderConsole

    runtime=SimpleNamespace(actor_context=lambda *_:None)
    console=ProviderConsole(tmp_path,runtime,{'email':'member@example.invalid','role':'member'},None)
    monkeypatch.setattr(console,'snapshot',lambda db:{'connections':[{'provider':'colab','use_enabled':True,'can_enable':True}]})
    web=SimpleNamespace(user=console.user,owner=console.owner,preferences=console.prefs)
    monkeypatch.setattr(compute_web,'ComputeWeb',lambda *_:web)

    def save(overrides):
        replies=[]
        body={'default_placement':None,'feature_placements':overrides}
        handler=SimpleNamespace(path='/api/compute/preferences',require_auth=lambda:True,origin_allowed=lambda:True,
            read_provider_json=lambda _:body,_provider_console=lambda:console,
            send_json=lambda payload,status=200,**kwargs:replies.append((status,payload)))
        if route=='console':server.Handler._handle_provider_console(handler,'POST')
        else:server.Handler.api_compute(handler,handler.path,True)
        return replies.pop()

    voice={'voice-speak':'colab'}
    status,result=save({'text2img':'colab',**voice})
    assert status==403
    assert result['error']['code']=='preview_admin_only'
    assert console.prefs.get(console.owner)['revision']==0
    assert save({'text2img':'colab'})[0]==200
    console.user['role']='admin'
    assert save(voice)[0]==200
    console.user['role']='member'
    status,result=save({**voice,'text2img':'colab'})
    assert status==200 and result['feature_placements']=={**voice,'text2img':'colab'}
