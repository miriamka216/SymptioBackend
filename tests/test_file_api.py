"""File validation and API tests without real PostgreSQL or Docker."""
import json
import runpy
from io import BytesIO
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from shared.gateway import install_gateway
from shared.health import create_app

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "services" / "file-service"
AUTH = {"Authorization": "Bearer file-test-token"}
URL = "/api/v1/files"


def dataset(image_id=None):
    content = [{"type": "text", "text": "Question"}]
    if image_id is not None:
        content.append({"type": "image", "file_id": image_id})
    return {"examples": [{"messages": [
        {"role": "user", "content": content},
        {"role": "assistant", "content": [{"type": "text", "text": "Answer"}]},
    ]}]}


def encoded(value):
    return json.dumps(value, ensure_ascii=False).encode("utf-8")


def image_bytes(fmt="JPEG"):
    buffer = BytesIO()
    Image.new("RGB", (4, 4), "red").save(buffer, format=fmt)
    return buffer.getvalue()


class FakeRepository:
    def __init__(self):
        self.rows = {}
        self.fail = False

    def insert(self, stored, owner_id, filename, purpose, media_type):
        if self.fail:
            raise RuntimeError("internal-database-details")
        self.rows[stored.file_id] = {
            "file_id": stored.file_id, "owner_id": owner_id, "filename": filename,
            "purpose": purpose, "media_type": media_type, "status": "ready",
            "storage_path": stored.storage_path, "size_bytes": stored.size_bytes,
        }

    def find_many(self, actor, file_ids):
        return {key: self.rows[key] for key in file_ids
                if key in self.rows and self.rows[key]["owner_id"] == actor
                and self.rows[key]["status"] == "ready"}


@pytest.fixture
def environment(tmp_path, monkeypatch):
    monkeypatch.setenv("EVALVO_ACCESS_TOKEN", "file-test-token")
    monkeypatch.setenv("EVALVO_ACTOR_ID", "alice")
    monkeypatch.delenv("FILE_MAX_BYTES", raising=False)
    monkeypatch.syspath_prepend(str(SERVICE))
    module = runpy.run_path(str(SERVICE / "main.py"))
    storage = module["LocalFileStorage"](tmp_path)
    repo = FakeRepository()
    app = module["create_file_app"](storage, repo)
    with TestClient(app) as client:
        yield client, repo, storage


def upload(client, content, purpose="training", media="application/json", name="dataset.json", headers=AUTH):
    return client.post(URL, files={"file": (name, content, media)},
                       data={"purpose": purpose}, headers=headers)


def assert_error(response, status, code):
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code, response.text
    assert response.json()["error"]["request_id"] == response.headers["x-request-id"]


def test_text_upload_and_download(environment):
    client, repo, storage = environment
    original = encoded(dataset())
    response = upload(client, original)
    assert response.status_code == 201, response.text
    metadata = response.json()
    key = metadata["file_id"]
    assert metadata == {
        "file_id": key, "filename": "dataset.json", "purpose": "training",
        "media_type": "application/json", "size_bytes": len(original), "status": "ready",
    }
    assert repo.rows[key]["owner_id"] == "alice"
    assert storage.get_path(key).read_bytes() == original
    result = client.get(f"{URL}/{key}/content", headers=AUTH)
    assert result.status_code == 200 and result.content == original
    assert result.headers["content-type"] == "application/json"
    assert result.headers["content-disposition"].startswith("inline;")
    assert result.headers["cache-control"] == "private, no-store"


def test_jpeg_and_vision_references(environment):
    client, repo, _ = environment
    jpeg = image_bytes()
    image = upload(client, jpeg, "image", "image/jpeg", "picture.jpg")
    assert image.status_code == 201, image.text
    image_id = image.json()["file_id"]
    assert client.get(f"{URL}/{image_id}/content", headers=AUTH).content == jpeg
    training = upload(client, encoded(dataset(image_id)))
    assert training.status_code == 201, training.text
    resolve = client.post("/internal/v1/files/resolve", headers=AUTH,
                          json={"file_ids": [image_id], "purpose": "image"})
    assert resolve.status_code == 200
    assert resolve.json() == {"files": [image.json()]}
    assert "storage_path" not in resolve.text
    assert repo.rows[image_id]["purpose"] == "image"


@pytest.mark.parametrize("value", [
    {}, {"examples": []}, {"examples": {}}, {"examples": [{"messages": []}]},
    {"examples": [{"messages": [{"role": "user", "content": [{"type": "text", "text": "q"}]}]}]},
    {"examples": [{"messages": [{"role": "invented", "content": []}]}]},
    {"examples": [{"messages": [{"role": "user", "content": [{"type": "text", "text": 12}]}]}]},
    {"examples": [{"messages": [{"role": "user", "content": [{"type": "image"}]}]}]},
    {"examples": [{"messages": [{"role": "user", "content": [{"type": "audio"}]}]}]},
    {"examples": [{"messages": [{"role": "user", "content": [{"type": "text", "text": " "}]}]}]},
    {**dataset(), "unknown": True},
])
def test_bad_structure(environment, value):
    client, repo, storage = environment
    response = upload(client, encoded(value))
    assert_error(response, 422, "INVALID_FILE")
    assert not repo.rows and not list(storage.root.iterdir())


@pytest.mark.parametrize("content", [
    b"", b"{", b"\xff", b'{"examples":[],"examples":[]}', b'{"examples":NaN}',
    b"[" * 1500 + b"]" * 1500,
])
def test_bad_json(environment, content):
    assert_error(upload(environment[0], content), 422, "INVALID_FILE")


