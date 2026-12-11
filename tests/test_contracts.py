from pathlib import Path
import re

import httpx
import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from pydantic import ValidationError

from shared.api import ApiError, require_owner
from shared.contracts import Accepted, Cost, Page, PageQuery
from shared.gateway import install_gateway
from shared.health import create_app
from shared.messaging import Message
from shared.routing import ROUTES, resolve_route
from shared.storage import fingerprint, validate_key


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv('EVALVO_ACCESS_TOKEN', 'test-token')
    monkeypatch.setenv('EVALVO_ACTOR_ID', 'test-actor')
    app = create_app('test', {})

    @app.get('/api/v1/test')
    def protected(request: Request, limit: int = 20):
        require_owner(request.state.actor, 'test-actor')
        return {'actor': request.state.actor, 'limit': limit}

    @app.get('/api/v1/forbidden')
    def forbidden(request: Request):
        require_owner(request.state.actor, 'other')

    @app.get('/api/v1/crash')
    def crash():
        raise RuntimeError('hidden-secret')

    return app


AUTH = {'Authorization': 'Bearer test-token'}


def test_auth_and_request_id(app):
    with TestClient(app) as c:
        assert c.get('/healthz').status_code == 200
        r = c.get('/api/v1/test')
        assert r.status_code == 401 and r.headers['www-authenticate'] == 'Bearer'
        assert r.json()['error']['request_id'] == r.headers['x-request-id']
        assert c.get('/api/v1/test', headers={'Authorization': 'Bearer wrong'}).status_code == 401
        r = c.get('/api/v1/test', headers={**AUTH, 'X-Actor-ID': 'spoofed', 'X-Request-ID': 'req_test'})
        assert r.json()['actor'] == 'test-actor'
        assert r.headers['x-request-id'] == 'req_test'


def test_fail_closed(app, monkeypatch):
    monkeypatch.delenv('EVALVO_ACCESS_TOKEN')
    with TestClient(app) as c:
        assert c.get('/api/v1/test', headers=AUTH).status_code == 401


def test_errors(app):
    with TestClient(app) as c:
        r = c.get('/api/v1/test?limit=secret', headers=AUTH)
        assert r.status_code == 422
        assert r.json()['error']['details']['fields'][0]['field'] == 'query.limit'
        assert 'secret' not in r.text
        assert c.get('/api/v1/forbidden', headers=AUTH).status_code == 403
        r = c.get('/api/v1/crash', headers=AUTH)
        assert r.status_code == 500 and 'hidden-secret' not in r.text


def test_common_schemas():
    assert PageQuery().limit == 20
    for n in (0, 101):
        with pytest.raises(ValidationError): PageQuery(limit=n)
    assert Page[int](items=[1]).model_dump() == {'items': [1], 'next_cursor': None}
    assert Accepted(status='queued', status_url='/api/v1/generations/gen_01').status == 'queued'
    assert Cost(amount='0.00021000', currency='USD', status='estimated').amount == '0.00021000'
    assert Cost(amount=None, currency=None, status='unknown').amount is None
    for amount, status in [('0', 'unknown'), ('NaN', 'estimated'), (None, 'estimated'), ('-1', 'estimated')]:
        with pytest.raises(ValidationError): Cost(amount=amount, currency='USD', status=status)


def test_idempotency_fingerprint():
    assert fingerprint({'a': 1, 'b': 2}) == fingerprint({'b': 2, 'a': 1})
    assert fingerprint({'a': 1}) != fingerprint({'a': 2})
    assert validate_key('abc') == 'abc'
    for key in ('', None, 'has space', 'a' * 201):
        with pytest.raises(ApiError): validate_key(key)


def test_message_envelope():
    m = Message(message_type='training.requested', actor_id='user', request_id='req_a', execution_id='job_a', payload={'file_id': 'file_a'})
    assert Message.model_validate_json(m.model_dump_json()) == m
    with pytest.raises(ValidationError):
        Message(message_type='invented', actor_id='user', request_id='req_a', execution_id='job_a', payload={})


@pytest.mark.parametrize('method,template,owner', ROUTES)
def test_route(method, template, owner):
    path = re.sub(r'\{[^}]+\}', 'id_01', template)
    assert resolve_route(method, path) == owner


def test_route_table_matches_spec():
    root = Path(__file__).resolve().parents[1]
    text = next(root.glob('Zadanie 1*/ENDPOINTY.md')).read_text().split('## Navrhnuté interné endpointy')[0]
    expected = re.findall(r'(?m)^\| `([A-Z]+)` \| `(/api/v1/[^`]+)`', text)
    assert len(ROUTES) == 37
    assert [(method, path) for method, path, _ in ROUTES] == expected
    assert resolve_route('GET', '/internal/v1/files/resolve') is None
    assert resolve_route('GET', '/api/v1/models/id/pricing') == 'provider-service'


def test_gateway_forward(monkeypatch):
    monkeypatch.setenv('EVALVO_ACCESS_TOKEN', 'test-token')
    def mock(req):
        assert req.url.host == 'chat-service'
        assert req.url.path == '/api/v1/generations'
        assert req.url.params.multi_items() == [('a', '1'), ('a', '2')]
        assert req.headers['idempotency-key'] == 'test-key'
        assert req.headers['authorization'] == AUTH['Authorization']
        assert 'x-actor-id' not in req.headers
        assert req.content == b'{"model_id":"mdl_a"}'
        return httpx.Response(202, json={'generation_id': 'gen_a'})
    app = create_app('gateway', {})
    install_gateway(app, httpx.MockTransport(mock))
    with TestClient(app) as c:
        r = c.post('/api/v1/generations?a=1&a=2', content=b'{"model_id":"mdl_a"}', headers={**AUTH, 'Idempotency-Key':'test-key','X-Actor-ID':'spoof'})
        assert r.status_code == 202 and r.json()['generation_id'] == 'gen_a'
        assert c.get('/api/v1/made-up', headers=AUTH).status_code == 404
        assert c.post('/internal/v1/files/resolve', headers=AUTH).status_code == 404


def test_gateway_unavailable(monkeypatch):
    monkeypatch.setenv('EVALVO_ACCESS_TOKEN', 'test-token')
    def mock(req):
        raise httpx.ConnectError('secret', request=req)
    app = create_app('gateway', {})
    install_gateway(app, httpx.MockTransport(mock))
    with TestClient(app) as c:
        r = c.get('/api/v1/models', headers=AUTH)
        assert r.status_code == 503 and r.json()['error']['retryable'] is True
        assert 'secret' not in r.text
