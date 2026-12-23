from pathlib import Path
import importlib.util
import json
import sys
import types
from email.message import Message
import urllib.error

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location('workflow_library', ROOT / 'webui/workflow_library.py')
if spec is None or spec.loader is None:
    raise ImportError("Cannot load fixture module for test_workflow_library")
library = importlib.util.module_from_spec(spec)
spec.loader.exec_module(library)


def test_catalog_keeps_private_saved_files_out(tmp_path):
    workflows = tmp_path / 'workflows'
    workflows.mkdir()
    graph = {'nodes': [{'id': 1, 'type': 'KSampler'}], 'links': []}
    (workflows / 'public.json').write_text(json.dumps(graph))
    saved = workflows / 'user-saved'; saved.mkdir()
    (saved / 'personal.json').write_text(json.dumps(graph))
    (workflows / 'metadata.json').write_text('{"notes":"not a graph"}')
    entries = library.catalog(tmp_path)
    assert len(entries) == 1
    assert entries[0]['title'] == 'public'
    assert entries[0]['node_types'] == ['KSampler']


def test_catalog_does_not_follow_symlinks(tmp_path):
    workflows = tmp_path / 'workflows'; workflows.mkdir()
    outside = tmp_path / 'private.json'; outside.write_text('{"nodes":[],"links":[]}')
    (workflows / 'symlink.json').symlink_to(outside)
    assert library.catalog(tmp_path) == []


def test_reference_only_cannot_be_downloaded(tmp_path):
    path = tmp_path / 'manifests/community_workflows/catalog.json'
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({'workflows': [{'id': 'reference', 'title': 'Reference', 'distribution': 'links-only'}]}))
    assert library.catalog(tmp_path)[0]['available'] is False
    import pytest
    with pytest.raises(ValueError):
        library.selected('reference', tmp_path)


def test_missing_nodes_excludes_frontend_notes():
    assert library.missing_nodes({'node_types': ['Note', 'Reroute', 'KSampler', 'Unknown']}, {'KSampler': {}}) == ['Unknown']


def test_subgraph_dependencies_expand_and_models_ignore_private_paths():
    graph = {'nodes': [{'id': 1, 'type': 'subgraph-id'}], 'definitions': {'subgraphs': [
        {'id': 'subgraph-id', 'nodes': [
            {'type': 'KSampler'},
            {'type': 'UNETLoader', 'widgets_values': ['example/model.safetensors']},
            {'type': 'VAELoader', 'widgets_values': ['/home/example/private.safetensors']},
            {'type': 'LoraLoader', 'widgets_values': ['../outside.safetensors']},
        ]},
        {'id': 'unused', 'nodes': [{'type': 'UnusedCustomNode'}]},
    ]}}
    details = library.graph_details(graph)
    assert 'subgraph-id' not in details['node_types']
    assert 'UnusedCustomNode' not in details['node_types']
    assert library.missing_nodes(details, {'KSampler': {}, 'UNETLoader': {}, 'VAELoader': {}, 'LoraLoader': {}}) == []
    assert library.graph_models(graph) == [{'name': 'example/model.safetensors', 'node_type': 'UNETLoader', 'directory_hint': 'diffusion_models'}]


@pytest.mark.parametrize('kind', ['workflow>missing', 'workflow/missing', '11111111-1111-1111-1111-111111111111'])
def test_unresolved_group_cannot_be_advertised_as_available_or_dependency_complete(tmp_path, kind):
    workflows = tmp_path / 'workflows'
    workflows.mkdir()
    graph = {'nodes': [{'id': 1, 'type': kind}], 'links': []}
    (workflows / 'broken.json').write_text(json.dumps(graph))
    assert library.catalog(tmp_path) == []
    with pytest.raises(ValueError, match='group|subgraph'):
        library.dependency_checks({'node_types': [kind]}, graph, {kind: {}})


def test_recursive_subgraph_is_rejected_instead_of_empty_inventory():
    graph = {'nodes': [{'type': 'sub'}], 'definitions': {'subgraphs': [
        {'id': 'sub', 'nodes': [{'type': 'sub'}]},
    ]}}
    with pytest.raises(ValueError, match='Recursive subgraph'):
        library.graph_details(graph)


