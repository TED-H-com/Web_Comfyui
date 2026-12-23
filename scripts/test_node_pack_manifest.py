"""Offline installer coverage for the feature catalogue; never import the server."""
import ast
import importlib
import json
from pathlib import Path
import re
import sys

import pytest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'webui'))
EXPECTED_UNCOVERED={'ReActorFaceSwap'}
VOICE_PACKS=[
    ('ComfyUI-F5-TTS','https://github.com/niknah/ComfyUI-F5-TTS','da9776ac5ba04f2d0b837f7dc6d5684499f3ba0b'),
    ('ComfyUI_wav2lip','https://github.com/ShmuelRonen/ComfyUI_wav2lip','11ab9543220e70f72d9af248e42852d709bdef6a'),
]


def _packs():
    entries={}
    for line in (ROOT/'custom_nodes.txt').read_text().splitlines():
        fields=line.partition('#')[0].split()
        if not fields:continue
        assert len(fields) in (2,3),line
        assert fields[0] not in entries,fields[0]
        entries[fields[0]]=fields[1:]
    return entries


def _required_nodes():
    tree=ast.parse((ROOT/'webui/server.py').read_text())
    # Only the side-effect-free product definitions are imported, not HTTP/GPU code.
    factories={}
    for statement in tree.body:
        if isinstance(statement,ast.ImportFrom):
            for alias in statement.names:
                if alias.name in ('feature_definitions','character_feature_definition'):
                    factories[alias.asname or alias.name]=getattr(importlib.import_module(statement.module),alias.name)
    catalogue=next(n.value for n in tree.body if isinstance(n,ast.AnnAssign)
        and isinstance(n.target,ast.Name) and n.target.id=='FEATURES')
    assert isinstance(catalogue,ast.List)
    required=set()
    for feature in catalogue.elts:
        assert isinstance(feature,ast.Dict)
        values=[value for key,value in zip(feature.keys,feature.values)
            if isinstance(key,ast.Constant) and key.value=='requiredNodes']
        assert len(values)==1
        # Evaluate only the node-list expression (including the shared Qwen list).
        names=eval(compile(ast.Expression(values[0]),'<requiredNodes>','eval'),
            {'__builtins__':{'next':next},**factories})
        assert isinstance(names,list) and all(isinstance(name,str) for name in names)
        required.update(names)
    for factory in factories.values():
        features=factory()
        if isinstance(features,dict):features=[features]
        for feature in features:required.update(feature['requiredNodes'])
    assert required
    return required


def test_node_pack_manifest_contract():
    manifest=json.loads((ROOT/'scripts/dev/node_packs.json').read_text())
    assert set(manifest)=={'nodes','uncovered'}
    nodes=manifest['nodes'];uncovered=manifest['uncovered'];packs=_packs()
    assert not set(nodes)&set(uncovered)
    assert _required_nodes()<=set(nodes)|set(uncovered)
    assert set(uncovered)==EXPECTED_UNCOVERED
    assert all(isinstance(reason,str) and reason.strip() for reason in uncovered.values())
    for name,provider in nodes.items():
        if provider['source']=='core':assert provider=={'source':'core'},name
        elif provider['source']=='pack':
            assert set(provider)=={'source','pack'},name
            assert provider['pack'] in packs,(name,provider['pack'])
        else:
            assert provider['source']=='separate',name
            assert set(provider)=={'source','component','note'},name
            assert provider['component'] and provider['note'],name
    for name in ('CastleBreezyVoiceTTS','CastleBreezyVoiceClone'):
        assert nodes[name]['source']=='separate'
        assert nodes[name]['component']=='BreezyVoice'
    for name,entry in packs.items():
        if len(entry)==2:assert re.fullmatch(r'[0-9a-fA-F]{40}',entry[1]),name
    installer=(ROOT/'install.sh').read_text()
    assert re.search(r'while read -r name url pin _; do\n.*?done < "\$REPO_DIR/custom_nodes\.txt"',installer,re.S)


@pytest.mark.parametrize('name,url,pin',VOICE_PACKS)
def test_voice_packs_have_reviewed_pins(name,url,pin):
    assert _packs().get(name)==[url,pin]
