"""Recorder failure boundaries and a CPU-only, isolated loopback integration run."""
import io
import json
from pathlib import Path
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from scripts import record_demo_compute as recorder


def test_validate_rejects_embedded_and_home_relative_paths():
    home = Path('/') / 'home' / 'alice'
    for value in (f'找不到 GPU queue script：{home}/q.py', f'path={home}/x',
                  f'({home}/x)', f'x:{home}/y', '~/voice-lab/x', '~alice/files'):
        with pytest.raises(ValueError) as error: recorder.validate({'message': value})
        assert str(error.value) == 'Absolute filesystem path at $.message'


def test_validate_machine_literals_in_values_and_keys():
    forbidden = ('renderbox',)
    for value in ('renderbox', 'running on RENDERBOX', 'worker=ReNdErBoX'):
        with pytest.raises(ValueError) as error: recorder.validate({'rows': [value]}, forbidden=forbidden)
        assert str(error.value) == 'Machine-specific value at $.rows[0]'
    with pytest.raises(ValueError) as error: recorder.validate([{'RenderBox': 1}], forbidden=forbidden)
    assert str(error.value) == 'Machine-specific value at $[0].<key>'


def test_validate_accepts_web_references_and_display_text():
    recorder.validate(['/api/compute/preview', '16:9', 'Preview / 試演模式', '本機/雲端',
                       'application/json', '2026/11/14', 'webui/static/app.js'], forbidden=('renderbox',))


def test_record_rejects_short_hostname_before_publication(monkeypatch, tmp_path):
    output = tmp_path / 'recorded.json'
    monkeypatch.setattr(recorder, 'OUTPUT', output)
    monkeypatch.setattr(recorder.socket, 'gethostname', lambda: 'RenderBox.example')
    monkeypatch.setattr(recorder, 'normalize', lambda *a, **k: {'worker': 'renderbox'})
    with pytest.raises(ValueError, match='Machine-specific value'):
        recorder.record()
    assert not output.exists()


def test_child_environment_is_fixed_and_allowlisted(monkeypatch, tmp_path):
    monkeypatch.setattr(recorder.os, 'environ', {'PATH': 'synthetic-path', 'LANG': 'other',
        'LC_ALL': 'other', 'PYTHONPATH': 'untrusted', 'UNRELATED': 'untrusted'})
    env = recorder.child_environment(tmp_path)
    assert set(env) == {'PATH', 'LANG', 'LC_ALL', 'HOME', 'USERPROFILE', 'PYTHONPATH',
        'COMFY_HOME', 'WEB_COMFYUI_DATA_DIR', 'WEB_COMFYUI_CACHE_DIR', 'WEB_COMFYUI_TMP_DIR',
        'XDG_DATA_HOME', 'XDG_CONFIG_HOME', 'XDG_CACHE_HOME', 'CASTLE_COMFY_ADMISSION_LOCK',
        'PYTHONDONTWRITEBYTECODE'}
    assert env['PATH'] == 'synthetic-path'
    assert env['LANG'] == env['LC_ALL'] == 'C.UTF-8'
    assert 'untrusted' not in env.values()
    monkeypatch.setattr(recorder.os, 'environ', {})
    assert recorder.child_environment(tmp_path)['LANG'] == 'C.UTF-8'
    assert 'PATH' not in recorder.child_environment(tmp_path)


@pytest.mark.parametrize('endpoint', ['/api/auth/status', '/api/auth/setup', '/api/auth/login', recorder.ENDPOINTS[0]])
@pytest.mark.parametrize('http_error', [False, True])
def test_record_error_preserves_output(monkeypatch, tmp_path, endpoint, http_error):
    output = tmp_path / 'recorded.json'
    output.write_bytes(b'previous recording\n')
    monkeypatch.setattr(recorder, 'OUTPUT', output)
    class Process:
        def __init__(self, command, **kwargs):
            Path(command[-1]).write_text(json.dumps({'email': 'demo@example.invalid'}))
        def terminate(self): pass
        def wait(self, **kwargs): pass
    class Opener:
        def open(self, request, **kwargs):
            status = 503 if request.full_url.endswith(endpoint) else 200
            if status != 200 and http_error:
                raise recorder.urllib.error.HTTPError(request.full_url, status, 'synthetic error', None, io.BytesIO(b'not JSON'))
            response = io.BytesIO(json.dumps({'configured': False}).encode())
            response.status = status
            return response
    monkeypatch.setattr(recorder.subprocess, 'Popen', Process)
    monkeypatch.setattr(recorder.urllib.request, 'build_opener', lambda *args: Opener())
    with pytest.raises(RuntimeError, match=endpoint):
        recorder.record()
    assert output.read_bytes() == b'previous recording\n'
    assert list(tmp_path.iterdir()) == [output]