def test_npnet_model_path_is_an_unchecked_dependency_even_when_node_exists():
    graph = {'nodes': [{'type': 'NPNetGoldenNoise', 'widgets_values': ['[local path removed]']}]}
    result = library.dependency_checks({'node_types': ['NPNetGoldenNoise']}, graph, {'NPNetGoldenNoise': {}})
    assert result['dependency_status'] == 'partial'
    assert result['model_checks_unknown'] == 1
    assert result['gpu_tested'] is False


@pytest.mark.parametrize('metadata', [
    {'extra': None, 'definitions': None},
    {'extra': {'groupNodes': None}, 'definitions': {'subgraphs': None}},
])
def test_frontend_null_metadata_preserves_dependency_checks(metadata):
    graph = {'nodes': [{'id': 1, 'type': 'KSampler'}], 'links': [], **metadata}
    assert library.graph_details(graph)['node_types'] == ['KSampler']
    assert library.dependency_checks({}, graph, {})['missing_nodes'] == ['KSampler']


@pytest.mark.parametrize('metadata', [{'extra': []}, {'definitions': False}, {'definitions': {'subgraphs': 0}}])
def test_invalid_falsey_metadata_still_rejected(metadata):
    with pytest.raises(ValueError, match='metadata|definitions'):
        library.graph_details({'nodes': [], 'links': [], **metadata})


def test_dependency_checks_use_graph_when_manifest_omits_nested_nodes():
    graph = {'nodes': [{'type': 'sub'}], 'definitions': {'subgraphs': [
        {'id': 'sub', 'nodes': [{'type': 'KSampler'}, {'type': 'CustomNestedNode'}]},
    ]}}
    checks = library.dependency_checks({'node_types': ['KSampler']}, graph, {'KSampler': {}})
    assert checks['missing_nodes'] == ['CustomNestedNode']
    assert checks['dependency_status'] == 'missing'


def test_every_published_source_review_has_exact_pin_and_safe_summary():
    entries = [e for e in library.catalog(include_discovered=False) if e.get('source_review')]
    assert len(entries) == 233
    assert sum(e['source_review']['topology_status'] == 'fail' for e in entries) == 22
    assert sum(not e['source_review']['import_format_supported'] for e in entries) == 11
    assert sum(bool(e['source_review']['catalog_missing_active_node_types']) for e in entries) == 11
    assert sum(bool(e['source_review']['catalog_inactive_node_types']) for e in entries) == 31
    assert sum(bool(e['source_review']['implicit_model_selector_count']) for e in entries) == 19
    for entry in entries:
        review = entry['source_review']
        assert review['source_sha256'] == entry['upstream_sha256']
        assert review['source_commit'] in entry['upstream_url']
        assert review['gpu_tested'] is False
        assert review['scope'] == 'pinned-upstream-source'
        assert 'widgets_values' not in json.dumps(review)
        if not entry['available']:
            assert entry['node_inventory_basis'] == 'pinned-source-active-nodes'


@pytest.mark.parametrize('change', ['hash', 'commit', 'id'])
def test_source_review_never_applies_to_changed_source(change):
    import copy
    data = json.loads((ROOT / 'manifests/community_workflows/catalog.json').read_text())
    entry = copy.deepcopy(data['workflows'][0])
    source = copy.deepcopy(data['sources'][entry['source']])
    if change == 'hash':
        entry['upstream_sha256'] = '0' * 64
    elif change == 'commit':
        source['commit'] = '0' * 40
    else:
        entry['id'] += '-unknown'
    library.apply_source_review(entry, source, library.source_reviews(ROOT))
    assert 'source_review' not in entry


def test_source_review_missing_or_invalid_reports_do_not_break_catalog(tmp_path):
    path = tmp_path / 'docs/workflow-audit/workflows-audit-20261110.json'
    assert library.source_reviews(tmp_path) == {}
    path.parent.mkdir(parents=True)
    path.write_text('{invalid')
    assert library.source_reviews(tmp_path)['dseditor'][0] == {}


