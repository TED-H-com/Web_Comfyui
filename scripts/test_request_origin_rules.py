"""Socket-free request-origin and sign-in boundary regressions."""
import hashlib
import ipaddress
import io
import json
import threading
from unittest.mock import Mock

import pytest
import server


EMAIL = 'pending@example.test'
ACCESS_HEADERS = {'Cf-Access-Authenticated-User-Email': EMAIL, 'Cookie': 'CF_Authorization=fixture-assertion'}


def handler(headers=None, lane='local', peer='127.0.0.1', path='/api/auth/login'):
    h = object.__new__(server.Handler)
    h.headers = headers or {}
    h.client_address = (peer, 12345) if peer else None
    h.path = path
    h.request_lane = lambda: lane
    h.current_user = lambda: None
    h.read_json = lambda: {'password': 'fixture-password'}
    h.is_orchestrator_service_authenticated = lambda: False
    h.handle_legacy_entrypoint = lambda: False
    h.status = None
    h.response_headers = {}
    h.wfile = io.BytesIO()
    h.send_response = lambda status: setattr(h, 'status', status)
    h.send_header = lambda name, value: h.response_headers.__setitem__(name, str(value))
    h.end_headers = lambda: None
    return h


def body(h):
    return json.loads(h.wfile.getvalue())


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    monkeypatch.setattr(server, 'auth_config', lambda: {})
    monkeypatch.setattr(server, 'user_for_email', lambda email: None)
    monkeypatch.setattr(server, 'CASTLE_ACCESS_TEAM_DOMAIN', 'access.example.test')
    monkeypatch.setattr(server, 'ALLOWED_ORIGIN_HOSTS', {'allowed.example', 'localhost:8190', '127.5.6.7:8190', '[::1]:8190', '127.0.0.1:8190'})
    monkeypatch.setattr(server, 'CANONICAL_WEB_ORIGIN', 'https://allowed.example')
    monkeypatch.setattr(server, 'GOOGLE_REDIRECT_URI', '')
    fetch = Mock(side_effect=AssertionError('identity fetch must be stubbed'))
    monkeypatch.setattr(server.urllib.request, 'urlopen', fetch)
    if hasattr(server, '_ACCESS_STATUS_CACHE'):
        server._ACCESS_STATUS_CACHE.clear()
    yield
    if hasattr(server, '_ACCESS_STATUS_CACHE'):
        server._ACCESS_STATUS_CACHE.clear()


@pytest.mark.parametrize('origin,proto,allowed', [
    ('https://allowed.example', None, True), ('https://ALLOWED.EXAMPLE/', 'https', True),
    ('http://allowed.example', None, True), ('http://allowed.example', 'http', True),
    ('http://allowed.example', 'https', False), ('http://allowed.example', 'garbage', False),
    ('http://localhost:8190', 'https', True), ('http://127.5.6.7:8190', 'https', True),
    ('http://[::1]:8190', 'https', True),
    ('ftp://allowed.example', None, False), ('file://allowed.example', None, False),
    ('javascript://allowed.example', None, False), ('https://allowed.example.evil.test', None, False),
    ('https://allowed@evil.test', None, False), ('https://user@allowed.example', None, False),
    ('https://allowed.example:444', None, False), ('null', None, False),
    ('https://[broken', None, False), ('https://allowed.example/path', None, False),
    ('https://allowed.example?query=1', None, False), ('https://allowed.example#fragment', None, False),
    ('', None, False),
])
def test_origin_table(origin, proto, allowed):
    headers = {'Origin': origin}
    if proto is not None: headers['X-Forwarded-Proto'] = proto
    assert handler(headers).origin_allowed() is allowed


@pytest.mark.parametrize('site,allowed', [(None, True), ('same-origin', True), ('same-site', True), ('none', True), ('cross-site', False), ('Cross-Site', False), (' Cross-Site ', False)])
def test_absent_origin_fetch_site(site, allowed):
    assert handler({'Sec-Fetch-Site': site} if site is not None else {}).origin_allowed() is allowed


@pytest.mark.parametrize('method', ['POST', 'PUT', 'PATCH', 'DELETE'])
def test_dispatcher_keeps_refusal(method):
    h = handler({'Sec-Fetch-Site': 'cross-site'})
    h._handle_provider_console = lambda method: False
    getattr(h, 'do_' + method)()
    assert h.status == 403
    assert body(h) == {'ok': False, 'error': 'Forbidden origin'}