@pytest.mark.parametrize("content", [b"not an image", image_bytes("PNG"), image_bytes()[:-32]])
def test_bad_jpeg(environment, content):
    assert_error(upload(environment[0], content, "image", "image/jpeg", "x.jpg"), 422, "INVALID_FILE")


def test_wrong_media_purpose_and_multipart(environment):
    client, _, _ = environment
    assert_error(upload(client, encoded(dataset()), media="text/plain"), 415, "UNSUPPORTED_MEDIA_TYPE")
    assert_error(upload(client, image_bytes(), "image", "image/png"), 415, "UNSUPPORTED_MEDIA_TYPE")
    assert_error(upload(client, b"x", purpose="unknown"), 422, "INVALID_FILE")
    assert_error(client.post(URL, json={}, headers=AUTH), 415, "UNSUPPORTED_MEDIA_TYPE")
    assert_error(client.post(URL, files={"file": ("x", b"x", "application/json")}, headers=AUTH),
                 422, "INVALID_FILE")


def test_exact_limit(environment, monkeypatch):
    client, _, _ = environment
    payload = encoded(dataset())
    monkeypatch.setenv("FILE_MAX_BYTES", str(len(payload)))
    assert upload(client, payload).status_code == 201
    assert_error(upload(client, payload + b" "), 413, "FILE_TOO_LARGE")
    assert_error(upload(client, b"x" * (len(payload) + 70_000)), 413, "FILE_TOO_LARGE")


def test_auth_ownership_and_missing_refs(environment, monkeypatch):
    client, repo, _ = environment
    assert_error(upload(client, encoded(dataset()), headers={}), 401, "UNAUTHENTICATED")
    key = upload(client, image_bytes(), "image", "image/jpeg", "a.jpg").json()["file_id"]
    assert_error(client.get(f"{URL}/unknown/content", headers=AUTH), 404, "FILE_NOT_FOUND")
    assert_error(client.post("/internal/v1/files/resolve", json={"file_ids": [key]}),
                 401, "UNAUTHENTICATED")
    assert_error(client.post("/internal/v1/files/resolve", headers=AUTH,
                             json={"file_ids": [key], "purpose": "training"}), 422, "INVALID_FILE")
    assert_error(upload(client, encoded(dataset("file_unknown"))), 422, "INVALID_FILE")
    monkeypatch.setenv("EVALVO_ACTOR_ID", "bob")
    assert_error(client.get(f"{URL}/{key}/content", headers=AUTH), 404, "FILE_NOT_FOUND")
    assert_error(client.post("/internal/v1/files/resolve", headers=AUTH,
                             json={"file_ids": [key]}), 404, "FILE_NOT_FOUND")
    assert_error(upload(client, encoded(dataset(key))), 422, "INVALID_FILE")
    assert len(repo.rows) == 1


def test_cleanup_after_database_error(environment):
    client, repo, storage = environment
    repo.fail = True
    response = upload(client, encoded(dataset()))
    assert_error(response, 500, "INTERNAL_ERROR")
    assert not list(storage.root.iterdir())
    assert "internal-database-details" not in response.text


def test_missing_disk_object(environment):
    client, repo, storage = environment
    key = upload(client, encoded(dataset())).json()["file_id"]
    storage.delete(repo.rows[key]["storage_path"])
    assert_error(client.get(f"{URL}/{key}/content", headers=AUTH), 404, "FILE_NOT_FOUND")


def test_gateway_file_size_and_stream(monkeypatch):
    monkeypatch.setenv("EVALVO_ACCESS_TOKEN", "file-test-token")
    monkeypatch.setenv("FILE_MAX_BYTES", "128")
    called = []

    def upstream(request):
        called.append(request)
        return httpx.Response(200, content=b"original data", headers={
            "Content-Type": "image/jpeg", "Content-Disposition": 'inline; filename="x.jpg"',
            "Cache-Control": "private, no-store",
        })

    app = create_app("gateway", {})
    install_gateway(app, httpx.MockTransport(upstream))
    with TestClient(app) as client:
        # Chunked input (no Content-Length) must still be bounded.
        rejected = client.post(URL, content=iter([b"x" * 40_000, b"x" * 40_000]),
                               headers={**AUTH, "Content-Type": "multipart/form-data; boundary=a"})
        assert_error(rejected, 413, "FILE_TOO_LARGE")
        assert not called
        response = client.get(f"{URL}/file_x/content", headers=AUTH)
        assert response.status_code == 200 and response.content == b"original data"
        assert response.headers["content-disposition"] == 'inline; filename="x.jpg"'
        assert response.headers["cache-control"] == "private, no-store"
        assert client.post("/internal/v1/files/resolve", headers=AUTH).status_code == 404


def test_malformed_multipart(environment):
    client, _, _ = environment
    response = client.post(URL, content=b"--wrong\r\n",
                           headers={**AUTH, "Content-Type": "multipart/form-data; boundary=correct"})
    assert_error(response, 422, "INVALID_FILE")


def test_image_pixel_limit(environment, monkeypatch):
    import file_validation
    monkeypatch.setattr(file_validation, "MAX_IMAGE_PIXELS", 8)
    assert_error(upload(environment[0], image_bytes(), "image", "image/jpeg", "a.jpg"), 422, "INVALID_FILE")


def test_gateway_streams_error_envelope(monkeypatch):
    monkeypatch.setenv("EVALVO_ACCESS_TOKEN", "file-test-token")

    def upstream(request):
        return httpx.Response(404, json={"error": {"code": "FILE_NOT_FOUND"}})

    app = create_app("gateway", {})
    install_gateway(app, httpx.MockTransport(upstream))
    with TestClient(app) as client:
        response = client.get(f"{URL}/file_absent/content", headers=AUTH)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "FILE_NOT_FOUND"
