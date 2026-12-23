"""Route only specified public operations; bound uploads and stream file downloads."""
import os

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import Response, StreamingResponse

from shared.api import ApiError
from shared.file_limits import read_upload_body
from shared.routing import resolve_route

REQUEST_HEADERS = {'authorization', 'content-type', 'accept', 'idempotency-key'}
RESPONSE_HEADERS = {
    'content-type', 'content-disposition', 'location', 'retry-after', 'www-authenticate',
    'allow', 'x-content-type-options', 'cache-control',
}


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
        body = (
            await read_upload_body(request)
            if request.method == 'POST' and path == 'files'
            else await request.body()
        )
        url = httpx.URL(base).copy_with(path=request.url.path)
        client = httpx.AsyncClient(timeout=30, trust_env=False, transport=transport)
        streaming = False
        upstream = None
        try:
            if service == 'file-service' and request.method == 'GET':
                req = client.build_request(request.method, url, params=request.query_params.multi_items(),
                                           headers=headers, content=body)
                upstream = await client.send(req, stream=True)
                if upstream.status_code == 200:
                    selected = {k: v for k, v in upstream.headers.items() if k.lower() in RESPONSE_HEADERS}

                    async def chunks():
                        try:
                            async for chunk in upstream.aiter_bytes():
                                yield chunk
                        finally:
                            await upstream.aclose()
                            await client.aclose()

                    response = StreamingResponse(chunks(), status_code=200, headers=selected)
                    streaming = True
                    return response
                await upstream.aread()
            else:
                upstream = await client.request(request.method, url, params=request.query_params.multi_items(),
                                                headers=headers, content=body)
            return Response(content=upstream.content, status_code=upstream.status_code,
                            headers={k: v for k, v in upstream.headers.items() if k.lower() in RESPONSE_HEADERS})
        except httpx.RequestError as exc:
            raise ApiError(503, 'SERVICE_UNAVAILABLE', 'Cieľová služba nie je dostupná.', retryable=True) from exc
        finally:
            if not streaming:
                if upstream is not None:
                    await upstream.aclose()
                await client.aclose()