@pytest.mark.parametrize('method', ['POST', 'PUT', 'PATCH', 'DELETE'])
def test_provider_dispatcher_keeps_refusal(method):
    h = handler({'Sec-Fetch-Site': 'cross-site'}, path='/api/compute/preferences')
    h.require_auth = lambda: True
    h._provider_console = Mock(side_effect=AssertionError('origin guard must stop before provider access'))
    h.read_provider_json = Mock(side_effect=AssertionError('origin guard must stop before body access'))
    assert h._handle_provider_console(method) is True
    assert h.status == 403
    assert body(h) == {'ok': False, 'error': {'code': 'forbidden', 'message': '目前帳號沒有這項操作權限'}}


@pytest.mark.parametrize('left', ['192.0.2.1', '192.0.2.99'])
def test_forwarded_rightmost(left):
    assert handler({'X-Forwarded-For': left + ', 198.51.100.2'}).client_ip() == '198.51.100.2'


@pytest.mark.parametrize('peer', ['192.0.2.3', '2001:db8::3'])
def test_remote_peer_ignores_forwarding(peer):
    h = handler({'CF-Connecting-IP': '198.51.100.1', 'X-Forwarded-For': '198.51.100.2'}, peer=peer)
    assert h.client_ip() == peer


@pytest.mark.parametrize('bad', ['a, b', 'a' * 20000, '192.0.2.1\r\nInjected: value', '\r\n192.0.2.1', '192.0.2.1:80', '[2001:db8::1]:80'], ids=['comma', 'long', 'crlf', 'leading-crlf', 'ipv4-port', 'ipv6-port'])
def test_invalid_cf_falls_through(bad):
    h = handler({'CF-Connecting-IP': bad, 'X-Forwarded-For': '198.51.100.2'})
    assert h.client_ip() == '198.51.100.2'
    h.headers['X-Forwarded-For'] = bad
    assert h.client_ip() == '127.0.0.1'


@pytest.mark.parametrize('peer,candidate,expected', [
    ('127.9.8.7', ' [2001:0db8:0:0::1] ', '2001:db8::1'),
    ('::1', '::ffff:192.0.2.4', '::ffff:c000:204'),
    ('::ffff:127.0.0.1', '198.51.100.2', '198.51.100.2'),
])
def test_forwarded_canonical(peer, candidate, expected):
    assert handler({'CF-Connecting-IP': candidate}, peer=peer).client_ip() == str(ipaddress.ip_address(expected))


def test_forwarded_priority_and_missing_peer():
    assert handler({'CF-Connecting-IP': '192.0.2.1', 'X-Forwarded-For': '198.51.100.2'}).client_ip() == '192.0.2.1'
    assert handler(peer=None).client_ip() == 'unknown'


def test_login_throttle_uses_resolved_ip(monkeypatch):
    retry, failure = Mock(return_value=0), Mock()
    monkeypatch.setattr(server, 'login_retry_after', retry)
    monkeypatch.setattr(server, 'login_record_failure', failure)
    monkeypatch.setattr(server, 'verify_password', lambda *args: False)
    for left in ['192.0.2.1', '192.0.2.99']:
        h = handler({'X-Forwarded-For': left + ', 198.51.100.2'})
        h.api_auth_login()
        assert h.status == 401
    assert [c.args for c in retry.call_args_list] == [('198.51.100.2',)] * 2
    assert [c.args for c in failure.call_args_list] == [('198.51.100.2',)] * 2


@pytest.mark.parametrize('lane', ['local', 'access', 'tunnel-legacy'])
@pytest.mark.parametrize('proto', [None, 'https', 'http', 'garbage'])
def test_cookie_attributes(lane, proto):
    h = handler({'X-Forwarded-Proto': proto} if proto is not None else {}, lane=lane)
    secure = '; Secure' if proto == 'https' or lane != 'local' else ''
    h.set_session_cookie('fixture', max_age=123)
    assert h.response_headers['Set-Cookie'] == f'{server.SESSION_COOKIE}=fixture; Path=/; HttpOnly; SameSite=Lax; Max-Age=123' + secure
    h.clear_session_cookie()
    assert h.response_headers['Set-Cookie'] == f'{server.SESSION_COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0' + secure


