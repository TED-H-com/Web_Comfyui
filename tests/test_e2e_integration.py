import pytest
import urllib.error
import urllib.request

def test_api_status(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/status', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_queue(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/queue', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_google_status(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/google/status', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_orchestrator_status(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/orchestrator/status', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_history(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/history', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_characters(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/characters', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_voices_list(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/voices', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200


def test_api_workflows(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/workflow-library', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_google_drive_files(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + "/api/google/drive/files", headers={"Cookie": cookie_header})
    with opener.open(req) as response:
        assert response.status == 200


def test_api_workflows_file(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/workflow-library/file?id=unknown', headers={'Cookie': cookie_header})
    try:
        with opener.open(req) as response:
            pytest.fail("Expected HTTPError")
    except urllib.error.HTTPError as e:
        assert e.code == 400


def test_api_features(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/features', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_posts(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/posts', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_events(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/events', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_personas(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/personas', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200

def test_api_dance_templates(test_server):
    base, opener, cookie_header = test_server
    req = urllib.request.Request(base + '/api/dance-templates', headers={'Cookie': cookie_header})
    with opener.open(req) as response:
        assert response.status == 200


@pytest.mark.parametrize(('path', 'with_origin'), [
    ('/api/workflow-library/file?id=unknown', False),
    ('/api/google/drive/files', False),
    ('/api/providers', True),
    ('/api/voiceover/batches', True),
    ('/api/history/detail?id=123', True),
    ('/api/admin/users', True),
    ('/api/voices', True),
    ('/api/view', True),
    ('/api/audio-export', True),
    ('/api/orchestrator/runs', True),
    ('/api/orchestrator/tasks', True),
    ('/api/orchestrator/events', True),
    ('/api/orchestrator/artifacts', True),
    ('/api/orchestrator/tags', True),
    ('/api/orchestrator/resources', True),
    ('/api/dance-library', True),
    ('/api/dance-templates', True),
    ('/api/productions', True),
    ('/api/assets', True),
    ('/api/orchestrator/reel-reviews', True),
    ('/api/voices/file', True),
    ('/api/crawl-videos', True),
    ('/api/crawl-videos/preview', True),
    ('/api/dance-library/manage', True),
    ('/api/provider-characters', True),
])
def test_read_routes_require_a_session(test_server, path, with_origin):
    base, opener, _ = test_server
    headers = {'Origin': base} if with_origin else {}
    request = urllib.request.Request(base + path, headers=headers)
    with pytest.raises(urllib.error.HTTPError) as response:
        opener.open(request)
    assert response.value.code == 401
