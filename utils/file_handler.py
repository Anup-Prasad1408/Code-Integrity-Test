from __future__ import annotations

import hashlib
import io
import zipfile
from pathlib import Path
from typing import Iterable

from utils.language_detector import detect_language

MAX_FILE_SIZE = 5 * 1024 * 1024
MAX_FILES_PER_BATCH = 20


def _read_uploaded(uploaded) -> bytes:
    if hasattr(uploaded, "getvalue"):
        return uploaded.getvalue()
    if isinstance(uploaded, (bytes, bytearray)):
        return bytes(uploaded)
    raise TypeError("Unsupported uploaded file object")


def validate_and_process_file(uploaded) -> tuple[dict | None, str | None]:
    name = Path(getattr(uploaded, "name", "unnamed")).name
    language = detect_language(name)
    if language is None:
        return None, "Unsupported extension. Use .py, .cpp or .java."
    try:
        raw = _read_uploaded(uploaded)
    except Exception:
        return None, "Could not read this file. Please try uploading it again."
    if not raw:
        return None, "The file is empty."
    if len(raw) > MAX_FILE_SIZE:
        return None, f"File exceeds the {MAX_FILE_SIZE // (1024 * 1024)} MiB per-file limit."
    if b"\x00" in raw:
        return None, "Binary or NUL-containing content is not accepted."

    try:
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            content = raw.decode("utf-16")
        else:
            content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, "Unsupported text encoding. Use UTF-8 or BOM-marked UTF-16."

    if not content.strip():
        return None, "The file contains only whitespace."

    digest = hashlib.sha256(raw).hexdigest()
    size = len(raw)
    lines = len(content.splitlines())
    record = {
        "id": digest,
        "name": name,
        "language": language,
        "content": content,
        "sha256": digest,
        "line_count": lines,
        "size_bytes": size,
        "size_label": _format_bytes(size),
    }
    return record, None


def _format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KiB"
    return f"{size / (1024 * 1024):.2f} MiB"


def process_multiple_files(files: Iterable) -> tuple[list[dict], list[dict]]:
    accepted: list[dict] = []
    rejected: list[dict] = []
    files = list(files)
    for index, uploaded in enumerate(files):
        name = Path(getattr(uploaded, "name", f"file-{index + 1}")).name
        if index >= MAX_FILES_PER_BATCH:
            rejected.append({"name": name, "reason": f"Batch limit is {MAX_FILES_PER_BATCH} files. Upload the remaining files in another batch."})
            continue
        record, error = validate_and_process_file(uploaded)
        if error:
            rejected.append({"name": name, "reason": error})
        else:
            accepted.append(record)
    return accepted, rejected


def create_source_archive(records: list[dict]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for record in records:
            archive.writestr(record["name"], record["content"])
    buffer.seek(0)
    return buffer.getvalue()
