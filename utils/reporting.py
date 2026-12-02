from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone

FIELDS = ["name", "language", "line_count", "size_bytes", "sha256"]


def build_csv_inventory(records: list[dict]) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=FIELDS)
    writer.writeheader()
    for record in records:
        writer.writerow({field: record.get(field, "") for field in FIELDS})
    return buffer.getvalue().encode("utf-8-sig")


def build_json_manifest(records: list[dict]) -> bytes:
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "file_count": len(records),
        "files": [{field: record.get(field) for field in FIELDS} for record in records],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
