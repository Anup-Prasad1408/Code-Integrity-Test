from pathlib import Path

SUPPORTED_EXTENSIONS = {".py": "Python", ".cpp": "C++", ".java": "Java"}

def detect_language(filename: str) -> str | None:
    return SUPPORTED_EXTENSIONS.get(Path(filename).suffix.lower())