def test_record_rejects_redirect_without_following(monkeypatch, tmp_path):
    output = tmp_path / 'recorded.json'
    output.write_bytes(b'previous recording\n')
    monkeypatch.setattr(recorder, 'OUTPUT', output)
    requests = []
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args): pass
        def do_GET(self):
            requests.append(self.path)
            body = json.dumps({'configured': False}).encode()
            self.send_response(302 if self.path == '/api/auth/status' else 200)
            self.send_header('Location', '/redirect-target')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        do_POST = do_GET
    class Process:
        def __init__(self, command, **kwargs):
            Path(command[-1]).write_text(json.dumps({'email': 'demo@example.invalid'}))
            self.server = ThreadingHTTPServer(('127.0.0.1', int(command[-2])), Handler)
            self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
            self.thread.start()
        def terminate(self):
            self.server.shutdown(); self.server.server_close()
        def wait(self, **kwargs): self.thread.join()
    monkeypatch.setattr(recorder.subprocess, 'Popen', Process)
    with pytest.raises(RuntimeError, match='/api/auth/status.*302'):
        recorder.record()
    assert requests == ['/api/auth/status']
    assert output.read_bytes() == b'previous recording\n'


def test_record_refuses_child_outgoing_attempt(monkeypatch, tmp_path):
    output = tmp_path / 'recorded.json'
    output.write_bytes(b'previous recording\n')
    monkeypatch.setattr(recorder, 'OUTPUT', output)
    popen = recorder.subprocess.Popen
    def mark_blocked(command, **kwargs):
        Path(command[-1]).with_suffix('.blocked').write_text('blocked')
        return popen(command, **kwargs)
    monkeypatch.setattr(recorder.subprocess, 'Popen', mark_blocked)
    with pytest.raises(RuntimeError, match='outgoing-connection block was tripped'):
        recorder.record()
    assert output.read_bytes() == b'previous recording\n'


def test_record_replaces_output_atomically(monkeypatch, tmp_path):
    output = tmp_path / 'recorded.json'
    output.write_bytes(b'previous recording\n')
    monkeypatch.setattr(recorder, 'OUTPUT', output)
    replace = recorder.os.replace
    replaced = []
    def check_replace(source, destination):
        assert output.read_bytes() == b'previous recording\n'
        assert Path(source).parent == output.parent
        recorder.validate(json.loads(Path(source).read_text()))
        replaced.append(destination)
        replace(source, destination)
    monkeypatch.setattr(recorder.os, 'replace', check_replace)
    recorder.record()
    assert replaced == [output]
    assert list(tmp_path.iterdir()) == [output]


def test_record_loopback_is_offline_and_reproducible(monkeypatch, tmp_path):
    output = tmp_path / 'recorded.json'
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setenv('HOME', str(home))
    monkeypatch.setattr(recorder, 'OUTPUT', output)
    popen = recorder.subprocess.Popen
    logs = []
    def capture_child(*args, **kwargs):
        process = popen(*args, **kwargs)
        wait = process.wait
        def capture_log(**options):
            status = wait(**options)
            kwargs['stdout'].flush()
            logs.append(Path(kwargs['stdout'].name).read_text())
            return status
        process.wait = capture_log
        return process
    monkeypatch.setattr(recorder.subprocess, 'Popen', capture_child)
    recorder.record()
    first = output.read_bytes()
    result = json.loads(first)
    assert all(entry['status'] == 200 for entry in result.values())
    recorder.validate(result)
    assert set(result) == set(recorder.ENDPOINTS) | set(recorder.preview_requests())
    for key in recorder.preview_requests():
        assert len(result[key]['body']['candidates']) == 5
        assert result[key]['body']['execution_started'] is False
    recorder.record()
    assert output.read_bytes() == first
    assert len(logs) == 2  # record() refuses publication if either child's socket block trips.
    assert all('Demo recorder forbids outgoing connections' not in log for log in logs)
