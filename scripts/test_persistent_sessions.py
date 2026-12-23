"""Pin session revocation after an administrator is demoted."""
import json

import server


def test_demoted_admin_session_uses_shorter_role_bound(tmp_path, monkeypatch):
    monkeypatch.setattr(server, 'USERS_PATH', tmp_path / 'users.json')
    monkeypatch.setattr(server, 'SESSION_STORE_PATH', tmp_path / 'sessions.json')
    monkeypatch.setattr(server.time, 'time', lambda: 1000)
    email = 'demoted@example.test'
    user = {'role': 'admin', 'displayName': 'Fixture', 'passwordHash': 'fixture-hash', 'disabled': False}
    server.save_users({email: user})
    token = server.session_create({'email': email, **user})
    server.save_users({email: {**user, 'role': 'user'}})
    assert server.session_get(token)['role'] == 'user'
    key = server._session_token_key(token)
    records = json.loads(server.SESSION_STORE_PATH.read_text())['sessions']
    assert records[key]['expires'] > records[key]['created'] + server.SESSION_TTL_USER_SECONDS + 300
    monkeypatch.setattr(server.time, 'time', lambda: 1001)
    assert server.session_get(token) is None
    assert key not in json.loads(server.SESSION_STORE_PATH.read_text())['sessions']
