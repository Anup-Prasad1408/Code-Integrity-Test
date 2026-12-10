import pytest

from parsers.base import ParseResult
from parsers.registry import AdapterRegistry


class DummyAdapter:
    language = "Python"
    extensions = (".py",)

    def parse(self, source):
        return ParseResult(
            language=self.language,
            parser_name="dummy",
            syntax_valid=True,
            node_labels=["Module"],
        )


def test_language_lookup_normalizes_case_and_whitespace():
    registry = AdapterRegistry()
    registry.register(DummyAdapter())

    assert registry.get("Python") is not None
    assert registry.get("python") is not None
    assert registry.get(" PYTHON ") is not None


def test_duplicate_language_is_rejected_case_insensitively():
    registry = AdapterRegistry()
    registry.register(DummyAdapter())

    class Duplicate:
        language = " python "
        extensions = (".pys",)

        def parse(self, source):
            return ParseResult("python", "dummy", True)

    with pytest.raises(ValueError, match="already registered"):
        registry.register(Duplicate())


def test_duplicate_extension_is_rejected():
    registry = AdapterRegistry()
    registry.register(DummyAdapter())

    class OtherAdapter:
        language = "Other"
        extensions = (".PY",)

        def parse(self, source):
            return ParseResult("Other", "dummy", True)

    with pytest.raises(ValueError, match="extension already registered"):
        registry.register(OtherAdapter())


def test_invalid_adapter_contract_is_rejected():
    class InvalidAdapter:
        language = "Invalid"
        extensions = (".invalid",)

    with pytest.raises(TypeError, match="parse"):
        AdapterRegistry().register(InvalidAdapter())


def test_invalid_extension_is_rejected():
    class InvalidExtensionAdapter:
        language = "Invalid"
        extensions = ("invalid",)

        def parse(self, source):
            return ParseResult("Invalid", "dummy", True)

    with pytest.raises(ValueError, match="Invalid file extension"):
        AdapterRegistry().register(InvalidExtensionAdapter())


def test_unsupported_language_has_unknown_syntax_status():
    result = AdapterRegistry().parse("Rust", "fn main() {}")

    assert result.parser_name == "unsupported"
    assert result.syntax_valid is None
    assert "No parser adapter" in result.error


def test_registry_rejects_non_string_source_without_calling_adapter():
    registry = AdapterRegistry()
    registry.register(DummyAdapter())

    result = registry.parse("Python", None)

    assert result.syntax_valid is False
    assert result.parser_name == "invalid input"


def test_extension_map_trims_extension_whitespace():
    class WhitespaceExtensionAdapter:
        language = "Custom"
        extensions = (" .custom ",)

        def parse(self, source):
            return ParseResult("Custom", "dummy", True)

    registry = AdapterRegistry()
    registry.register(WhitespaceExtensionAdapter())

    assert registry.extension_map() == {".custom": "Custom"}