def test_routes_authenticate_before_reading(monkeypatch):
    class Handler:
        def require_auth(self): return False
        def read_json(self): raise AssertionError('body must not be read')
    monkeypatch.setattr(library, 'catalog', lambda: (_ for _ in ()).throw(AssertionError('must not list')))
    assert library.handle_get(Handler(), '/api/workflow-library', '')
    assert library.handle_post(Handler(), '/api/workflow-library/open')


def test_open_only_saves_catalog_graph_never_queues(monkeypatch):
    calls = []
    def request(path, payload=None, method=None):
        calls.append((path, payload, method))
        return {'KSampler': {}} if path == '/object_info' else {}
    module = types.ModuleType('workflow_test_server'); module.request_json = request
    monkeypatch.setitem(sys.modules, module.__name__, module)
    class Handler:
        def require_auth(self): return True
        def require_operator(self): return True
        def read_json(self): return {'id': 'safe', 'graph': {'do-not-trust': True}}
        def send_json(self, body, status=200): self.body, self.status = body, status
    Handler.__module__ = module.__name__
    graph = {'nodes': [{'id': 1, 'type': 'KSampler'}], 'links': []}
    monkeypatch.setattr(library, 'selected', lambda _: ({'id': 'safe', 'format': 'visual', 'node_types': ['KSampler']}, graph))
    handler = Handler(); library.handle_post(handler, '/api/workflow-library/open')
    assert handler.status == 200
    assert calls[1][0].startswith('/userdata/workflows%2Fwebui-library%2Fsafe-')
    assert calls[1][1] == graph
    assert calls[1][2] == 'POST'
    assert all(path != '/prompt' for path, _, _ in calls)
    assert handler.body['already_imported'] is False
    assert handler.body['dependency_status'] == 'present'
    assert handler.body['gpu_tested'] is False


def object_loader(field, choices):
    return {'input': {'required': {field: [choices]}}}


def test_loader_widget_positions_connections_and_private_values():
    graph = {'nodes': [
        {'type': 'CheckpointLoader', 'widgets_values': ['config.yaml', 'base.safetensors']},
        {'type': 'DualCLIPLoader', 'widgets_values': ['stale.safetensors', 'actual.safetensors'],
         'inputs': [{'name': 'clip_name1', 'link': 14}]},
        {'type': 'CLIPVisionLoader', 'widgets_values': ['vision.safetensors']},
        {'type': 'UpscaleModelLoader', 'widgets_values': ['upscaler.pth']},
        {'type': 'VAELoader', 'widgets_values': ['/home/example/private.safetensors']},
    ]}
    models = library.graph_models(graph)
    assert [row['name'] for row in models] == ['base.safetensors', 'actual.safetensors', 'vision.safetensors', 'upscaler.pth']
    assert all('input' not in row and 'widgets_values' not in row for row in models)
    api = {'1': {'class_type': 'UNETLoader', 'inputs': {'unet_name': ['2', 0]}},
           '2': {'class_type': 'VAELoader', 'inputs': {'vae_name': 'pixel_space'}}}
    assert library.graph_models(api) == [{'name': 'pixel_space', 'node_type': 'VAELoader', 'directory_hint': 'vae'}]


def test_dependency_inventory_distinguishes_missing_known_and_unknown_models():
    graph = {'nodes': [
        {'type': 'UNETLoader', 'widgets_values': ['unet/family/model.safetensors']},
        {'type': 'DualCLIPLoader', 'widgets_values': ['clip\\encoder.safetensors', 'missing.safetensors']},
        {'type': 'VAELoader', 'widgets_values': ['stale.safetensors'], 'inputs': [{'name': 'vae_name', 'link': 4}]},
        {'type': 'CustomModelLoader', 'widgets_values': ['never-echo-this.safetensors']},
    ]}
    info = {
        'UNETLoader': object_loader('unet_name', ['diffusion_models/family/model.safetensors']),
        'DualCLIPLoader': {'input': {'required': {'clip_name1': [['encoder.safetensors']],
                                                 'clip_name2': [['other.safetensors']]}}},
        'VAELoader': object_loader('vae_name', ['stale.safetensors']),
        'CustomModelLoader': {},
    }
    entry = {**library.graph_details(graph), 'models': [{'name': 'untrusted_manifest_note.safetensors'}]}
    result = library.dependency_checks(entry, graph, info)
    assert result == {
        'missing_nodes': [],
        'missing_models': [{'name': 'missing.safetensors', 'node_type': 'DualCLIPLoader', 'directory_hint': 'text_encoders'}],
        'models_checked': 3, 'model_checks_unknown': 2,
        'dependency_status': 'missing', 'gpu_tested': False,
    }
    assert 'never-echo-this' not in json.dumps(result)
    assert 'untrusted_manifest_note' not in json.dumps(result)


