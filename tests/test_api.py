from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from backend import config, main


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(config, 'DB', str(tmp_path / 'api.sqlite3'))
    monkeypatch.setattr(config, 'LIVE', False)
    monkeypatch.setattr(config, 'ACCESS', 'demo-test-code')
    main.limits.clear()
    with TestClient(main.app) as test_client:
        yield test_client
    main.limits.clear()


def test_access_and_sse(client):
    body = {'session_id': str(uuid4()), 'message': 'Hello'}
    assert client.post('/api/chat', json=body).status_code == 401
    result = client.post('/api/chat', json=body, headers={'X-Demo-Code': 'demo-test-code'})
    assert result.status_code == 200
    assert 'text/event-stream' in result.headers['content-type']
    assert '"type": "done"' in result.text
    assert client.get('/api/health').json()['mode'] == 'offline'


def test_failed_access_attempts_rate_limited(client):
    for _ in range(main.REQUESTS_PER_WINDOW):
        assert client.post('/api/access').status_code == 401
    assert client.post('/api/access').status_code == 429
