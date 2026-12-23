"""Top-level document and ordinary asset contracts on synthetic loopback."""
import json
from pathlib import Path
import sys
import threading
from contextlib import closing
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "webui"))
import server


@pytest.mark.parametrize('path', ['/', '/admin', '/admin/', '/static/index.html'])
def test_shell_has_one_frame_policy_and_preserves_html(test_server, path):
    base, opener, _ = test_server

    with opener.open(base + path, timeout=5) as response:
        assert response.status == 200
        assert response.headers.get_content_type() == 'text/html'
        assert response.headers.get_all('X-Frame-Options') == ['DENY']
        assert response.headers.get_all('X-Content-Type-Options') == ['nosniff']
        assert response.headers['Cache-Control'] == 'no-cache'
        assert b'id="statusPill"' in response.read()


@pytest.mark.parametrize('range_value,status', [(None, 200), ('bytes=0-3', 206), ('bytes=999999999-', 416)])
def test_asset_retains_one_nosniff_without_frame_policy(test_server, range_value, status):
    base, opener, _ = test_server
    request = Request(base + '/static/app.js', headers={'Range': range_value} if range_value else {})
    if status == 416:
        with pytest.raises(HTTPError) as caught:
            opener.open(request, timeout=5)
        response = caught.value
    else:
        response = opener.open(request, timeout=5)
    with closing(response):
        assert response.code == status
        assert response.headers.get_all('X-Content-Type-Options') == ['nosniff']
        assert response.headers.get_all('X-Frame-Options') is None
        if status == 206:
            assert len(response.read()) == 4


def test_bound_review_html_has_frame_policy_but_error_json_does_not(tmp_path, monkeypatch):
    monkeypatch.setattr(server, 'AUTH_PATH', tmp_path / 'auth.json')
    monkeypatch.setattr(server, 'USERS_PATH', tmp_path / 'users.json')
    monkeypatch.setattr(server, 'SESSION_STORE_PATH', tmp_path / 'sessions.json')
    monkeypatch.setattr(server, 'CANONICAL_WEB_ORIGIN', '')
    html = '<!doctype html><title>Synthetic Reel review</title>'

    def render(run_id, query):
        assert (run_id, query) == ('fixture-run', 'fixture=bound')
        return {'html': html}

    # Only the renderer is synthetic. The route keeps its normal local session check.
    monkeypatch.setattr(server.castle_orchestrator, 'render_bound_reel_review_page_api', render)
    http = server.CastleThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
    thread = threading.Thread(target=http.serve_forever, daemon=True)
    thread.start()
    try:
        base = f'http://127.0.0.1:{http.server_port}'
        monkeypatch.setattr(server, 'ALLOWED_ORIGIN_HOSTS', {f'127.0.0.1:{http.server_port}'})
        path = base + '/api/orchestrator/runs/fixture-run/review-page'
        opener = build_opener(ProxyHandler({}))
        password = json.dumps({'password': 'synthetic-test-password'}).encode()
        for endpoint in ('setup', 'login'):
            request = Request(base + '/api/auth/' + endpoint, data=password,
                              headers={'Content-Type': 'application/json', 'Origin': base})
            with opener.open(request, timeout=5) as response:
                session = response.headers['Set-Cookie'].split(';', 1)[0]
                assert response.headers.get_all('X-Frame-Options') is None

        with opener.open(Request(path + '?fixture=bound', headers={'Cookie': session}), timeout=5) as response:
            assert response.headers.get_content_type() == 'text/html'
            assert response.headers.get_all('X-Frame-Options') == ['DENY']
            assert response.headers.get_all('X-Content-Type-Options') == ['nosniff']
            assert response.headers['Cache-Control'] == 'private, no-store'
            assert response.read().decode() == html

        with pytest.raises(HTTPError) as caught:
            opener.open(Request(path, headers={'Cookie': session}), timeout=5)
        with closing(caught.value) as response:
            assert response.code == 410
            assert response.headers.get_content_type() == 'application/json'
            assert response.headers.get_all('X-Frame-Options') is None
    finally:
        http.shutdown()
        http.server_close()
        thread.join(timeout=5)
