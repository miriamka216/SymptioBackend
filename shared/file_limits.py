"""Common size policy for the File Service and Gateway."""
import os

from starlette.requests import Request

from shared.api import ApiError

DEFAULT_FILE_MAX_BYTES = 20 * 1024 * 1024
MULTIPART_OVERHEAD_BYTES = 64 * 1024


def file_max_bytes() -> int:
    limit = int(os.getenv("FILE_MAX_BYTES", str(DEFAULT_FILE_MAX_BYTES)))
    if limit <= 0:
        raise ValueError("FILE_MAX_BYTES must be positive")
    return limit


def too_large() -> ApiError:
    return ApiError(
        413, "FILE_TOO_LARGE", "Súbor prekračuje povolenú veľkosť.",
        details={"max_size_bytes": file_max_bytes()},
    )


async def read_upload_body(request: Request) -> bytes:
    """Bound the entire multipart request, including requests without Content-Length."""
    limit = file_max_bytes() + MULTIPART_OVERHEAD_BYTES
    length = request.headers.get("content-length")
    if length is not None:
        try:
            declared = int(length)
        except ValueError:
            raise ApiError(422, "INVALID_FILE", "Neplatná dĺžka požiadavky.")
        if declared < 0:
            raise ApiError(422, "INVALID_FILE", "Neplatná dĺžka požiadavky.")
        if declared > limit:
            raise too_large()
    result = bytearray()
    async for chunk in request.stream():
        if len(result) + len(chunk) > limit:
            raise too_large()
        result.extend(chunk)
    return bytes(result)
