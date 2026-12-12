import json
import pytest
import urllib.error
import urllib.request

def test_e2e_generate_unauthorized_post(test_server):
    base, opener, cookie_header = test_server

    payload = {
        "featureId": "unknown-feature-id",
        "settings": {"topic": "test e2e"}
    }

    req = urllib.request.Request(
        base + '/api/post',
        data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json', 'Origin': base, 'Cookie': cookie_header}
    )

    try:
        with opener.open(req) as response:
            pytest.fail("Expected HTTPError") # We expect it to fail with 400 Unknown feature
    except urllib.error.HTTPError as e:
        assert e.code == 400
        error_msg = json.loads(e.read().decode())['error']
        assert "Unknown post feature" in error_msg

def test_e2e_api_history_import_input_bad_payload(test_server):
    base, opener, cookie_header = test_server

    req = urllib.request.Request(
        base + '/api/history/import-input',
        data=b'not json',
        headers={'Content-Type': 'application/json', 'Origin': base, 'Cookie': cookie_header}
    )

    try:
        with opener.open(req) as response:
            pytest.fail("Expected HTTPError")
    except urllib.error.HTTPError as e:
        assert e.code == 400

def test_e2e_generate_missing_builder(test_server):
    base, opener, cookie_header = test_server

    payload = {
        "featureId": "unknown-feature-id",
        "settings": {"topic": "test e2e"}
    }

    req = urllib.request.Request(
        base + '/api/generate',
        data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json', 'Origin': base, 'Cookie': cookie_header}
    )

    try:
        with opener.open(req) as response:
            pytest.fail("Expected HTTPError") # We expect it to fail with 400 Unknown feature
    except urllib.error.HTTPError as e:
        assert e.code == 400
        error_msg = json.loads(e.read().decode())['error']
        assert "Unknown feature" in error_msg


def test_e2e_orchestrator_runs(test_server):
    base, opener, cookie_header = test_server

    req = urllib.request.Request(
        base + '/api/orchestrator/runs',
        headers={'Origin': base, 'Cookie': cookie_header}
    )

    with opener.open(req) as response:
        assert response.status == 200
        result = json.load(response)
        assert 'runs' in result

def test_e2e_orchestrator_tasks(test_server):
    base, opener, cookie_header = test_server

    req = urllib.request.Request(
        base + '/api/orchestrator/tasks',
        headers={'Origin': base, 'Cookie': cookie_header}
    )

    with opener.open(req) as response:
        assert response.status == 200
        result = json.load(response)
        assert 'tasks' in result

def test_e2e_orchestrator_resources(test_server):
    base, opener, cookie_header = test_server

    req = urllib.request.Request(
        base + '/api/orchestrator/resources',
        headers={'Origin': base, 'Cookie': cookie_header}
    )

    with opener.open(req) as response:
        assert response.status == 200
        result = json.load(response)
        assert "summary" in result


def test_e2e_orchestrator_events(test_server):
    base, opener, cookie_header = test_server

    req = urllib.request.Request(
        base + '/api/orchestrator/events',
        headers={'Origin': base, 'Cookie': cookie_header}
    )

    with opener.open(req) as response:
        assert response.status == 200
        result = json.load(response)
        assert 'events' in result

def test_e2e_orchestrator_artifacts(test_server):
    base, opener, cookie_header = test_server

    req = urllib.request.Request(
        base + '/api/orchestrator/artifacts',
        headers={'Origin': base, 'Cookie': cookie_header}
    )

    with opener.open(req) as response:
        assert response.status == 200
        result = json.load(response)
        assert 'artifacts' in result

def test_e2e_orchestrator_tags(test_server):
    base, opener, cookie_header = test_server

    req = urllib.request.Request(
        base + '/api/orchestrator/tags',
        headers={'Origin': base, 'Cookie': cookie_header}
    )

    with opener.open(req) as response:
        assert response.status == 200
        result = json.load(response)
        assert 'tags' in result

def test_e2e_fetch_url(test_server):
    base, opener, cookie_header = test_server

    req = urllib.request.Request(
        base + '/api/fetch-url',
        data=json.dumps({"url": "http://127.0.0.1:0/fake"}).encode(),
        headers={'Content-Type': 'application/json', 'Origin': base, 'Cookie': cookie_header}
    )

    try:
        with opener.open(req) as response:
            pytest.fail("Expected HTTPError") # Expect error since fetch doesn't allow random urls
    except urllib.error.HTTPError as e:
        assert e.code == 400
        error_msg = json.loads(e.read().decode())['error']
        assert error_msg


