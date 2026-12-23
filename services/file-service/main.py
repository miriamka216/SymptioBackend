"""Public file API and private batch resolver."""
import logging
import os
from typing import Annotated, Literal

from fastapi import Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from python_multipart.exceptions import MultipartParseError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException
from starlette.formparsers import MultiPartException

from file_repository import CommitUncertain, FileRepository, schema_ready
from file_storage import LocalFileStorage
from file_validation import invalid, validate_file
from shared.api import ApiError, authenticate
from shared.file_limits import file_max_bytes, read_upload_body, too_large
from shared.health import create_app

Purpose = Literal["training", "image"]
FileId = Annotated[str, StringConstraints(min_length=1, max_length=128)]
PUBLIC_FIELDS = ("file_id", "filename", "purpose", "media_type", "size_bytes", "status")


class FileMetadata(BaseModel):
    file_id: str
    filename: str
    purpose: Purpose
    media_type: Literal["application/json", "image/jpeg"]
    size_bytes: int
    status: Literal["ready"]


class ResolveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_ids: list[FileId] = Field(min_length=1, max_length=100)
    purpose: Purpose | None = None


class ResolveResponse(BaseModel):
    files: list[FileMetadata]


def public_metadata(row):
    return {key: row[key] for key in PUBLIC_FIELDS}


def not_found(file_id):
    return ApiError(
        404, "FILE_NOT_FOUND", "Súbor neexistuje alebo k nemu nie je prístup.",
        details={"file_id": file_id},
    )


def safe_filename(name):
    name = (name or "").replace("\\", "/").rsplit("/", 1)[-1]
    if not name or name in (".", "..") or len(name.encode("utf-8")) > 255 or any(
        ord(char) < 32 or ord(char) == 127 for char in name
    ):
        raise invalid("file", "Neplatný názov súboru.")
    return name


UPLOAD_SCHEMA = {
    "requestBody": {
        "required": True,
        "content": {
            "multipart/form-data": {
                "schema": {
                    "type": "object",
                    "required": ["file", "purpose"],
                    "properties": {
                        "file": {"type": "string", "format": "binary"},
                        "purpose": {"type": "string", "enum": ["training", "image"]},
                    },
                }
            }
        },
    }
}


async def parse_upload(request):
    media = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media != "multipart/form-data":
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Očakáva sa multipart/form-data.")

    # Limit bytes before invoking the multipart parser (also on direct service calls).
    body = await read_upload_body(request)
    sent = False

    async def receive():
        nonlocal sent
        if sent:
            return {"type": "http.request", "body": b"", "more_body": False}
        sent = True
        return {"type": "http.request", "body": body, "more_body": False}

    buffered = Request(request.scope, receive)
    try:
        async with buffered.form(max_files=1, max_fields=1) as form:
            uploaded = form.get("file")
            purpose = form.get("purpose")
            if set(form.keys()) != {"file", "purpose"} or not isinstance(uploaded, UploadFile) or not isinstance(purpose, str):
                raise invalid("file", "Povinné multipart polia: file, purpose.")
            if uploaded.size is not None and uploaded.size > file_max_bytes():
                raise too_large()
            content = await uploaded.read(file_max_bytes() + 1)
            if len(content) > file_max_bytes():
                raise too_large()
            filename = safe_filename(uploaded.filename)
            media_type = (uploaded.content_type or "").split(";", 1)[0].strip().lower()
            return content, filename, purpose, media_type
    except (HTTPException, MultiPartException, MultipartParseError):
        raise invalid("file", "Neplatný multipart formulár.") from None


def create_file_app(storage=None, repository=None):
    repository = repository if repository is not None else FileRepository()

    def get_storage():
        return storage if storage is not None else LocalFileStorage.from_environment()

    def storage_ready():
        root = get_storage().root
        return root.is_dir() and os.access(root, os.R_OK | os.W_OK | os.X_OK)

    app = create_app("file-service", {"postgres": schema_ready, "storage": storage_ready})

    def available_path(row):
        try:
            return get_storage().get_path(row["storage_path"])
        except (FileNotFoundError, ValueError):
            raise not_found(row["file_id"]) from None

    def lookup(actor, file_ids, purpose=None):
        rows = repository.find_many(actor, file_ids)
        result = []
        for file_id in file_ids:
            row = rows.get(file_id)
            if row is None:
                raise not_found(file_id)
            if purpose is not None and row["purpose"] != purpose:
                raise invalid("file_ids", "Súbor nemá očakávaný účel.")
            available_path(row)
            result.append(row)
        return result

    def save_upload(actor, content, filename, purpose, media_type):
        refs = validate_file(content, purpose, media_type)
        if refs:
            try:
                lookup(actor, sorted(refs), "image")
            except ApiError as exc:
                if exc.status not in (404, 422):
                    raise
                raise invalid("examples.messages.content.file_id",
                              "Odkazovaný obrázok neexistuje, nie je dostupný alebo nemá účel image.") from None
        store = get_storage()
        stored = store.save(content)
        try:
            repository.insert(stored, actor, filename, purpose, media_type)
        except CommitUncertain:
            # Commit may have succeeded. Retain bytes; reconcile operator-side.
            logging.getLogger(__name__).error("Uncertain metadata commit: %s", stored.file_id)
            raise
        except Exception:
            try:
                store.delete(stored.storage_path)
            except OSError:
                logging.getLogger(__name__).error("File cleanup failed: %s", stored.file_id)
            raise
        return {
            "file_id": stored.file_id, "filename": filename, "purpose": purpose,
            "media_type": media_type, "size_bytes": stored.size_bytes, "status": "ready",
        }

    @app.post("/api/v1/files", status_code=201, response_model=FileMetadata,
              tags=["Files"], openapi_extra=UPLOAD_SCHEMA,
              responses={413: {"description": "FILE_TOO_LARGE"},
                         415: {"description": "UNSUPPORTED_MEDIA_TYPE"},
                         422: {"description": "INVALID_FILE"}})
    async def upload(request: Request):
        data = await parse_upload(request)
        return await run_in_threadpool(save_upload, request.state.actor, *data)

    @app.get("/api/v1/files/{file_id}/content", tags=["Files"], response_class=FileResponse,
             responses={200: {"content": {"application/json": {}, "image/jpeg": {}}},
                        404: {"description": "FILE_NOT_FOUND"}})
    def download(file_id: str, request: Request):
        row = lookup(request.state.actor, [file_id])[0]
        return FileResponse(
            available_path(row), media_type=row["media_type"], filename=row["filename"],
            content_disposition_type="inline",
            headers={"X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"},
        )

    @app.post("/internal/v1/files/resolve", response_model=ResolveResponse,
              include_in_schema=False)
    def resolve(payload: ResolveRequest, request: Request):
        # Internal routes are not proxied by the Gateway. The local development
        # actor's Bearer token is validated explicitly (no caller-supplied actor).
        actor = authenticate(request.headers.get("authorization"))
        rows = lookup(actor, payload.file_ids, payload.purpose)
        return {"files": [public_metadata(row) for row in rows]}

    return app


app = create_file_app()