def test_model_matching_keeps_subdirectories_distinct_and_supports_optional_fields():
    graph = {'nodes': [{'type': 'LoraLoader', 'widgets_values': ['portraits/style.safetensors']}]}
    info = {'LoraLoader': {'input': {'optional': {'lora_name': [['landscapes/style.safetensors']]}}}}
    result = library.dependency_checks(library.graph_details(graph), graph, info)
    assert result['models_checked'] == 1
    assert result['missing_models'][0]['name'] == 'portraits/style.safetensors'
    info['LoraLoader']['input']['optional']['lora_name'] = [['models/loras/portraits/style.safetensors']]
    assert library.dependency_checks(library.graph_details(graph), graph, info)['dependency_status'] == 'present'


@pytest.mark.parametrize('choices, expected', [([], 'missing'), ('STRING', 'partial'), ([1, 2], 'partial')])
def test_empty_enumeration_is_missing_but_unsupported_schema_is_unknown(choices, expected):
    graph = {'1': {'class_type': 'VAELoader', 'inputs': {'vae_name': 'example.safetensors'}}}
    result = library.dependency_checks(library.graph_details(graph), graph, {'VAELoader': object_loader('vae_name', choices)})
    assert result['dependency_status'] == expected
    assert result['models_checked'] == (1 if expected == 'missing' else 0)
    assert result['model_checks_unknown'] == (0 if expected == 'missing' else 1)


def test_missing_loader_counts_node_and_unchecked_model_without_exposing_paths():
    graph = {'nodes': [{'type': 'UNETLoader', 'widgets_values': ['/private/model.safetensors']}]}
    result = library.dependency_checks(library.graph_details(graph), graph, {})
    assert result['missing_nodes'] == ['UNETLoader']
    assert result['missing_models'] == []
    assert result['model_checks_unknown'] == 1
    assert result['dependency_status'] == 'missing'
    assert '/private/' not in json.dumps(result)


@pytest.mark.parametrize('section', ['required', 'optional'])
@pytest.mark.parametrize('descriptor,status,checked', [
    ([['upscaler.pth']], 'present', 1),
    (['COMBO', {'options': ['upscaler.pth']}], 'present', 1),
    (['COMBO', {'options': ['other.pth']}], 'missing', 1),
    (['COMBO', {'options': []}], 'missing', 1),
    (['COMBO'], 'partial', 0),
    (['COMBO', {}], 'partial', 0),
    (['COMBO', {'options': 'upscaler.pth'}], 'partial', 0),
    (['COMBO', {'options': [None]}], 'partial', 0),
])
def test_legacy_and_v3_combo_inventory(section, descriptor, status, checked):
    graph = {'1': {'class_type': 'UpscaleModelLoader', 'inputs': {'model_name': 'upscaler.pth'}}}
    info = {'UpscaleModelLoader': {'input': {section: {'model_name': descriptor}}}}
    result = library.dependency_checks(library.graph_details(graph), graph, info)
    assert result['dependency_status'] == status
    assert result['models_checked'] == checked
    assert result['model_checks_unknown'] == 1 - checked
    assert result['gpu_tested'] is False


