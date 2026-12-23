"""Synthetic containment, header and validation regressions; no external services."""
import ast
import hashlib
import io
import itertools
import os
from pathlib import Path
import re
import ssl
import time
from types import SimpleNamespace
import urllib.parse

import pytest

from safe_paths import contained_path


def functions(names, namespace):
    source = ast.parse((Path(__file__).resolve().parents[1] / 'webui/server.py').read_text())
    nodes = [n for n in ast.walk(source) if isinstance(n, ast.FunctionDef) and n.name in names]
    assert len(nodes) == len(names)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), '<server-guards>', 'exec'), namespace)
    return namespace


@pytest.mark.parametrize('child', ['child', 'nested/child'])
def test_containment_children(tmp_path, child):
    assert contained_path(tmp_path, str(tmp_path / child)) == str(tmp_path / child)
    assert contained_path(tmp_path, tmp_path / child) == str(tmp_path / child)


def test_containment_relative_configured_root(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert contained_path('configured-root', 'configured-root/child') == str(tmp_path / 'configured-root/child')


@pytest.mark.parametrize('child', ['../outside', '', '\0', 'a\0b'])
def test_containment_invalid(tmp_path, child):
    with pytest.raises(ValueError): contained_path(tmp_path, child)


def test_containment_absolute_sibling_and_symlink(tmp_path):
    root = tmp_path / 'abc'; root.mkdir()
    sibling = tmp_path / 'abcd'; sibling.mkdir()
    (root / 'link').symlink_to(sibling, target_is_directory=True)
    for path in (sibling, sibling / 'child', root / 'link' / 'child'):
        with pytest.raises(ValueError): contained_path(root, path)
    assert contained_path(root, root) == str(root)


def test_email_language_and_linear_rejection():
    valid = functions({'valid_email'}, {'re': re})['valid_email']
    old = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')
    samples = ['a@example.invalid', 'a@...', 'a@x..', 'a@.x.', 'a@x.y', 'a@x', 'a@.x', 'a@x.',
               'a b@x.y', 'a@x.y\n', 'a@x\u2003.y', 'a@@x.y', '', '@x.y', 'a@x.y@z']
    samples += [''.join(x) for size in range(7) for x in itertools.product('a.@ ', repeat=size)]
    for sample in samples: assert valid(sample) == bool(old.fullmatch(sample)), repr(sample)
    started = time.monotonic()
    assert not valid('a@' + '.' * 200_000 + ' ')
    assert time.monotonic() - started < .5


def test_voiceover_rejects_escaping_batch_and_file_symlinks(tmp_path):
    root = tmp_path / 'batches'; root.mkdir()
    outside = tmp_path / 'outside'; outside.mkdir()
    (outside / 'batch.json').write_text('{"outside": true}')
    ns = functions({'voiceover_batch_dir', 'voiceover_read_json', 'voiceover_atomic_write_json'},
        {'Path': Path, 'os': os, 'json': __import__('json'), 'VOICEOVER_ROOT': root,
         'validate_voiceover_batch_id': lambda value: value})
    batch = ns['voiceover_batch_dir']('synthetic'); batch.mkdir()
    ns['voiceover_atomic_write_json'](batch / 'batch.json', {'ok': True})
    assert ns['voiceover_read_json'](batch / 'batch.json', {}) == {'ok': True}
    (root / 'escaped').symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError): ns['voiceover_batch_dir']('escaped')
    (batch / 'manifest.json').symlink_to(outside / 'batch.json')
    with pytest.raises(ValueError): ns['voiceover_read_json'](batch / 'manifest.json', {})
    with pytest.raises(ValueError): ns['voiceover_atomic_write_json'](batch / 'manifest.json', {})
    assert (outside / 'batch.json').read_text() == '{"outside": true}'


def test_colab_write_cannot_follow_parent_outside_root(tmp_path):
    from colab_service import private_write
    root = tmp_path / 'jobs'; root.mkdir()
    outside = tmp_path / 'outside'; outside.mkdir()
    private_write(root / 'job' / 'input.png', b'valid', root=root)
    assert (root / 'job/input.png').read_bytes() == b'valid'
    (root / 'escape').symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError): private_write(root / 'escape/input.png', b'bad', root=root)
    assert not list(outside.iterdir())


