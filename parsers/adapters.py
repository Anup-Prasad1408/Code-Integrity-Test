"""Built-in parser adapters for Python, JavaScript and C."""
from __future__ import annotations

import ast
import re

from parsers.base import ParseResult
from parsers.normalization import canonical_kind, language_neutral_features, logic_features, semantic_features
from parsers.registry import registry
from parsers.source_utils import strip_c_comments


_JS_IGNORED_FIELDS = {"type", "loc", "range", "tokens", "comments", "raw"}


def _children(language: str, node):
    """Yield (field_name, child_node) pairs in parser-defined source order."""
    if language == "Python":
        for field_name, value in ast.iter_fields(node):
            values = value if isinstance(value, list) else [value]
            for child in values:
                if isinstance(child, ast.AST):
                    yield field_name, child
    elif language == "JavaScript":
        for field_name, value in vars(node).items():
            if field_name in _JS_IGNORED_FIELDS:
                continue
            values = value if isinstance(value, list) else [value]
            for child in values:
                if isinstance(getattr(child, "type", None), str):
                    yield field_name, child
    elif language == "C":
        for field_name, child in node.children():
            if child is not None:
                yield field_name, child


def _walk_features(language: str, root, include_v4: bool = False):
    raw_labels = []
    raw_edges = []
    normalized_labels = []
    role_edges = []
    semantic = []
    shapes = []
    logic = []

    def walk(node, parent_raw=None, parent_normalized=None, field_name=None):
        if language == "Python":
            raw_kind = type(node).__name__
        elif language == "JavaScript":
            raw_kind = getattr(node, "type", None)
            if not isinstance(raw_kind, str):
                return
        else:
            raw_kind = type(node).__name__

        normalized_kind = canonical_kind(language, raw_kind)
        raw_labels.append(raw_kind)
        normalized_labels.append(normalized_kind)
        semantic.extend(semantic_features(language, node, raw_kind))
        logic.extend(logic_features(language, node, raw_kind))

        if parent_raw is not None:
            raw_edges.append(f"{parent_raw}>{raw_kind}")
            role_edges.append(f"{parent_normalized}:{field_name}>{normalized_kind}")

        child_groups = {}
        children = list(_children(language, node))
        for child_field, child in children:
            child_kind = type(child).__name__ if language != "JavaScript" else getattr(child, "type", "Unknown")
            child_groups.setdefault(child_field, []).append(canonical_kind(language, child_kind))
        if child_groups:
            field_shapes = ";".join(
                f"{field}=[{','.join(kinds)}]" for field, kinds in child_groups.items()
            )
            shapes.append(f"NODE_SHAPE:{normalized_kind}({field_shapes})")
        for child_field, child in children:
            walk(child, raw_kind, normalized_kind, child_field)

    walk(root)
    if include_v4:
        try:
            v4 = language_neutral_features(language, root)
        except Exception:
            # Experimental features must not invalidate established AST parsing.
            v4 = []
    else:
        v4 = []
    return raw_labels, raw_edges, normalized_labels, role_edges, semantic, shapes, logic, v4


def _metrics(normalized_labels: list[str]) -> dict:
    return {
        "functions": normalized_labels.count("FUNCTION_DEF"),
        "classes": normalized_labels.count("CLASS_DEF"),
        "branches": normalized_labels.count("CONDITIONAL") + normalized_labels.count("CONDITIONAL_EXPR"),
        "loops": normalized_labels.count("LOOP"),
    }


def _feature_fragment(language: str, name: str, start: int, end: int, node, source: str, snippet: str | None = None) -> dict:
    labels, edges, normalized, role_edges, semantic, shapes, logic, v4_features = _walk_features(language, node, include_v4=True)
    lines = source.splitlines()
    snippet = snippet if snippet is not None else "\n".join(lines[max(0, start - 1):end])
    return {
        "name": name or "<anonymous>", "language": language,
        "start_line": start, "end_line": max(start, end), "source": snippet,
        "node_labels": labels, "edges": edges, "normalized_labels": normalized,
        "role_edges": role_edges, "semantic_features": semantic,
        "shape_features": shapes, "logic_features": logic, "v4_features": v4_features,
    }


