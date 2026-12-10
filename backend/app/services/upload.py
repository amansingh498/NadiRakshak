import io
import os
import re
import uuid
from pathlib import Path
from typing import Optional

from PIL import Image, UnidentifiedImageError

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_CSV_BYTES = 2 * 1024 * 1024  # 2 MB

ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/jpg", "image/png", "image/webp"}
ALLOWED_CSV_MIME_TYPES = {"text/csv", "application/csv", "text/plain", "application/vnd.ms-excel"}

_POLYGLOT_MARKERS = (b"<script", b"<?php", b"<html", b"<svg", b"#!/")


class UploadValidationError(ValueError):
    """Raised when an uploaded file fails size, MIME, magic-byte, or content checks."""


def sanitize_filename(filename: Optional[str], forced_ext: str) -> str:
    """Return a safe UUID-based filename with no path traversal."""
    base = Path(filename or "upload").name
    safe_stem = re.sub(r"[^A-Za-z0-9_-]", "_", Path(base).stem)[:32] or "file"
    return f"{safe_stem}_{uuid.uuid4().hex}{forced_ext}"


def _detect_image_format(data: bytes) -> Optional[str]:
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "WEBP"
    return None


def validate_and_strip_image(
    content: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> tuple[bytes, str]:
    """
    Validate an uploaded image (size, MIME, magic bytes, polyglot markers, Pillow decode)
    and re-encode without EXIF metadata.
    """
    if not content:
        raise UploadValidationError("Uploaded image is empty.")
    if len(content) > MAX_IMAGE_BYTES:
        raise UploadValidationError(f"Image exceeds max size of {MAX_IMAGE_BYTES} bytes.")

    if content_type and content_type.lower() not in ALLOWED_IMAGE_MIME_TYPES:
        raise UploadValidationError(f"Unsupported image MIME type: {content_type}")

    detected_fmt = _detect_image_format(content)
    if detected_fmt is None:
        raise UploadValidationError(
            "Invalid image magic bytes; only JPEG, PNG, and WebP are allowed."
        )

    lower_sample = content[:4096].lower()
    if any(marker in lower_sample for marker in _POLYGLOT_MARKERS):
        raise UploadValidationError("Rejected potential polyglot payload in image.")

    try:
        with Image.open(io.BytesIO(content)) as probe:
            probe.verify()
        with Image.open(io.BytesIO(content)) as img:
            clean_img = (
                img.convert("RGB") if detected_fmt == "JPEG" and img.mode != "RGB" else img.copy()
            )
            out_buf = io.BytesIO()
            clean_img.save(out_buf, format=detected_fmt)
            stripped_bytes = out_buf.getvalue()
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise UploadValidationError("Corrupted or invalid image file.") from exc

    ext_map = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
    safe_name = sanitize_filename(filename, ext_map[detected_fmt])
    return stripped_bytes, safe_name


def save_upload_outside_webroot(upload_dir: str, safe_filename: str, data: bytes) -> str:
    """Persist validated bytes into a directory outside the web root and return storage key."""
    base_dir = Path(upload_dir).resolve()
    os.makedirs(base_dir, exist_ok=True)
    target = (base_dir / safe_filename).resolve()
    if base_dir not in target.parents:
        raise UploadValidationError("Invalid upload path.")
    target.write_bytes(data)
    return safe_filename


def validate_csv_upload(
    content: bytes,
    filename: Optional[str] = None,
    content_type: Optional[str] = None,
) -> str:
    """Validate uploaded CSV size, MIME, non-binary content, and UTF-8 encoding."""
    if not content:
        raise UploadValidationError("Uploaded CSV is empty.")
    if len(content) > MAX_CSV_BYTES:
        raise UploadValidationError(f"CSV exceeds max size of {MAX_CSV_BYTES} bytes.")
    if content_type and content_type.lower() not in ALLOWED_CSV_MIME_TYPES:
        raise UploadValidationError(f"Unsupported CSV MIME type: {content_type}")
    if (
        b"\x00" in content
        or _detect_image_format(content) is not None
        or content.startswith(b"%PDF")
    ):
        raise UploadValidationError("Binary file rejected; expected UTF-8 CSV text.")
    try:
        return content.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise UploadValidationError("CSV file must be valid UTF-8 text.") from exc
