"""API Gateway – jediný vstup pre klienta. Požiadavku /api/v1/... pošle službe, ktorá ju vlastní."""

import os
import uuid

import httpx
from fastapi import Request, Response
from fastapi.responses import JSONResponse

from shared.health import create_app

# Prvá časť cesty za /api/v1/ -> služba, ktorá ju vlastní (podľa ENDPOINTY.md)
ROUTES = {
    "hardware": "model", "model-catalog": "model", "model-downloads": "model", "models": "model",
    "files": "file",
    "conversations": "chat", "generations": "chat",
    "evaluations": "evaluation", "evaluation-runs": "evaluation",
}
PORTS = {"model": 8001, "file": 8002, "chat": 8003, "evaluation": 8004}
URLS = {name: os.getenv(f"{name.upper()}_SERVICE_URL", f"http://127.0.0.1:{port}") for name, port in PORTS.items()}

app = create_app("gateway")


def error(status: int, code: str, message: str) -> JSONResponse:
    body = {"code": code, "message": message, "details": {},
            "request_id": f"req_{uuid.uuid4().hex[:12]}", "retryable": status == 503}
    return JSONResponse({"error": body}, status_code=status)


@app.api_route("/api/v1/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def forward(path: str, request: Request):
    service = ROUTES.get(path.split("/")[0])
    if service is None:
        return error(404, "NOT_FOUND", "Takýto endpoint neexistuje.")
    headers = {k: v for k, v in request.headers.items() if k in ("authorization", "content-type", "idempotency-key")}
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request(request.method, URLS[service] + request.url.path,
                                            params=request.url.query, content=await request.body(), headers=headers)
    except httpx.HTTPError:
        return error(503, "SERVICE_UNAVAILABLE", f"Služba {service}-service nie je dostupná.")
    return Response(response.content, response.status_code, media_type=response.headers.get("content-type"))
