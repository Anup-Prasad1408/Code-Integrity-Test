"""Validated registry for language-specific parser adapters."""
from parsers.base import ParseResult


class AdapterRegistry:
    def __init__(self):
        self._adapters = {}

    @staticmethod
    def _language_key(language: str) -> str:
        if not isinstance(language, str) or not language.strip():
            raise ValueError("Language name must be a non-empty string.")
        return language.strip().casefold()

    @staticmethod
    def _validate_extensions(extensions):
        if not isinstance(extensions, (tuple, list)) or not extensions:
            raise ValueError("An adapter must define at least one file extension.")
        normalized = []
        for extension in extensions:
            if not isinstance(extension, str) or not extension.strip():
                raise ValueError("Adapter extensions must be non-empty strings.")
            extension = extension.strip().lower()
            if not extension.startswith(".") or extension == ".":
                raise ValueError(f"Invalid file extension: {extension!r}")
            if extension in normalized:
                raise ValueError(f"Duplicate extension in adapter: {extension}")
            normalized.append(extension)
        return tuple(normalized)

    def register(self, adapter):
        language = getattr(adapter, "language", None)
        key = self._language_key(language)
        parse_method = getattr(adapter, "parse", None)
        if not callable(parse_method):
            raise TypeError("Adapter must implement callable parse(source).")
        extensions = self._validate_extensions(getattr(adapter, "extensions", None))
        if key in self._adapters:
            raise ValueError(f"Adapter already registered: {language}")

        occupied = self.extension_map()
        collisions = [extension for extension in extensions if extension in occupied]
        if collisions:
            detail = ", ".join(f"{ext} ({occupied[ext]})" for ext in collisions)
            raise ValueError(f"File extension already registered: {detail}")

        self._adapters[key] = adapter

    def get(self, language: str):
        try:
            key = self._language_key(language)
        except ValueError:
            return None
        return self._adapters.get(key)

    def languages(self):
        return tuple(adapter.language for adapter in self._adapters.values())

    def adapters(self):
        return tuple(self._adapters.values())

    def extension_map(self):
        return {
            extension.strip().lower(): adapter.language
            for adapter in self._adapters.values()
            for extension in adapter.extensions
        }

    def parse(self, language: str, source: str) -> ParseResult:
        adapter = self.get(language)
        if adapter is None:
            return ParseResult(
                language=str(language), parser_name="unsupported", syntax_valid=None,
                error=f"No parser adapter registered for {language}.",
            )
        if not isinstance(source, str):
            return ParseResult(
                language=adapter.language, parser_name="invalid input", syntax_valid=False,
                error="Source code must be a string.",
            )
        result = adapter.parse(source)
        if not isinstance(result, ParseResult):
            raise TypeError(f"{adapter.language} adapter must return ParseResult.")
        if result.language.strip().casefold() != adapter.language.strip().casefold():
            raise ValueError(
                f"{adapter.language} adapter returned ParseResult for {result.language!r}."
            )
        return result


registry = AdapterRegistry()
