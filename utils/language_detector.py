"""Extension detection sourced from the registered language adapters."""
from pathlib import Path
from parsers.registry import registry
import parsers.adapters  # noqa: F401 - register built-in language adapters

LANGUAGE_MAP = registry.extension_map()

def get_extension(filename: str) -> str:
    if not filename:
        return ""
    return Path(str(filename).replace("\\", "/")).suffix.lower()

def detect_language(filename: str) -> str | None:
    return LANGUAGE_MAP.get(get_extension(filename))

def is_supported_extension(filename: str) -> bool:
    return get_extension(filename) in LANGUAGE_MAP
