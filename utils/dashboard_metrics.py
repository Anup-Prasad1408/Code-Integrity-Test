from collections import Counter


def _format_bytes(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KiB"
    return f"{size / (1024 * 1024):.2f} MiB"


def calculate_workspace_metrics(records: list[dict]) -> dict:
    file_count = len(records)
    total_size = sum(item.get("size_bytes", 0) for item in records)
    total_lines = sum(item.get("line_count", 0) for item in records)
    language_counts = dict(Counter(item.get("language", "Unknown") for item in records))
    average = total_size / file_count if file_count else 0
    return {
        "file_count": file_count,
        "line_count": total_lines,
        "language_count": len(language_counts),
        "language_counts": language_counts,
        "total_size_bytes": total_size,
        "total_size_label": _format_bytes(total_size),
        "average_size_bytes": average,
        "average_size_label": _format_bytes(int(average)),
    }
