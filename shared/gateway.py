"""Route only specified public operations; preserve body and query parameters."""
import os

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import Response

from shared.api import ApiError
from shared.routing import resolve_route

REQUEST_HEADERS = {'authorization', 'content-type', 'accept', 'idempotency-key'}
RESPONSE_HEADERS = {'content-type', 'content-disposition', 'location', 'retry-after', 'www-authenticate', 'allow'}


def install_gateway(app: FastAPI, transport=None):
    @app.api_route('/api/v1/{path:path}', methods=['GET', 'POST', 'PATCH', 'DELETE', 'PUT'], include_in_schema=False)
    async def forward(path: str, request: Request):
        service = resolve_route(request.method, '/api/v1/' + path)
        if service is None or any(part in ('.', '..') for part in path.split('/')):
            raise ApiError(404, 'NOT_FOUND', 'Verejná trasa neexistuje.')
        name = service.removesuffix('-service').upper()
        base = os.getenv(f'{name}_SERVICE_URL', f'http://{service}:8000').rstrip('/')
        headers = {k: v for k, v in request.headers.items() if k.lower() in REQUEST_HEADERS}
        headers['x-request-id'] = request.state.request_id
        # Buffered transport for the setup stage; add size limits/streaming in File Service patch.
        try:
            async with httpx.AsyncClient(timeout=30, trust_env=False, transport=transport) as client:
                upstream = await client.request(request.method, httpx.URL(base).copy_with(path=request.url.path),
                    params=request.query_params.multi_items(), headers=headers, content=await request.body())
        except httpx.RequestError as exc:
            raise ApiError(503, 'SERVICE_UNAVAILABLE', 'Cieľová služba nie je dostupná.', retryable=True) from exc
        return Response(content=upstream.content, status_code=upstream.status_code,
                        headers={k: v for k, v in upstream.headers.items() if k.lower() in RESPONSE_HEADERS})