@pytest.mark.parametrize('lane', ['local', 'access', 'tunnel-legacy'])
@pytest.mark.parametrize('headers', [
    {'X-Forwarded-Host': 'evil.example', 'Host': 'allowed.example'},
    {'Host': 'evil.example'}, {'X-Forwarded-Host': 'allowed.example\r\nLocation: https://evil.example'},
    {'Host': 'allowed.example\r\nInjected: value'},
])
def test_redirect_rejects_forged_host(lane, headers):
    h = handler(headers, lane=lane)
    expected = 'http://127.0.0.1:8190' if lane == 'local' else 'https://allowed.example'
    assert h.request_origin() == expected
    assert h.google_redirect_uri() == expected + '/api/google/callback'


@pytest.mark.parametrize('lane', ['local', 'access', 'tunnel-legacy'])
@pytest.mark.parametrize('proto', [None, 'http', 'https', 'garbage'])
def test_redirect_allowlisted_scheme(lane, proto):
    headers = {'Host': 'ALLOWED.EXAMPLE'}
    if proto is not None: headers['X-Forwarded-Proto'] = proto
    scheme = 'https' if lane != 'local' or proto == 'https' else 'http'
    assert handler(headers, lane=lane).request_origin() == scheme + '://ALLOWED.EXAMPLE'


def test_redirect_loopback_and_configured_uri(monkeypatch):
    h = handler({'Host': '127.0.0.1:8190'})
    assert h.request_origin() == 'http://127.0.0.1:8190'
    monkeypatch.setattr(server, 'CANONICAL_WEB_ORIGIN', '')
    assert handler({'Host': 'evil.example'}, lane='access').request_origin() == 'http://127.0.0.1:8190'
    monkeypatch.setattr(server, 'GOOGLE_REDIRECT_URI', 'https://configured.example/callback')
    h.request_origin = Mock(side_effect=AssertionError('explicit URI wins'))
    assert h.google_redirect_uri() == 'https://configured.example/callback'


def identity_fetch(monkeypatch, email=EMAIL, error=None):
    fetch = Mock(side_effect=error or (lambda *args, **kwargs: io.BytesIO(json.dumps({'email': email}).encode())))
    monkeypatch.setattr(server.urllib.request, 'urlopen', fetch)
    return fetch


def account(pending=False):
    return {'email': EMAIL, 'role': 'user', 'displayName': 'Fixture', 'passwordHash': 'fixture-hash', 'mustSetPassword': pending}


def status(headers=None):
    h = handler(ACCESS_HEADERS if headers is None else headers, lane='access')
    h.api_auth_status()
    return body(h)


@pytest.mark.parametrize('verification', ['mismatch', 'failure'])
def test_unverified_status_independent_of_account(monkeypatch, verification):
    identity_fetch(monkeypatch, email='other@example.test', error=ValueError('fixture') if verification == 'failure' else None)
    answers = []
    for user in [None, account(pending=True), account()]:
        monkeypatch.setattr(server, 'user_for_email', lambda email, user=user: user)
        answers.append(status())
    assert answers == [dict(ok=True, configured=True, authenticated=False, lane='access', user=None, accessEmail=None, needsSetup=False)] * 3


def test_verified_pending_status(monkeypatch):
    identity_fetch(monkeypatch)
    monkeypatch.setattr(server, 'user_for_email', lambda email: account(pending=True))
    assert status() == dict(ok=True, configured=True, authenticated=False, lane='access', user=None, accessEmail=EMAIL, needsSetup=True)


@pytest.mark.parametrize('verified,ttl', [(True, 60), (False, 15)])
def test_status_cache_hit_and_expiry(monkeypatch, verified, ttl):
    fetch = identity_fetch(monkeypatch, email=EMAIL if verified else 'other@example.test')
    clock = [100.0]
    monkeypatch.setattr(server.time, 'monotonic', lambda: clock[0])
    expected = EMAIL if verified else None
    assert status()['accessEmail'] == expected
    clock[0] += ttl - 0.1
    assert status()['accessEmail'] == expected
    assert fetch.call_count == 1
    clock[0] += 0.1
    assert status()['accessEmail'] == expected
    assert fetch.call_count == 2