def test_e2e_generate_bad_body(test_server):
    base, opener, cookie_header = test_server

    req = urllib.request.Request(
        base + '/api/generate',
        data=b'not json',
        headers={'Content-Type': 'application/json', 'Origin': base, 'Cookie': cookie_header}
    )

    try:
        with opener.open(req) as response:
            pytest.fail("Expected HTTPError")
    except urllib.error.HTTPError as e:
        assert e.code == 400


def test_e2e_post_generate_bad_body(test_server):
    base, opener, cookie_header = test_server

    req = urllib.request.Request(
        base + '/api/post',
        data=b'not json',
        headers={'Content-Type': 'application/json', 'Origin': base, 'Cookie': cookie_header}
    )

    try:
        with opener.open(req) as response:
            pytest.fail("Expected HTTPError")
    except urllib.error.HTTPError as e:
        assert e.code == 400


@pytest.mark.parametrize(('path', 'body', 'status'), [
    ('/api/orchestrator/artifacts/adopt', json.dumps({'id': 'unknown'}).encode(), 401),
    ('/api/voiceover/extract-pptx', b'bad', 401),
    ('/api/characters', b'bad', 401),
    ('/api/orchestrator/artifacts/adopt-batch', b'{}', 401),
    ('/api/orchestrator/artifacts/123', b'{}', 401),
    ('/api/fetch-url', json.dumps({'url': 'http://127.0.0.1:0/fake'}).encode(), 401),
    ('/api/generate', b'{}', 401),
    ('/api/post', b'{}', 401),
    ('/api/orchestrator/runs', b'{}', 401),
    ('/api/orchestrator/runs/123/cancel', b'{}', 401),
    ('/api/orchestrator/scheduler/pause', b'{}', 401),
    ('/api/orchestrator/scheduler/resume', b'{}', 401),
    ('/api/history/rename', b'{}', 401),
    ('/api/history/hide', b'{}', 401),
    ('/api/voiceover/batches', b'{}', 401),
    ('/api/assist', b'{}', 401),
    ('/api/fetch-drive', b'{}', 401),
    ('/api/files/upload-input', b'{}', 401),
    ('/api/library/collect', b'{}', 401),
    ('/api/crawl-videos/import', b'{}', 401),
    ('/api/dance-library/rescan', b'{}', 401),
    ('/api/dance-library/update', b'{}', 401),
    ('/api/dance-library/prepare', b'{}', 401),
    ('/api/dance-library/import', b'{}', 401),
    ('/api/dance-templates/import', b'{}', 401),
    ('/api/jobs/cancel', b'{}', 401),
    ('/api/voices', b'{}', 401),
    ('/api/voices/import-history', b'{}', 401),
    ('/api/voices/delete', b'{}', 401),
    ('/api/history/delete', b'{}', 401),
    ('/api/history/import-input', b'{}', 401),
    ('/api/history/adopt', b'{}', 401),
    ('/api/admin/users/update', b'{}', 401),
    ('/api/admin/users/reset-password', b'{}', 401),
    ('/api/characters/experimental', b'{}', 401),
    ('/api/google/drive/import', b'{}', 401),
    ('/api/generations', b'{}', 401),
    ('/api/intents/plan', b'{}', 401),
    ('/api/providers/clipmode/imports/preview', b'{}', 401),
    ('/api/providers/clipmode/imports/stages', b'{}', 401),
    ('/api/google/logout', b'{}', 401),
    pytest.param('/api/auth/setup-password', b'{}', 403, id='access-password-on-local-lane'),
    pytest.param('/api/auth/setup', b'{}', 409, id='setup-after-local-password-exists'),
    pytest.param('/api/auth/login', b'{}', 401, id='local-login-without-password'),
])
def test_write_routes_reject_a_request_without_a_session(test_server, path, body, status):
    base, opener, _ = test_server
    request = urllib.request.Request(
        base + path, data=body,
        headers={'Content-Type': 'application/json', 'Origin': base},
    )
    with pytest.raises(urllib.error.HTTPError) as response:
        opener.open(request)
    assert response.value.code == status