def _c_function_bounds(source: str, start_line: int, start_column: int = 1) -> tuple[int, int, int, int]:
    """Find a C function's closing brace while ignoring braces in comments/strings."""
    coord_offset = sum(len(line) for line in source.splitlines(keepends=True)[:max(0, start_line - 1)]) + max(0, start_column - 1)
    boundary = max(source.rfind(";", 0, coord_offset), source.rfind("}", 0, coord_offset))
    start_offset = boundary + 1
    for directive in re.finditer(r"(?m)^[ \t]*#.*(?:\r?\n|$)", source[:coord_offset]):
        if directive.start() >= start_offset:
            start_offset = directive.end()
    while start_offset < coord_offset and source[start_offset].isspace():
        start_offset += 1
    index = start_offset
    state, depth, opened = "normal", 0, False
    i = index
    while i < len(source):
        char = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""
        if state == "normal":
            if char == '"': state = "string"
            elif char == "'": state = "character"
            elif char == "/" and nxt == "*": state = "block"; i += 1
            elif char == "/" and nxt == "/": state = "line"; i += 1
            elif char == "{": depth += 1; opened = True
            elif char == "}" and opened:
                depth -= 1
                if depth == 0:
                    return start_offset, i + 1, source.count("\n", 0, start_offset) + 1, source.count("\n", 0, i) + 1
        elif state in {"string", "character"}:
            if char == "\\": i += 1
            elif (state == "string" and char == '"') or (state == "character" and char == "'"): state = "normal"
        elif state == "line" and char == "\n": state = "normal"
        elif state == "block" and char == "*" and nxt == "/": state = "normal"; i += 1
        i += 1
    return start_offset, len(source), source.count("\n", 0, start_offset) + 1, source.count("\n") + 1


def _python_fragments(tree, source: str) -> list[dict]:
    found = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found.append(_feature_fragment(
                "Python", node.name, node.lineno, node.end_lineno or node.lineno,
                node, source, ast.get_source_segment(source, node),
            ))
    return found


def _javascript_fragments(tree, source: str) -> list[dict]:
    found = []
    seen = set()

    def visit(node, inherited_name=None):
        kind = getattr(node, "type", None)
        name = inherited_name
        ident = getattr(node, "id", None)
        if kind in {"FunctionDeclaration", "FunctionExpression", "ArrowFunctionExpression"}:
            name = getattr(ident, "name", None) or name or "<anonymous>"
            loc = getattr(node, "loc", None)
            start = getattr(getattr(loc, "start", None), "line", None)
            end = getattr(getattr(loc, "end", None), "line", None)
            if start and end:
                key = (start, end, name)
                if key not in seen:
                    seen.add(key)
                    source_range = getattr(node, "range", None)
                    snippet = source[source_range[0]:source_range[1]] if source_range else None
                    found.append(_feature_fragment("JavaScript", name, start, end, node, source, snippet))
        if not hasattr(node, "__dict__"):
            return
        method_name = getattr(getattr(node, "key", None), "name", None) if kind == "MethodDefinition" else None
        for field_name, value in vars(node).items():
            if field_name in _JS_IGNORED_FIELDS:
                continue
            values = value if isinstance(value, (list, tuple)) else [value]
            for child in values:
                if getattr(child, "type", None):
                    child_name = None
                    if kind == "MethodDefinition" and field_name == "value":
                        child_name = method_name
                    if kind == "VariableDeclarator" and field_name == "init":
                        child_name = getattr(getattr(node, "id", None), "name", None)
                    visit(child, child_name)

    visit(tree)
    return found


