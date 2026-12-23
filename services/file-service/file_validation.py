"""Validate actual file contents, not only the caller's MIME type."""
import json
import warnings
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from shared.api import ApiError
from shared.file_limits import file_max_bytes, too_large

MEDIA_TYPES = {"training": "application/json", "image": "image/jpeg"}
MAX_IMAGE_PIXELS = 25_000_000


def invalid(field: str, reason: str) -> ApiError:
    return ApiError(
        422, "INVALID_FILE", "Súbor nemá platný formát.",
        details={"fields": [{"field": field, "reason": reason}]},
    )


def check_object(value, keys, field):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise invalid(field, "Očakávané polia: " + ", ".join(sorted(keys)))


def check_list(value, field):
    if not isinstance(value, list) or not value:
        raise invalid(field, "Očakáva sa neprázdny zoznam.")


def nonempty_string(value):
    return isinstance(value, str) and bool(value.strip())


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def reject_constant(_):
    raise ValueError("Non-standard JSON constant")


def validate_training_json(content: bytes) -> set[str]:
    """Return unique image references; ownership lookup happens in the service."""
    try:
        dataset = json.loads(
            content.decode("utf-8"),
            object_pairs_hook=unique_object,
            parse_constant=reject_constant,
        )
    except (ValueError, RecursionError):
        raise invalid("file", "Očakáva sa platný UTF-8 JSON.") from None

    references = set()
    check_object(dataset, {"examples"}, "file")
    check_list(dataset["examples"], "examples")
    for i, example in enumerate(dataset["examples"]):
        ep = f"examples[{i}]"
        check_object(example, {"messages"}, ep)
        check_list(example["messages"], ep + ".messages")
        seen_user = False
        has_target = False
        for j, message in enumerate(example["messages"]):
            mp = f"{ep}.messages[{j}]"
            check_object(message, {"role", "content"}, mp)
            role = message["role"]
            if role not in ("system", "user", "assistant"):
                raise invalid(mp + ".role", "Povolené roly: system, user, assistant.")
            if role == "user":
                seen_user = True
            check_list(message["content"], mp + ".content")
            for k, part in enumerate(message["content"]):
                cp = f"{mp}.content[{k}]"
                if not isinstance(part, dict):
                    raise invalid(cp, "Očakáva sa objekt.")
                if part.get("type") == "text":
                    check_object(part, {"type", "text"}, cp)
                    if not nonempty_string(part["text"]):
                        raise invalid(cp + ".text", "Text nesmie byť prázdny.")
                    if role == "assistant" and seen_user:
                        has_target = True
                elif part.get("type") == "image":
                    check_object(part, {"type", "file_id"}, cp)
                    ref = part["file_id"]
                    if not nonempty_string(ref) or len(ref) > 128:
                        raise invalid(cp + ".file_id", "Neplatný identifikátor obrázka.")
                    references.add(ref)
                else:
                    raise invalid(cp + ".type", "Povolené typy: text, image.")
        if not has_target:
            raise invalid(ep + ".messages", "Príklad musí obsahovať vstup user a následný text assistant.")
    return references


def validate_jpeg(content: bytes) -> None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(content)) as image:
                if image.format != "JPEG":
                    raise invalid("file", "Obsah nie je JPEG.")
                if image.width * image.height > MAX_IMAGE_PIXELS:
                    raise invalid("file", "Obrázok prekračuje limit 25 miliónov pixelov.")
                image.verify()
            # verify() alone does not decode all JPEG pixel data.
            with Image.open(BytesIO(content)) as image:
                image.load()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError,
            Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise invalid("file", "Obsah nie je platný alebo bezpečne čitateľný JPEG.") from None


def validate_file(content: bytes, purpose: str, media_type: str) -> set[str]:
    if len(content) > file_max_bytes():
        raise too_large()
    if purpose not in MEDIA_TYPES:
        raise invalid("purpose", "Povolené hodnoty: training, image.")
    if media_type != MEDIA_TYPES[purpose]:
        raise ApiError(415, "UNSUPPORTED_MEDIA_TYPE", "Nepodporovaný typ súboru.")
    if not content:
        raise invalid("file", "Súbor je prázdny.")
    if purpose == "training":
        return validate_training_json(content)
    validate_jpeg(content)
    return set()