def test_runner_keeps_relative_job_artifact_interface(tmp_path, monkeypatch):
    from scripts.colab_remote.remote_job import Runner
    root = tmp_path / 'synthetic-job'; root.mkdir()
    (root / 'source.png').write_bytes(b'synthetic-image')
    runner = object.__new__(Runner); runner.root = Path('synthetic-job')
    runner.state = {'jobs': {'image': {'submission': {'prompt_id': 'synthetic-prompt'}}}}
    monkeypatch.chdir(tmp_path)
    artifact = runner.collect('image', Path('synthetic-job/source.png'), 'image', 7)
    assert artifact == {'path': 'out/image.png', 'size': 15,
        'sha256': hashlib.sha256(b'synthetic-image').hexdigest(), 'kind': 'image', 'seed': 7, 'prompt_id': 'synthetic-prompt'}
    assert (root / artifact['path']).read_bytes() == b'synthetic-image'
    assert runner.collect('image', Path('synthetic-job/out/image.png'), 'image', 7) == artifact


def test_hosted_and_provider_legacy_paths_reject_symlink(tmp_path):
    from hosted_compute import HostedComputeService
    from provider_console import ProviderConsole
    import hashlib
    root = tmp_path / 'hosted'; root.mkdir()
    outside = tmp_path / 'outside'; outside.mkdir()
    service = HostedComputeService(root)
    owner = 'synthetic@example.invalid'
    folder = service._provider(owner, 'runninghub')
    assert folder.is_dir()
    folder.rmdir(); folder.symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError) as error: service._provider(owner, 'runninghub')
    assert error.value.status == 500 and str(error.value) == '本機資料目錄不安全'
    folder.unlink(); inside = root / 'inside'; inside.mkdir(); folder.symlink_to(inside, target_is_directory=True)
    with pytest.raises(ValueError) as error: service._provider(owner, 'runninghub')
    assert error.value.status == 500
    console = object.__new__(ProviderConsole); console.root = tmp_path; console.owner = owner
    legacy = tmp_path / 'hosted-compute' / hashlib.sha256(owner.encode()).hexdigest()
    legacy.mkdir(parents=True); (legacy / 'runninghub').symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError): console._legacy_path('runninghub')


def test_guards_accept_data_roots_reached_through_a_symlink(tmp_path):
    """A data disk behind a symlinked folder is a supported layout, not an escape."""
    from colab_service import private_write
    from hosted_compute import HostedComputeService
    real = tmp_path / 'data-disk'; real.mkdir()
    link = tmp_path / 'home-link'; link.symlink_to(real, target_is_directory=True)
    service = HostedComputeService(link / 'hosted')
    folder = service._provider('synthetic@example.invalid', 'runninghub')
    job = service._job_path(folder, '00000000-0000-4000-8000-000000000001')
    assert job.is_dir() and job == service._job_path(folder, '00000000-0000-4000-8000-000000000001')
    assert os.path.realpath(job).startswith(os.path.realpath(real / 'hosted') + os.sep)
    root = link / 'batches'; (real / 'batches').mkdir()
    ns = functions({'voiceover_batch_dir', 'voiceover_read_json', 'voiceover_atomic_write_json'},
        {'Path': Path, 'os': os, 'json': __import__('json'), 'VOICEOVER_ROOT': root,
         'validate_voiceover_batch_id': lambda value: value})
    batch = ns['voiceover_batch_dir']('synthetic'); batch.mkdir()
    ns['voiceover_atomic_write_json'](root / 'synthetic/batch.json', {'ok': True})
    assert ns['voiceover_read_json'](batch / 'batch.json', {}) == {'ok': True}
    assert (real / 'batches/synthetic/batch.json').is_file()
    private_write(link / 'colab/job/input.png', b'valid', root=link / 'colab')
    assert (real / 'colab/job/input.png').read_bytes() == b'valid'
    outside = tmp_path / 'outside'; outside.mkdir()
    (real / 'batches/escaped').symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError): ns['voiceover_batch_dir']('escaped')


def test_drive_import_checks_destination_before_fetch(tmp_path):
    root = tmp_path / 'input'; root.mkdir()
    outside = tmp_path / 'outside'; outside.write_bytes(b'untouched')
    fetched = []
    class Response(io.BytesIO): pass
    ns = functions({'import_google_drive_file'}, {'Path': Path, 'COMFY_INPUT': root,
        'google_drive_file_meta': lambda _: {'name': 'demo.mp4', 'mimeType': 'video/mp4'},
        'staged_input_name': lambda *_: 'demo.mp4', 'CRAWL_VIDEO_EXTS': {'.mp4'},
        'MAX_FETCH_BYTES': 100, 'FETCH_TIMEOUT_SECONDS': 1, 'STREAM_CHUNK_SIZE': 10,
        'GOOGLE_DRIVE_API': 'https://drive.example.invalid', 'google_access_token': lambda: 'synthetic',
        'urllib': SimpleNamespace(parse=urllib.parse, request=SimpleNamespace(Request=lambda *a, **k: None,
            urlopen=lambda *a, **k: fetched.append(True) or Response(b'valid')))})
    assert ns['import_google_drive_file']('synthetic', 'video')['filename'] == 'demo.mp4'
    assert (root / 'demo.mp4').read_bytes() == b'valid'
    (root / 'demo.mp4').unlink(); (root / 'demo.mp4').symlink_to(outside)
    with pytest.raises(ValueError): ns['import_google_drive_file']('synthetic', 'video')
    assert len(fetched) == 1 and outside.read_bytes() == b'untouched'