def test_checked_catalog_uses_one_inventory_response_and_actual_graph_selections(tmp_path, monkeypatch):
    workflows = tmp_path / 'workflows'
    workflows.mkdir()
    for name in ('one', 'two'):
        (workflows / (name + '.json')).write_text(json.dumps({'nodes': [
            {'type': 'CheckpointLoaderSimple', 'widgets_values': ['base.safetensors']},
        ]}))
    original_catalog = library.catalog
    monkeypatch.setattr(library, 'catalog', lambda **kwargs: original_catalog(tmp_path, **kwargs))
    calls = []
    def request(path):
        calls.append(path)
        return {'CheckpointLoaderSimple': object_loader('ckpt_name', ['base.safetensors'])}
    module = types.ModuleType('workflow_inventory_server')
    module.request_json = request
    monkeypatch.setitem(sys.modules, module.__name__, module)
    class Handler:
        def require_auth(self): return True
        def send_json(self, body, status=200, **kwargs): self.body, self.status = body, status
    Handler.__module__ = module.__name__
    handler = Handler()
    library.handle_get(handler, '/api/workflow-library', 'check=1')
    assert calls == ['/object_info']
    assert handler.body['connection'] == {'checked': True, 'connected': True}
    assert len(handler.body['items']) == 2
    assert all(row['models_checked'] == 1 and row['dependency_status'] == 'present' for row in handler.body['items'])
    calls.clear()
    library.handle_get(handler, '/api/workflow-library', '')
    assert not calls
    assert all('models_checked' not in row for row in handler.body['items'])


def open_handler(monkeypatch, request, graph=None):
    module = types.ModuleType('workflow_repeat_server')
    module.request_json = request
    monkeypatch.setitem(sys.modules, module.__name__, module)
    class Handler:
        def require_auth(self): return True
        def require_operator(self): return True
        def read_json(self): return {'id': 'safe'}
        def send_json(self, body, status=200): self.body, self.status = body, status
    Handler.__module__ = module.__name__
    graph = graph or {'nodes': [{'id': 1, 'type': 'KSampler'}], 'links': []}
    monkeypatch.setattr(library, 'selected', lambda _: ({'id': 'safe', **library.graph_details(graph)}, graph))
    return Handler(), graph


@pytest.mark.parametrize('same', [True, False])
def test_repeat_import_compares_saved_graph_and_never_overwrites(monkeypatch, same):
    calls = []
    graph = {'nodes': [{'id': 1, 'type': 'KSampler'}], 'links': []}
    def request(path, payload=None, method=None):
        calls.append((path, payload, method))
        if path == '/object_info':
            return {'KSampler': {}}
        if method == 'POST':
            raise urllib.error.HTTPError('https://private.invalid/ignored', 409, 'private detail', {}, None)
        return dict(reversed(list(graph.items()))) if same else {'nodes': [], 'links': []}
    handler, _ = open_handler(monkeypatch, request, graph)
    library.handle_post(handler, '/api/workflow-library/open')
    assert handler.status == (200 if same else 409)
    if same:
        assert handler.body['already_imported'] is True
    else:
        assert handler.body['ok'] is False
    assert len(calls) == 3
    assert calls[1][0].endswith('?overwrite=false')
    assert calls[2][0] == calls[1][0].split('?')[0]
    assert calls[2][1:] == (None, None)
    assert sum(method == 'POST' for _, _, method in calls) == 1
    assert all('/prompt' not in path and 'overwrite=true' not in path for path, _, _ in calls)
    assert 'private detail' not in json.dumps(handler.body)


@pytest.mark.parametrize('error', [ValueError('private upstream token'),
                                 urllib.error.HTTPError('https://private.invalid', 500, 'private upstream token', Message(), None)])
def test_open_sanitizes_all_upstream_errors(monkeypatch, error):
    def request(*args, **kwargs): raise error
    handler, _ = open_handler(monkeypatch, request)
    library.handle_post(handler, '/api/workflow-library/open')
    assert handler.status == 400 and handler.body['ok'] is False
    assert 'private' not in json.dumps(handler.body)


def test_discovered_provenance_without_owner_does_not_drop_the_library(tmp_path):
    workflows = tmp_path / 'workflows'
    workflows.mkdir()
    graph = {'nodes': [{'id': 1, 'type': 'KSampler'}], 'links': []}
    for name in ('kept', 'blank', 'site', 'owned'):
        (workflows / f'{name}.json').write_text(json.dumps(graph), encoding='utf-8')
    provenance = tmp_path / 'manifests/workflow_coverage/imported_sources.json'
    provenance.parent.mkdir(parents=True)
    provenance.write_text(json.dumps({'records': [
        {'destination': 'workflows/blank.json', 'source_url': None, 'license': 'MIT', 'modifications': ['kept']},
        {'destination': 'workflows/site.json', 'source_url': 'https://example.com', 'license': 'Apache-2.0'},
        {'destination': 'workflows/owned.json', 'source_url': 'https://github.com/Comfy-Org/workflow_templates/blob/abc/templates/x.json', 'license': 'GPL-3.0'},
    ]}), encoding='utf-8')
    entries = {entry['title']: entry for entry in library.catalog(tmp_path)}
    assert set(entries) == {'kept', 'blank', 'site', 'owned'}
    assert entries['kept']['source'] == 'workspace'
    assert entries['blank']['source'] == 'workspace'
    assert entries['blank']['license'] == 'MIT'
    assert entries['blank']['notes'] == ['kept']
    assert entries['site']['source'] == 'workspace'
    assert entries['site']['upstream_url'] == 'https://example.com'
    assert entries['owned']['source'] == 'Comfy-Org'
    assert entries['owned']['license'] == 'GPL-3.0'


