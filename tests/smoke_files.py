"""Real PostgreSQL + private volume + Gateway. Run inside file-service container."""
import hashlib
import json
import os
import sys
from io import BytesIO

import httpx
from PIL import Image

sys.path.insert(0, "services/file-service")
from file_repository import connect
from file_storage import LocalFileStorage
from shared.file_limits import file_max_bytes

token = os.environ.get("EVALVO_ACCESS_TOKEN")
assert token, "Generate a local access token in .env first"
actor = os.getenv("EVALVO_ACTOR_ID", "local-user")
auth = {"Authorization": f"Bearer {token}"}
created = []


def expect_error(response, status, code):
    assert response.status_code == status, (response.status_code, code)
    assert response.json()["error"]["code"] == code


def upload(client, filename, content, purpose, media_type):
    response = client.post("/api/v1/files", headers=auth,
                           files={"file": (filename, content, media_type)},
                           data={"purpose": purpose})
    if response.status_code == 201:
        created.append(response.json()["file_id"])
    return response


def verify_persistence(metadata, original):
    with connect() as conn:
        row = conn.execute(
            "SELECT owner_id, storage_path, sha256, size_bytes FROM files WHERE file_id=%s",
            (metadata["file_id"],),
        ).fetchone()
    assert row and row["owner_id"] == actor
    assert row["size_bytes"] == len(original)
    assert row["sha256"] == hashlib.sha256(original).hexdigest()
    assert LocalFileStorage.from_environment().get_path(row["storage_path"]).read_bytes() == original


try:
    with (
        httpx.Client(base_url="http://gateway:8000", timeout=45, trust_env=False) as gateway,
        httpx.Client(base_url="http://127.0.0.1:8000", timeout=45, trust_env=False) as private,
    ):
        ready = private.get("/readyz")
        assert ready.status_code == 200 and ready.json()["checks"] == {"postgres": "ok", "storage": "ok"}
        expect_error(gateway.post("/api/v1/files"), 401, "UNAUTHENTICATED")

        stream = BytesIO()
        Image.new("RGB", (4, 4), "red").save(stream, format="JPEG")
        jpeg = stream.getvalue()
        response = upload(gateway, "smoke.jpg", jpeg, "image", "image/jpeg")
        assert response.status_code == 201, response.status_code
        image = response.json()
        verify_persistence(image, jpeg)
        image_id = image["file_id"]
        response = gateway.get(f"/api/v1/files/{image_id}/content", headers=auth)
        assert response.status_code == 200 and response.content == jpeg
        assert response.headers["content-type"] == "image/jpeg"
        assert response.headers["content-disposition"].startswith("inline;")

        training = json.dumps({"examples": [{"messages": [
            {"role": "user", "content": [{"type": "text", "text": "Opíš obrázok."},
                                         {"type": "image", "file_id": image_id}]},
            {"role": "assistant", "content": [{"type": "text", "text": "Červený obrázok."}]},
        ]}]}, ensure_ascii=False).encode("utf-8")
        response = upload(gateway, "smoke-training.json", training, "training", "application/json")
        assert response.status_code == 201, response.status_code
        dataset = response.json()
        verify_persistence(dataset, training)
        response = gateway.get(f"/api/v1/files/{dataset['file_id']}/content", headers=auth)
        assert response.status_code == 200 and response.content == training

        payload = {"file_ids": [image_id], "purpose": "image"}
        expect_error(private.post("/internal/v1/files/resolve", json=payload), 401, "UNAUTHENTICATED")
        response = private.post("/internal/v1/files/resolve", json=payload, headers=auth)
        assert response.status_code == 200 and response.json() == {"files": [image]}
        assert gateway.post("/internal/v1/files/resolve", json=payload, headers=auth).status_code == 404

        expect_error(upload(gateway, "bad.json", b'{"examples":[]}', "training", "application/json"),
                     422, "INVALID_FILE")
        expect_error(upload(gateway, "bad.jpg", b"not a jpeg", "image", "image/jpeg"), 422, "INVALID_FILE")
        expect_error(upload(gateway, "bad.png", b"png", "image", "image/png"), 415, "UNSUPPORTED_MEDIA_TYPE")
        expect_error(upload(gateway, "oversized.json", b"x" * (file_max_bytes() + 1),
                            "training", "application/json"), 413, "FILE_TOO_LARGE")
        expect_error(gateway.get("/api/v1/files/file_missing/content", headers=auth), 404, "FILE_NOT_FOUND")
finally:
    # Remove only this run's successfully created test rows and matching bytes.
    if created:
        with connect() as conn:
            rows = conn.execute(
                "DELETE FROM files WHERE owner_id=%s AND file_id=ANY(%s) RETURNING storage_path",
                (actor, created),
            ).fetchall()
        storage = LocalFileStorage.from_environment()
        for row in rows:
            storage.delete(row["storage_path"])

print("PASS: file upload, validation, PostgreSQL, volume, download, resolver and Gateway")
