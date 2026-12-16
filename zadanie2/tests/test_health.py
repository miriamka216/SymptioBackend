"""Testy lešenia: každá služba sa spustí a gateway vie, kam poslať požiadavku."""

import runpy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ("gateway", "model-service", "file-service", "chat-service", "evaluation-service", "runtime-service")


def load(service: str) -> dict:
    return runpy.run_path(str(ROOT / "services" / service / "main.py"))


@pytest.mark.parametrize("service", SERVICES)
def test_service_is_alive(service):
    client = TestClient(load(service)["app"])
    assert client.get("/healthz").json() == {"service": service, "status": "ok"}


def test_gateway_unknown_endpoint():
    response = TestClient(load("gateway")["app"]).get("/api/v1/neexistuje")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_gateway_service_down():
    gateway = load("gateway")
    gateway["URLS"]["model"] = "http://127.0.0.1:9"  # na tomto porte nič nebeží
    response = TestClient(gateway["app"]).get("/api/v1/model-catalog")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