def test_shipped_catalog_still_attributes_provenance_owners():
    entries = library.catalog(ROOT)
    assert len(entries) == 248
    assert sum(entry.get('source') == 'Comfy-Org' for entry in entries) == 5


@pytest.mark.parametrize('url', [None, '', '   ', 'https://[broken', [], {}, 7])
def test_invalid_provenance_url_keeps_discovered_graph_and_unrelated_reference(tmp_path, url):
    workflows = tmp_path / 'workflows'
    workflows.mkdir()
    (workflows / 'local.json').write_text(json.dumps({'nodes': [{'id': 1, 'type': 'KSampler'}], 'links': []}))
    provenance = tmp_path / 'manifests/workflow_coverage/imported_sources.json'
    provenance.parent.mkdir(parents=True)
    provenance.write_text(json.dumps({'records': [
        {'destination': 'workflows/local.json', 'source_url': url, 'license': 'MIT'},
    ]}))
    catalog = tmp_path / 'manifests/community_workflows/catalog.json'
    catalog.parent.mkdir(parents=True)
    catalog.write_text(json.dumps({'workflows': [
        {'id': 'reference', 'title': 'Reference', 'upstream_url': url, 'distribution': 'links-only'},
    ]}))
    entries = library.catalog(tmp_path)
    reference = next(row for row in entries if row['id'] == 'reference')
    assert reference['available'] is False
    assert 'local_path' not in reference
    local = next(row for row in entries if row['title'] == 'local')
    assert local['available'] is True and local['source'] == 'workspace'
    assert local['license'] == 'MIT'


def test_non_operator_cannot_read_import_body_or_contact_comfy(monkeypatch):
    class Handler:
        def require_auth(self): return True
        def require_operator(self): return False
        def read_json(self): raise AssertionError('Unauthorized body read')
    monkeypatch.setattr(library, 'selected', lambda *_: pytest.fail('Unauthorized catalog lookup'))
    assert library.handle_post(Handler(), '/api/workflow-library/open')


@pytest.mark.parametrize('path', ['/api/workflow-library', '/api/workflow-library/file'])
@pytest.mark.parametrize('error', [OSError('private-token at /private/runtime/file.json'),
                                 ValueError('private-token in malformed graph')])
def test_get_sanitizes_filesystem_and_parser_errors(monkeypatch, path, error):
    def fail(*args, **kwargs): raise error
    monkeypatch.setattr(library, 'catalog', fail)
    monkeypatch.setattr(library, 'selected', fail)
    class Handler:
        def require_auth(self): return True
        def send_json(self, body, status=200, **kwargs): self.body, self.status = body, status
    handler = Handler()
    library.handle_get(handler, path, 'id=example')
    assert handler.status == 400 and handler.body['ok'] is False
    assert 'private-token' not in json.dumps(handler.body)
    assert '/private/' not in json.dumps(handler.body)


def test_get_preserves_deliberate_reference_only_message(monkeypatch):
    def fail(*args): raise library.LibraryRequestError('參考項目沒有可下載檔案')
    monkeypatch.setattr(library, 'selected', fail)
    class Handler:
        def require_auth(self): return True
        def send_json(self, body, status=200, **kwargs): self.body, self.status = body, status
    handler = Handler()
    library.handle_get(handler, '/api/workflow-library/file', 'id=reference')
    assert handler.body['error'] == '參考項目沒有可下載檔案'
