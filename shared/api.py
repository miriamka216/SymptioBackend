"""Request identity, local-development authentication and error envelope."""
import hmac
import logging
import os
import re
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, *, details=None, retryable=False):
        super().__init__(code)
        self.status, self.code, self.message = status, code, message
        self.details = {} if details is None else details
        self.retryable = retryable


def error_response(request: Request, error: ApiError):
    request_id = getattr(request.state, 'request_id', 'req_' + uuid4().hex)
    headers = {'X-Request-ID': request_id}
    if error.status == 401:
        headers['WWW-Authenticate'] = 'Bearer'
    return JSONResponse(status_code=error.status, headers=headers, content={'error': {
        'code': error.code, 'message': error.message, 'details': error.details,
        'request_id': request_id, 'retryable': error.retryable,
    }})


def authenticate(header: str | None) -> str:
    """Single configured local actor. No default token or trust of client identity headers."""
    expected = os.getenv('EVALVO_ACCESS_TOKEN', '')
    actor = os.getenv('EVALVO_ACTOR_ID', 'local-user')
    scheme, _, supplied = (header or '').partition(' ')
    if not expected or scheme.lower() != 'bearer' or not hmac.compare_digest(supplied.encode(), expected.encode()):
        raise ApiError(401, 'UNAUTHENTICATED', 'Platný Bearer token je povinný.')
    return actor


def require_owner(actor: str, owner: str):
    if actor != owner:
        raise ApiError(403, 'FORBIDDEN', 'Prístup k zdroju nie je povolený.')


def install_api_contracts(app: FastAPI):
    @app.middleware('http')
    async def request_context(request: Request, call_next):
        supplied = request.headers.get('x-request-id', '')
        request.state.request_id = supplied if re.fullmatch(r'[A-Za-z0-9_-]{1,80}', supplied) else 'req_' + uuid4().hex
        path = request.url.path
        try:
            if path == '/api/v1' or path.startswith('/api/v1/'):
                request.state.actor = authenticate(request.headers.get('authorization'))
            response = await call_next(request)
        except ApiError as exc:
            response = error_response(request, exc)
        except Exception as exc:
            logging.getLogger(__name__).error("API failure: %s (%s)", request.state.request_id, type(exc).__name__)
            # Never include raw exception text, inputs or credentials in an HTTP response.
            response = error_response(request, ApiError(500, 'INTERNAL_ERROR', 'Interná chyba služby.'))
        response.headers['X-Request-ID'] = request.state.request_id
        return response

    @app.exception_handler(ApiError)
    async def domain_error(request, exc):
        return error_response(request, exc)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        fields = [{'field': '.'.join(map(str, e['loc'])), 'reason': e['type']} for e in exc.errors()]
        return error_response(request, ApiError(422, 'VALIDATION_ERROR', 'Požiadavka obsahuje neplatnú hodnotu.', details={'fields': fields}))

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        code = {401: 'UNAUTHENTICATED', 403: 'FORBIDDEN', 404: 'NOT_FOUND', 405: 'METHOD_NOT_ALLOWED'}.get(exc.status_code, 'HTTP_ERROR')
        response = error_response(request, ApiError(exc.status_code, code, 'Požiadavku sa nepodarilo spracovať.'))
        if exc.headers and 'Allow' in exc.headers:
            response.headers['Allow'] = exc.headers['Allow']
        return response