class PythonAdapter:
    language, extensions = "Python", (".py",)

    def parse(self, source: str) -> ParseResult:
        try:
            tree = ast.parse(source)
            labels, edges, normalized, role_edges, semantic, shapes, logic, _ = _walk_features(self.language, tree)
            try:
                fragments = _python_fragments(tree, source)
            except Exception:
                fragments = []
            return ParseResult(
                self.language, "native Python AST", True, labels, edges,
                normalized_labels=normalized, role_edges=role_edges,
                semantic_features=semantic, shape_features=shapes, logic_features=logic, metrics=_metrics(normalized),
                fragments=fragments,
            )
        except SyntaxError as exc:
            return ParseResult(
                self.language, "native Python AST", False,
                error=f"Line {exc.lineno or '?'}: {exc.msg}",
            )


class JavaScriptAdapter:
    language, extensions = "JavaScript", (".js",)

    def parse(self, source: str) -> ParseResult:
        try:
            import esprima
        except ImportError:
            return ParseResult(
                self.language, "unavailable", None,
                error="Install esprima to enable JavaScript AST parsing.",
            )

        try:
            try:
                try:
                    tree = esprima.parseScript(source, loc=True, range=True)
                except TypeError:
                    tree = esprima.parseScript(source)
            except Exception:
                try:
                    tree = esprima.parseModule(source, loc=True, range=True)
                except TypeError:
                    tree = esprima.parseModule(source)
            labels, edges, normalized, role_edges, semantic, shapes, logic, _ = _walk_features(self.language, tree)
            try:
                fragments = _javascript_fragments(tree, source)
            except Exception:
                fragments = []
            return ParseResult(
                self.language, "Esprima AST", True, labels, edges,
                normalized_labels=normalized, role_edges=role_edges,
                semantic_features=semantic, shape_features=shapes, logic_features=logic, metrics=_metrics(normalized),
                fragments=fragments,
            )
        except Exception as exc:
            return ParseResult(
                self.language, "Esprima AST", False,
                error=f"{type(exc).__name__}: {exc}",
            )


class CAdapter:
    language, extensions = "C", (".c",)

    def parse(self, source: str) -> ParseResult:
        try:
            from pycparser import c_parser
        except ImportError:
            return ParseResult(
                self.language, "unavailable", None,
                error="Install pycparser to enable C AST parsing.",
            )

        try:
            # pycparser accepts preprocessed C. The current adapter removes
            # directive lines and comments; complex macros/extensions may need
            # a real C preprocessor and are reported as parser failures.
            cleaned = re.sub(r"(?m)^[ \t]*#.*$", "", strip_c_comments(source))
            tree = c_parser.CParser().parse(cleaned)
            labels, edges, normalized, role_edges, semantic, shapes, logic, _ = _walk_features(self.language, tree)
            fragments = []
            try:
                for node in tree.ext:
                    if type(node).__name__ == "FuncDef":
                        declaration = getattr(node, "decl", None)
                        name = getattr(declaration, "name", "<anonymous>")
                        coord = getattr(node, "coord", None)
                        start = getattr(coord, "line", 1) or 1
                        start_column = getattr(coord, "column", 1) or 1
                        source_start, source_end, start, end = _c_function_bounds(source, start, start_column)
                        fragments.append(_feature_fragment(
                            self.language, name, start, end, node, source,
                            source[source_start:source_end],
                        ))
            except Exception:
                fragments = []
            return ParseResult(
                self.language, "pycparser AST", True, labels, edges,
                normalized_labels=normalized, role_edges=role_edges,
                semantic_features=semantic, shape_features=shapes, logic_features=logic, metrics=_metrics(normalized),
                fragments=fragments,
            )
        except Exception as exc:
            return ParseResult(
                self.language, "pycparser AST", False,
                error=f"{type(exc).__name__}: {exc}",
            )


# Importing this module registers the built-ins once through Python's module cache.
for _adapter in (PythonAdapter(), JavaScriptAdapter(), CAdapter()):
    if registry.get(_adapter.language) is None:
        registry.register(_adapter)
