"""Run inside gateway after generating EVALVO_ACCESS_TOKEN in .env."""
import os
import httpx

token = os.environ.get('EVALVO_ACCESS_TOKEN')
assert token, 'Generate a local access token in .env first'
with httpx.Client(base_url='http://127.0.0.1:8000', timeout=45, trust_env=False) as client:
    assert client.get('/healthz').status_code == 200
    r = client.get('/api/v1/models')
    assert r.status_code == 401 and r.json()['error']['code'] == 'UNAUTHENTICATED'
    auth = {'Authorization': f'Bearer {token}', 'X-Request-ID': 'req_smoke_patch01'}
    r = client.get('/api/v1/models', headers=auth)
    assert r.status_code == 404 and r.json()['error']['request_id'] == 'req_smoke_patch01', r.status_code
    r = client.get('/internal/v1/devices/demo/hardware', headers=auth)
    assert r.status_code == 404
print('PASS: gateway authentication, forwarding to unimplemented domain route, internal route isolation')