def test_thumbnail_accepts_configured_scene_root_and_rejects_escape(tmp_path):
    scenes = tmp_path / 'configured-scenes'; scenes.mkdir()
    scene = scenes / 'synthetic.png'; scene.write_bytes(b'synthetic-image')
    outside = tmp_path / 'outside.png'; outside.write_bytes(b'outside')
    (scenes / 'escaped.png').symlink_to(outside)
    cache = tmp_path / 'cache'
    ns = functions({'wardrobe_thumbnail_cache_path'}, {'Path': Path, 'os': os, 'hashlib': hashlib,
        'CHARACTER_LOCAL_ASSET_ROOT': tmp_path / 'characters', 'WARDROBE_ROOT': tmp_path / 'wardrobe',
        'ANIME_SCENE_ROOT': scenes, 'WARDROBE_THUMB_ROOT': cache})
    target = ns['wardrobe_thumbnail_cache_path'](scene)
    assert target.parent == cache and target.suffix == '.png'
    assert ns['wardrobe_thumbnail_cache_path'](scenes / 'missing.png') is None
    assert ns['wardrobe_thumbnail_cache_path'](scenes / 'escaped.png') is None


def test_redirect_header_strips_control_characters():
    ns = functions({'handle_legacy_entrypoint'}, {'CANONICAL_WEB_ORIGIN': 'https://canonical.example.invalid',
        'LEGACY_WEB_HOSTS': {'legacy.example.invalid'}, 'urllib': SimpleNamespace(parse=urllib.parse), 're': re})
    headers = []
    handler = SimpleNamespace(web_hostname=lambda: 'legacy.example.invalid', command='GET',
        path='/valid?q=1', send_response=lambda status: headers.append(('status', status)),
        send_header=lambda name, value: headers.append((name, value)), end_headers=lambda: None)
    assert ns['handle_legacy_entrypoint'](handler)
    assert ('Location', 'https://canonical.example.invalid/valid?q=1') in headers
    headers.clear(); handler.path = '/valid?q=\x01danger\x7f'
    assert ns['handle_legacy_entrypoint'](handler)
    assert ('Location', 'https://canonical.example.invalid/valid?q=danger') in headers


def test_client_tls_context_has_explicit_floor(monkeypatch):
    import hosted_compute_http as transport
    contexts = []
    class Socket:
        def settimeout(self, *_): pass
        def connect(self, *_): pass
        def close(self): pass
    class Context:
        minimum_version = None
        def wrap_socket(self, raw, **_):
            contexts.append(self)
            assert self.minimum_version == ssl.TLSVersion.TLSv1_2
            raise transport.TransportError('synthetic stop after TLS policy')
    monkeypatch.setattr(transport.ssl, 'create_default_context', Context)
    monkeypatch.setattr(transport.socket, 'socket', lambda *_: Socket())
    monkeypatch.setattr(transport, '_resolve', lambda *_: (2, 1, 0, '', ('127.0.0.1', 0)))
    with pytest.raises(transport.TransportError): transport.HTTPS().request('GET', 'https://synthetic.example.invalid/')
    assert len(contexts) == 1


def test_view_http_rejects_traversal_and_keeps_valid_bytes(test_server):
    import urllib.error
    import urllib.request
    base, opener, cookie = test_server
    directory = test_server.root / 'comfy' / 'input'; directory.mkdir(parents=True, exist_ok=True)
    (directory / 'synthetic.wav').write_bytes(b'synthetic-audio')
    headers = {'Cookie': cookie}
    query = urllib.parse.urlencode({'filename': 'synthetic.wav', 'type': 'input'})
    with opener.open(urllib.request.Request(base + '/api/view?' + query, headers=headers), timeout=10) as response:
        assert response.status == 200 and response.read() == b'synthetic-audio'
    for name, subfolder in [('../synthetic.wav', ''), ('synthetic.wav', '..')]:
        query = urllib.parse.urlencode({'filename': name, 'subfolder': subfolder, 'type': 'input'})
        with pytest.raises(urllib.error.HTTPError) as error:
            opener.open(urllib.request.Request(base + '/api/view?' + query, headers=headers), timeout=10)
        assert error.value.code == 400