def test_status_cache_keys_and_eviction(monkeypatch):
    fetch = identity_fetch(monkeypatch)
    for index in range(257):
        status({**ACCESS_HEADERS, 'Cookie': 'CF_Authorization=fixture-' + str(index)})
    assert len(server._ACCESS_STATUS_CACHE) == 256
    assert fetch.call_count == 257
    key = hashlib.sha256(('fixture-1\0' + EMAIL).encode()).hexdigest()
    assert key in server._ACCESS_STATUS_CACHE
    assert all(len(key) == 64 for key in server._ACCESS_STATUS_CACHE)
    status({**ACCESS_HEADERS, 'Cookie': 'CF_Authorization=fixture-0'})
    assert fetch.call_count == 258
    status({**ACCESS_HEADERS, 'Cf-Access-Authenticated-User-Email': 'other@example.test'})
    assert fetch.call_count == 259


@pytest.mark.parametrize('headers', [{}, {'Cf-Access-Authenticated-User-Email': EMAIL}, {'Cookie': ACCESS_HEADERS['Cookie']}])
def test_status_missing_assertion_never_fetches(monkeypatch, headers):
    fetch = identity_fetch(monkeypatch)
    assert status(headers)['accessEmail'] is None
    fetch.assert_not_called()


def test_status_session_never_fetches(monkeypatch):
    fetch = identity_fetch(monkeypatch)
    h = handler(ACCESS_HEADERS, lane='access')
    h.current_user = lambda: account()
    h.api_auth_status()
    assert body(h)['authenticated'] is True
    fetch.assert_not_called()


def test_status_fetch_concurrency_cap(monkeypatch):
    started = threading.Barrier(3)
    release = threading.Event()
    errors = []
    def fetch(*args, **kwargs):
        started.wait(timeout=5)
        assert release.wait(timeout=5)
        return io.BytesIO(json.dumps({'email': EMAIL}).encode())
    monkeypatch.setattr(server.urllib.request, 'urlopen', fetch)
    def poll(index):
        try: status({**ACCESS_HEADERS, 'Cookie': 'CF_Authorization=concurrent-' + str(index)})
        except BaseException as error: errors.append(error)
    threads = [threading.Thread(target=poll, args=(i,)) for i in range(2)]
    for thread in threads: thread.start()
    try:
        started.wait(timeout=5)
        assert status()['accessEmail'] is None
        assert not server._ACCESS_STATUS_CACHE
    finally:
        release.set()
        for thread in threads: thread.join(timeout=5)
    assert not errors
    assert all(not thread.is_alive() for thread in threads)
    fetch_after = identity_fetch(monkeypatch)
    assert status()['accessEmail'] == EMAIL
    assert fetch_after.call_count == 1


@pytest.mark.parametrize('result', ['failure', 'mismatch', 'pending', 'success'])
def test_access_login_keeps_responses_and_verifies_fresh(monkeypatch, result):
    fetch = identity_fetch(monkeypatch, email='other@example.test' if result == 'mismatch' else EMAIL,
                           error=ValueError('fixture') if result == 'failure' else None)
    monkeypatch.setattr(server, 'login_retry_after', lambda ip: 0)
    monkeypatch.setattr(server, 'login_record_success', lambda ip: None)
    monkeypatch.setattr(server, 'user_for_email', lambda email: account(pending=result == 'pending'))
    monkeypatch.setattr(server, 'verify_user_password', lambda *args: True)
    monkeypatch.setattr(server, 'session_create', lambda identity: 'fixture-session')
    status()  # Populate only the status cache; login must fetch again every time.
    for _ in range(2):
        h = handler(ACCESS_HEADERS, lane='access')
        h.api_auth_login()
        expected = (503, {'ok': False, 'error': '無法驗證 Cloudflare 身分，請重試'}) if result in ('failure', 'mismatch') else (
            (409, {'ok': False, 'error': 'needs-setup', 'accessEmail': EMAIL}) if result == 'pending' else (200, {'ok': True}))
        assert (h.status, body(h)) == expected
        assert h.wfile.getvalue() == json.dumps(expected[1], ensure_ascii=False).encode('utf-8')
    assert fetch.call_count == 3
