"""Language-aware AST normalization for comparable, explainable features.

The normalizer deliberately removes identifier and literal *values* while
preserving operation kinds, syntax roles, and selected standard-library API
usage. It is intended for same-language comparisons, not proof of semantic
program equivalence.
"""

from __future__ import annotations

import ast


_COMMON = {
    "Python": {
        "Module": "MODULE", "FunctionDef": "FUNCTION_DEF", "AsyncFunctionDef": "FUNCTION_DEF",
        "ClassDef": "CLASS_DEF", "If": "CONDITIONAL", "IfExp": "CONDITIONAL_EXPR",
        "Match": "CONDITIONAL", "For": "LOOP", "AsyncFor": "LOOP", "While": "LOOP",
        "Return": "RETURN", "Call": "CALL", "Assign": "ASSIGNMENT",
        "AnnAssign": "ASSIGNMENT", "AugAssign": "ASSIGNMENT", "NamedExpr": "ASSIGNMENT",
        "Compare": "COMPARISON", "BinOp": "BINARY_OPERATION", "UnaryOp": "UNARY_OPERATION",
        "BoolOp": "BOOLEAN_OPERATION", "Name": "IDENTIFIER", "arg": "PARAMETER",
        "Constant": "LITERAL", "List": "COLLECTION", "Tuple": "COLLECTION",
        "Set": "COLLECTION", "Dict": "COLLECTION", "ListComp": "COMPREHENSION",
        "SetComp": "COMPREHENSION", "DictComp": "COMPREHENSION", "GeneratorExp": "COMPREHENSION",
        "comprehension": "COMPREHENSION_CLAUSE", "Attribute": "MEMBER_ACCESS",
        "Subscript": "INDEX_ACCESS", "Lambda": "FUNCTION_EXPR", "Try": "EXCEPTION_HANDLING",
        "Raise": "RAISE", "Import": "IMPORT", "ImportFrom": "IMPORT", "Break": "BREAK",
        "Continue": "CONTINUE", "Pass": "NO_OP", "Expr": "EXPRESSION_STATEMENT",
        "Assert": "ASSERTION", "With": "CONTEXT_MANAGEMENT", "AsyncWith": "CONTEXT_MANAGEMENT",
    },
    "JavaScript": {
        "Program": "MODULE", "FunctionDeclaration": "FUNCTION_DEF", "FunctionExpression": "FUNCTION_EXPR",
        "ArrowFunctionExpression": "FUNCTION_EXPR", "ClassDeclaration": "CLASS_DEF",
        "ClassExpression": "CLASS_DEF", "IfStatement": "CONDITIONAL", "ConditionalExpression": "CONDITIONAL_EXPR",
        "SwitchStatement": "CONDITIONAL", "ForStatement": "LOOP", "ForInStatement": "LOOP",
        "ForOfStatement": "LOOP", "WhileStatement": "LOOP", "DoWhileStatement": "LOOP",
        "ReturnStatement": "RETURN", "CallExpression": "CALL", "NewExpression": "CALL",
        "VariableDeclaration": "DECLARATION", "VariableDeclarator": "DECLARATOR",
        "AssignmentExpression": "ASSIGNMENT", "UpdateExpression": "ASSIGNMENT",
        "BinaryExpression": "BINARY_OPERATION", "LogicalExpression": "BOOLEAN_OPERATION",
        "UnaryExpression": "UNARY_OPERATION", "Identifier": "IDENTIFIER", "Literal": "LITERAL",
        "ArrayExpression": "COLLECTION", "ObjectExpression": "COLLECTION", "ArrayPattern": "COLLECTION",
        "ObjectPattern": "COLLECTION", "MemberExpression": "MEMBER_ACCESS", "TryStatement": "EXCEPTION_HANDLING",
        "ThrowStatement": "RAISE", "BreakStatement": "BREAK", "ContinueStatement": "CONTINUE",
        "ImportDeclaration": "IMPORT", "ExpressionStatement": "EXPRESSION_STATEMENT",
        "BlockStatement": "BLOCK", "VariableDeclaration": "DECLARATION",
    },
    "C": {
        "FileAST": "MODULE", "FuncDef": "FUNCTION_DEF", "Decl": "DECLARATION",
        "Typedef": "TYPE_DECLARATION", "TypeDecl": "TYPE", "IdentifierType": "TYPE",
        "Compound": "BLOCK", "If": "CONDITIONAL", "Switch": "CONDITIONAL",
        "For": "LOOP", "While": "LOOP", "DoWhile": "LOOP", "Return": "RETURN",
        "FuncCall": "CALL", "Assignment": "ASSIGNMENT", "BinaryOp": "BINARY_OPERATION",
        "UnaryOp": "UNARY_OPERATION", "ID": "IDENTIFIER", "Constant": "LITERAL",
        "ArrayDecl": "COLLECTION_DECLARATION", "InitList": "COLLECTION",
        "ArrayRef": "INDEX_ACCESS", "StructRef": "MEMBER_ACCESS", "Struct": "STRUCT",
        "Enum": "ENUM", "Case": "CASE", "Default": "DEFAULT", "Break": "BREAK",
        "Continue": "CONTINUE", "Pragma": "DIRECTIVE",
    },
}

_PYTHON_OPERATORS = {
    "Add": "+", "Sub": "-", "Mult": "*", "Div": "/", "FloorDiv": "//",
    "Mod": "%", "Pow": "**", "LShift": "<<", "RShift": ">>", "BitOr": "|",
    "BitXor": "^", "BitAnd": "&", "MatMult": "@", "Eq": "==", "NotEq": "!=",
    "Lt": "<", "LtE": "<=", "Gt": ">", "GtE": ">=", "Is": "is", "IsNot": "is not",
    "In": "in", "NotIn": "not in", "And": "and", "Or": "or", "Not": "not",
    "UAdd": "+", "USub": "-", "Invert": "~",
}

_API_CALLS = {
    "Python": {"sum", "len", "range", "enumerate", "zip", "map", "filter", "sorted", "min", "max", "abs", "any", "all", "print"},
    "JavaScript": {"map", "filter", "reduce", "forEach", "sort", "slice", "includes", "push", "pop", "join", "split", "parseInt", "Number", "log"},
    "C": {"printf", "scanf", "strlen", "strcmp", "strcpy", "memcpy", "malloc", "calloc", "realloc", "free"},
}

_MEMBER_NAMES = {"length", "size", "append", "push", "pop", "filter", "map", "reduce", "keys", "values"}


def canonical_kind(language: str, raw_kind: str) -> str:
    language_key = str(language).strip()
    return _COMMON.get(language_key, {}).get(raw_kind, "OTHER:" + raw_kind)


def _attr(node, name, default=None):
    if isinstance(node, dict):
        return node.get(name, default)
    return getattr(node, name, default)


def _callee_name(language: str, node) -> str | None:
    if language == "Python":
        func = _attr(node, "func")
        if isinstance(func, ast.Name):
            return func.id
        if isinstance(func, ast.Attribute):
            return func.attr
    elif language == "JavaScript":
        callee = _attr(node, "callee")
        if _attr(callee, "type") == "Identifier":
            return _attr(callee, "name")
        if _attr(callee, "type") == "MemberExpression":
            prop = _attr(callee, "property")
            return _attr(prop, "name") if not _attr(callee, "computed", False) else None
    elif language == "C":
        name = _attr(node, "name")
        if _attr(name, "name"):
            return _attr(name, "name")
    return None


def semantic_features(language: str, node, raw_kind: str) -> list[str]:
    """Return value-free, operation-oriented features for one AST node."""
    features = []
    language = str(language).strip()

    operator = None
    if language == "Python":
        if raw_kind in {"BinOp", "UnaryOp", "BoolOp", "AugAssign", "Compare"}:
            values = []
            if raw_kind == "Compare":
                values = [_attr(op, "__class__", type(op)).__name__ for op in (_attr(node, "ops", []) or [])]
            elif raw_kind == "BoolOp":
                values = [type(_attr(node, "op")).__name__]
            else:
                op = _attr(node, "op")
                values = [type(op).__name__] if op is not None else []
                if raw_kind == "AugAssign":
                    values.extend([type(_attr(node, "op")).__name__])
            for value in values:
                token = _PYTHON_OPERATORS.get(value)
                features.append("OP:" + (token or value))
    elif language == "JavaScript":
        operator = _attr(node, "operator")
        if isinstance(operator, str) and raw_kind in {
            "BinaryExpression", "LogicalExpression", "UnaryExpression", "UpdateExpression", "AssignmentExpression"
        }:
            features.append("OP:" + operator)
    elif language == "C":
        operator = _attr(node, "op")
        if isinstance(operator, str) and raw_kind in {"BinaryOp", "UnaryOp", "Assignment"}:
            features.append("OP:" + operator)

    if raw_kind in {"Call", "CallExpression", "NewExpression", "FuncCall"}:
        name = _callee_name(language, node)
        if name in _API_CALLS.get(language, set()):
            features.append("API_CALL:" + name.casefold())

    member_name = None
    if language == "Python" and raw_kind == "Attribute":
        member_name = _attr(node, "attr")
    elif language == "JavaScript" and raw_kind == "MemberExpression":
        prop = _attr(node, "property")
        if not _attr(node, "computed", False):
            member_name = _attr(prop, "name")
    elif language == "C" and raw_kind == "StructRef":
        field = _attr(node, "field")
        member_name = _attr(field, "name")
    if member_name in _MEMBER_NAMES:
        features.append("MEMBER:" + str(member_name).casefold())

    return features


def expression_signature(language: str, node, depth: int = 3) -> str:
    """Compact value-free signature for a condition/operation expression."""
    if node is None:
        return "NONE"
    language = str(language).strip()

    if language == "Python":
        raw = type(node).__name__
        if raw == "Name":
            return "IDENTIFIER"
        if raw == "Constant":
            value = _attr(node, "value")
            literal_type = "BOOL" if isinstance(value, bool) else "NUMBER" if isinstance(value, (int, float, complex)) else "STRING" if isinstance(value, str) else "OTHER"
            return "LITERAL:" + literal_type
        if raw == "Call":
            name = _callee_name(language, node)
            label = "CALL:" + (name.casefold() if name in _API_CALLS.get(language, set()) else "OTHER")
            children = [_attr(node, "args", [])]
            child_nodes = children[0] if children else []
            if depth > 0 and child_nodes:
                return label + "(" + ",".join(expression_signature(language, item, depth - 1) for item in child_nodes[:3]) + ")"
            return label
        if raw == "Attribute":
            return "MEMBER:" + (str(_attr(node, "attr")).casefold() if _attr(node, "attr") in _MEMBER_NAMES else "OTHER")
        if raw == "Subscript":
            base = expression_signature(language, _attr(node, "value"), depth - 1) if depth > 0 else "VALUE"
            return "INDEX(" + base + ")"
        if raw in {"Compare", "BinOp", "BoolOp", "UnaryOp"}:
            if raw == "Compare":
                ops = [_PYTHON_OPERATORS.get(type(op).__name__, type(op).__name__) for op in _attr(node, "ops", [])]
                left = _attr(node, "left")
                right_nodes = _attr(node, "comparators", [])
                args = [left] + list(right_nodes[:2])
                op_text = ",".join(ops)
                kind = "COMPARE"
            elif raw == "BinOp":
                op_text = _PYTHON_OPERATORS.get(type(_attr(node, "op")).__name__, "?")
                args = [_attr(node, "left"), _attr(node, "right")]
                kind = "BINARY"
            elif raw == "BoolOp":
                op_text = _PYTHON_OPERATORS.get(type(_attr(node, "op")).__name__, "?")
                args = list(_attr(node, "values", [])[:3])
                kind = "BOOLEAN"
            else:
                op_text = _PYTHON_OPERATORS.get(type(_attr(node, "op")).__name__, "?")
                args = [_attr(node, "operand")]
                kind = "UNARY"
            if depth <= 0:
                return kind + ":" + op_text
            return kind + ":" + op_text + "(" + ",".join(expression_signature(language, item, depth - 1) for item in args) + ")"
        return canonical_kind(language, raw)

    if language == "JavaScript":
        raw = _attr(node, "type", "")
        if raw == "Identifier":
            return "IDENTIFIER"
        if raw == "Literal":
            value = _attr(node, "value")
            literal_type = "BOOL" if isinstance(value, bool) else "NUMBER" if isinstance(value, (int, float)) else "STRING" if isinstance(value, str) else "OTHER"
            return "LITERAL:" + literal_type
        if raw in {"CallExpression", "NewExpression"}:
            name = _callee_name(language, node)
            label = "CALL:" + (name.casefold() if name in _API_CALLS.get(language, set()) else "OTHER")
            args = _attr(node, "arguments", [])
            if depth > 0 and args:
                return label + "(" + ",".join(expression_signature(language, item, depth - 1) for item in args[:3]) + ")"
            return label
        if raw == "MemberExpression":
            prop = _attr(node, "property")
            name = _attr(prop, "name") if not _attr(node, "computed", False) else None
            return "MEMBER:" + (str(name).casefold() if name in _MEMBER_NAMES else "OTHER")
        if raw in {"BinaryExpression", "LogicalExpression", "UnaryExpression"}:
            op = _attr(node, "operator", "?")
            args = [_attr(node, "left"), _attr(node, "right")] if _attr(node, "left") is not None else [_attr(node, "argument")]
            kind = "BOOLEAN" if raw == "LogicalExpression" else "UNARY" if raw == "UnaryExpression" else "BINARY"
            if depth <= 0:
                return kind + ":" + str(op)
            return kind + ":" + str(op) + "(" + ",".join(expression_signature(language, item, depth - 1) for item in args) + ")"
        return canonical_kind(language, raw)

    # C / pycparser
    raw = type(node).__name__
    if raw == "ID":
        return "IDENTIFIER"
    if raw == "Constant":
        kind = _attr(node, "type", "OTHER")
        return "LITERAL:" + str(kind).upper()
    if raw == "FuncCall":
        name = _callee_name(language, node)
        label = "CALL:" + (name.casefold() if name in _API_CALLS.get(language, set()) else "OTHER")
        args = _attr(node, "args")
        exprs = _attr(args, "exprs", []) if args is not None else []
        if depth > 0 and exprs:
            return label + "(" + ",".join(expression_signature(language, item, depth - 1) for item in exprs[:3]) + ")"
        return label
    if raw == "ArrayRef":
        base = expression_signature(language, _attr(node, "name"), depth - 1) if depth > 0 else "VALUE"
        return "INDEX(" + base + ")"
    if raw == "StructRef":
        field = _attr(_attr(node, "field"), "name")
        return "MEMBER:" + (str(field).casefold() if field in _MEMBER_NAMES else "OTHER")
    if raw in {"BinaryOp", "UnaryOp", "Assignment"}:
        op = _attr(node, "op", "?")
        args = [_attr(node, "left"), _attr(node, "right")] if _attr(node, "left") is not None else [_attr(node, "expr")]
        kind = "ASSIGN" if raw == "Assignment" else "UNARY" if raw == "UnaryOp" else "BINARY"
        if depth <= 0:
            return kind + ":" + str(op)
        return kind + ":" + str(op) + "(" + ",".join(expression_signature(language, item, depth - 1) for item in args) + ")"
    return canonical_kind(language, raw)


def _operator_token(language: str, op) -> str:
    if language == "Python":
        token = _PYTHON_OPERATORS.get(type(op).__name__, "?")
    elif language == "JavaScript":
        token = str(_attr(op, "operator", "?"))
    else:
        token = str(_attr(op, "op", "?"))
    return {"+=": "+", "-=": "-", "*=": "*", "/=": "/", "%=": "%"}.get(token, token)


def _identifier_name(language: str, node):
    if node is None:
        return None
    if language == "Python" and isinstance(node, ast.Name):
        return node.id
    if language == "JavaScript" and _attr(node, "type") == "Identifier":
        return _attr(node, "name")
    if language == "C" and type(node).__name__ == "ID":
        return _attr(node, "name")
    return None


def _is_expanded_update(language: str, node) -> str | None:
    """Recognize x = x + value as equivalent to x += value, without retaining names."""
    if language == "Python" and type(node).__name__ == "Assign":
        targets = _attr(node, "targets", []) or []
        value = _attr(node, "value")
        if len(targets) == 1 and type(value).__name__ == "BinOp":
            left_name = _identifier_name(language, targets[0])
            value_name = _identifier_name(language, _attr(value, "left"))
            if left_name and left_name == value_name:
                return _operator_token(language, _attr(value, "op"))
    elif language == "JavaScript" and _attr(node, "type") == "AssignmentExpression":
        if _attr(node, "operator") == "=":
            value = _attr(node, "right")
            if _attr(value, "type") == "BinaryExpression":
                left_name = _identifier_name(language, _attr(node, "left"))
                value_name = _identifier_name(language, _attr(value, "left"))
                if left_name and left_name == value_name:
                    return str(_attr(value, "operator", "?"))
    elif language == "C" and type(node).__name__ == "Assignment" and _attr(node, "op") == "=":
        value = _attr(node, "rvalue")
        if type(value).__name__ == "BinaryOp":
            left_name = _identifier_name(language, _attr(node, "lvalue"))
            value_name = _identifier_name(language, _attr(value, "left"))
            if left_name and left_name == value_name:
                return str(_attr(value, "op", "?"))
    return None


def logic_features(language: str, node, raw_kind: str) -> list[str]:
    """Capture high-value predicate, iteration, update and API patterns."""
    features = []
    if language == "Python":
        if raw_kind in {"If", "IfExp"}:
            features.append("BRANCH:" + expression_signature(language, _attr(node, "test")))
        elif raw_kind == "For":
            features.extend(("ITERATION", "LOOP_ITER:" + expression_signature(language, _attr(node, "iter"))))
        elif raw_kind == "While":
            features.extend(("ITERATION", "LOOP_TEST:" + expression_signature(language, _attr(node, "test"))))
        elif raw_kind == "comprehension":
            features.extend(("ITERATION", "LOOP_ITER:" + expression_signature(language, _attr(node, "iter"))))
            for condition in _attr(node, "ifs", []) or []:
                features.append("BRANCH:" + expression_signature(language, condition))
        elif raw_kind == "AugAssign":
            features.append("UPDATE:" + _operator_token(language, _attr(node, "op")))
        elif raw_kind == "Assign":
            update_op = _is_expanded_update(language, node)
            if update_op:
                features.append("UPDATE:" + update_op)
    elif language == "JavaScript":
        if raw_kind in {"IfStatement", "ConditionalExpression"}:
            features.append("BRANCH:" + expression_signature(language, _attr(node, "test")))
        elif raw_kind in {"ForOfStatement", "ForInStatement"}:
            features.extend(("ITERATION", "LOOP_ITER:" + expression_signature(language, _attr(node, "right"))))
        elif raw_kind in {"ForStatement", "WhileStatement", "DoWhileStatement"}:
            features.append("ITERATION")
            test = _attr(node, "test")
            if test is not None:
                features.append("LOOP_TEST:" + expression_signature(language, test))
        elif raw_kind in {"AssignmentExpression", "UpdateExpression"}:
            update_op = _is_expanded_update(language, node)
            if update_op:
                features.append("UPDATE:" + update_op)
            else:
                features.append("UPDATE:" + _operator_token(language, node))
        elif raw_kind == "CallExpression":
            name = _callee_name(language, node)
            if name in {"filter", "reduce", "map", "forEach"}:
                features.append("ITERATION")
                callee = _attr(node, "callee")
                if _attr(callee, "type") == "MemberExpression":
                    features.append("LOOP_ITER:" + expression_signature(language, _attr(callee, "object")))
                args = _attr(node, "arguments", []) or []
                callback = args[0] if args else None
                if name == "filter" and _attr(callback, "type") == "ArrowFunctionExpression":
                    features.append("BRANCH:" + expression_signature(language, _attr(callback, "body")))
                if name == "reduce" and len(args) >= 1 and _attr(callback, "type") == "ArrowFunctionExpression":
                    body = _attr(callback, "body")
                    if _attr(body, "type") in {"BinaryExpression", "LogicalExpression"}:
                        features.append("UPDATE:" + str(_attr(body, "operator", "?")))
    elif language == "C":
        if raw_kind == "If":
            features.append("BRANCH:" + expression_signature(language, _attr(node, "cond")))
        elif raw_kind in {"For", "While", "DoWhile"}:
            features.append("ITERATION")
            condition = _attr(node, "cond")
            if condition is not None:
                features.append("LOOP_TEST:" + expression_signature(language, condition))
        elif raw_kind == "Assignment":
            update_op = _is_expanded_update(language, node)
            features.append("UPDATE:" + (update_op if update_op else _operator_token(language, node)))

    return features


def _neutral_children(language: str, node):
    """Yield parser children for the language-neutral fragment feature pass."""
    if language == "Python":
        for field, value in ast.iter_fields(node):
            values = value if isinstance(value, list) else [value]
            for child in values:
                if isinstance(child, ast.AST):
                    yield field, child
    elif language == "JavaScript":
        for field, value in vars(node).items():
            if field in {"type", "loc", "range", "tokens", "comments", "raw"}:
                continue
            values = value if isinstance(value, (list, tuple)) else [value]
            for child in values:
                if getattr(child, "type", None):
                    yield field, child
    elif language == "C":
        for field, child in node.children():
            if child is not None:
                yield field, child


def _neutral_kind(language: str, node) -> str:
    return type(node).__name__ if language != "JavaScript" else str(_attr(node, "type", ""))


def _neutral_operator(language: str, node, raw_kind: str) -> str | None:
    if language == "Python":
        if raw_kind == "Compare":
            ops = [_PYTHON_OPERATORS.get(type(op).__name__, type(op).__name__) for op in (_attr(node, "ops", []) or [])]
            return ",".join(ops) or None
        if raw_kind in {"BinOp", "UnaryOp", "BoolOp", "AugAssign"}:
            op = _attr(node, "op")
            return _PYTHON_OPERATORS.get(type(op).__name__, type(op).__name__) if op is not None else None
    elif language == "JavaScript":
        operator = _attr(node, "operator")
        if isinstance(operator, str) and raw_kind in {
            "BinaryExpression", "LogicalExpression", "UnaryExpression", "UpdateExpression", "AssignmentExpression",
        }:
            if raw_kind == "UpdateExpression":
                return _canonical_update_operator(operator)
            if raw_kind == "AssignmentExpression" and operator in {"+=", "-=", "*=", "/=", "%="}:
                return _canonical_update_operator(operator)
            return operator
    elif language == "C":
        operator = _attr(node, "op")
        if isinstance(operator, str) and raw_kind in {"BinaryOp", "UnaryOp", "Assignment"}:
            if raw_kind == "UnaryOp" and operator in {"p++", "++", "p--", "--"}:
                return _canonical_update_operator(operator)
            if raw_kind == "Assignment" and operator in {"+=", "-=", "*=", "/=", "%="}:
                return _canonical_update_operator(operator)
            return operator
    return None


def _canonical_update_operator(operator: str | None) -> str:
    aliases = {
        "+=": "+", "++": "+", "p++": "+", "++p": "+",
        "-=": "-", "--": "-", "p--": "-", "--p": "-",
        "*=": "*", "/=": "/", "%=": "%",
    }
    return aliases.get(operator or "", operator or "?")


def _neutral_call_category(language: str, node, raw_kind: str) -> str:
    if language == "JavaScript" and raw_kind == "NewExpression":
        return "CONSTRUCTOR"
    if language == "Python":
        return "MEMBER" if isinstance(_attr(node, "func"), ast.Attribute) else "DIRECT"
    if language == "JavaScript":
        return "MEMBER" if _attr(_attr(node, "callee"), "type") == "MemberExpression" else "DIRECT"
    return "MEMBER" if type(_attr(node, "name")).__name__ == "StructRef" else "DIRECT"


def _neutral_identifiers(language: str, node) -> set[str]:
    if node is None:
        return set()
    raw_kind = _neutral_kind(language, node)
    identifier = _identifier_name(language, node)
    result = {identifier} if identifier else set()
    for _, child in _neutral_children(language, node):
        result.update(_neutral_identifiers(language, child))
    return result


def _neutral_update(language: str, node, raw_kind: str) -> tuple[str | None, str | None]:
    """Return (target identifier, normalized operator) for self-updates."""
    if language == "Python":
        if raw_kind == "AugAssign":
            target = _identifier_name(language, _attr(node, "target"))
            return (target, _canonical_update_operator(_neutral_operator(language, node, raw_kind))) if target else (None, None)
        if raw_kind == "Assign":
            op = _is_expanded_update(language, node)
            targets = _attr(node, "targets", []) or []
            target = _identifier_name(language, targets[0]) if len(targets) == 1 else None
            return (target, _canonical_update_operator(op)) if target and op else (None, None)
    elif language == "JavaScript":
        if raw_kind == "UpdateExpression":
            target = _identifier_name(language, _attr(node, "argument"))
            return (target, _canonical_update_operator(_neutral_operator(language, node, raw_kind))) if target else (None, None)
        if raw_kind == "AssignmentExpression":
            target = _identifier_name(language, _attr(node, "left"))
            op = _neutral_operator(language, node, raw_kind)
            if op == "=":
                op = _is_expanded_update(language, node)
            return (target, _canonical_update_operator(op)) if target and op and op != "=" else (None, None)
    elif language == "C":
        if raw_kind == "Assignment":
            target = _identifier_name(language, _attr(node, "lvalue"))
            op = _attr(node, "op")
            if op == "=":
                op = _is_expanded_update(language, node)
            return (target, _canonical_update_operator(op)) if target and op and op != "=" else (None, None)
        if raw_kind == "UnaryOp":
            op = _attr(node, "op")
            target = _identifier_name(language, _attr(node, "expr"))
            if target and op in {"p++", "++", "p--", "--"}:
                return target, _canonical_update_operator(op)
    return None, None


def language_neutral_features(language: str, root) -> list[str]:
    """Create semantic fragment events shared by Python, JavaScript and C.

    Generic parser wrappers are intentionally omitted. Identifiers and literal
    values are abstracted; operators, roles and normalized expression shapes remain.
    """
    language = str(language).strip()
    features: list[str] = []
    updates: list[tuple[str, str]] = []
    returns: list[object] = []
    local_declaration = False
    parameter_count = None

    if language == "Python" and isinstance(root, (ast.FunctionDef, ast.AsyncFunctionDef)):
        args = root.args
        parameter_count = len(args.posonlyargs) + len(args.args) + len(args.kwonlyargs)
        parameter_count += int(args.vararg is not None) + int(args.kwarg is not None)
    elif language == "JavaScript" and _attr(root, "type") in {
        "FunctionDeclaration", "FunctionExpression", "ArrowFunctionExpression",
    }:
        parameter_count = len(_attr(root, "params", []) or [])
    elif language == "C" and type(root).__name__ == "FuncDef":
        func_type = _attr(_attr(root, "decl"), "type")
        params = _attr(_attr(func_type, "args"), "params", []) if type(func_type).__name__ == "FuncDecl" else []
        params = params or []
        if len(params) == 1 and type(params[0]).__name__ == "Typename":
            names = _attr(_attr(_attr(params[0], "type"), "type"), "names", []) or []
            if names == ["void"]:
                params = []
        parameter_count = len(params)
    if parameter_count is not None:
        features.append(f"DECL:PARAM_COUNT:{parameter_count}")
    # C exposes reliable declared return and parameter base types through
    # pycparser. Preserve pointer-ness, but do not infer types in JS/Python.
    if language == "C" and type(root).__name__ == "FuncDef":
        declaration = _attr(root, "decl")
        function_type = _attr(declaration, "type")
        return_type = _attr(function_type, "type")
        type_names = _attr(_attr(return_type, "type"), "names", []) or []
        if type_names:
            features.append("DECL:RETURN_TYPE:" + " ".join(type_names))
        elif type(return_type).__name__ == "PtrDecl":
            pointed = _attr(_attr(return_type, "type"), "type")
            pointed_names = _attr(pointed, "names", []) or []
            features.append("DECL:RETURN_TYPE:POINTER:" + (" ".join(pointed_names) if pointed_names else "OTHER"))
        parameter_nodes = _attr(_attr(function_type, "args"), "params", []) or []
        for parameter in parameter_nodes:
            if type(parameter).__name__ != "Decl":
                continue
            declared = _attr(parameter, "type")
            is_pointer = type(declared).__name__ == "PtrDecl"
            type_decl = _attr(declared, "type") if is_pointer else declared
            identifier_type = _attr(type_decl, "type")
            names = _attr(identifier_type, "names", []) or []
            if names:
                features.append("DECL:PARAM_TYPE:" + ("POINTER:" if is_pointer else "") + " ".join(names))

    def walk(node, in_body=False, suppress_operator=False):
        nonlocal local_declaration
        kind = _neutral_kind(language, node)

        # A nested function is emitted as its own fragment by the adapter.
        # Exclude it from its parent's V4 events so nested code is counted once.
        if node is not root and (
            (language == "Python" and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)))
            or (language == "JavaScript" and kind in {"FunctionDeclaration", "FunctionExpression", "ArrowFunctionExpression"})
        ):
            return

        target, update_op = _neutral_update(language, node, kind)
        self_update = bool(target and update_op)
        op = update_op if self_update else _neutral_operator(language, node, kind)
        if op and not suppress_operator:
            is_assignment = (language == "Python" and kind in {"AugAssign", "Assign"}) or \
                            (language == "JavaScript" and kind in {"AssignmentExpression", "UpdateExpression"}) or \
                            (language == "C" and kind == "Assignment")
            is_unary = kind in {"UnaryOp", "UnaryExpression", "UpdateExpression"} or (language == "C" and kind == "UnaryOp")
            is_logical = kind in {"BoolOp", "LogicalExpression"}
            operation = "ASSIGNMENT" if is_assignment else "UNARY" if is_unary else "LOGICAL" if is_logical else (
                "COMPARISON" if op in {"==", "!=", "===", "!==", "<", ">", "<=", ">=", "is", "is not", "in", "not in", ","}
                else "ARITHMETIC" if op in {"+", "-", "*", "/", "//", "%", "**", "<<", ">>", "&", "|", "^"}
                else "OTHER"
            )
            features.extend((f"OPERATOR:{op}", f"OPERATION:{operation}"))

        if (language == "Python" and kind in {"If", "IfExp", "While"}) or \
           (language == "JavaScript" and kind in {"IfStatement", "ConditionalExpression", "WhileStatement", "DoWhileStatement"}) or \
           (language == "C" and kind in {"If", "While", "DoWhile"}):
            predicate = _attr(node, "test") or _attr(node, "cond")
            if predicate is not None:
                features.append("BRANCH_PREDICATE:" + expression_signature(language, predicate))

        if language == "JavaScript" and kind == "SwitchStatement":
            discriminant = _attr(node, "discriminant")
            if discriminant is not None:
                features.append("BRANCH_PREDICATE:SWITCH:" + expression_signature(language, discriminant))
            for case in _attr(node, "cases", []) or []:
                features.append("BRANCH_ARM:DEFAULT" if _attr(case, "test") is None else
                                "BRANCH_ARM:CASE:" + expression_signature(language, _attr(case, "test")))
        elif language == "Python" and kind == "Match":
            subject = _attr(node, "subject")
            if subject is not None:
                features.append("BRANCH_PREDICATE:SWITCH:" + expression_signature(language, subject))
            for case in _attr(node, "cases", []) or []:
                pattern = _attr(case, "pattern")
                wildcard = type(pattern).__name__ == "MatchAs" and _attr(pattern, "pattern") is None and _attr(pattern, "name") is None
                features.append("BRANCH_ARM:DEFAULT" if wildcard else "BRANCH_ARM:CASE")
        elif language == "C" and kind == "Switch":
            condition = _attr(node, "cond")
            if condition is not None:
                features.append("BRANCH_PREDICATE:SWITCH:" + expression_signature(language, condition))
            def collect_switch_arms(branch_node):
                branch_kind = _neutral_kind(language, branch_node)
                if branch_kind == "Case":
                    features.append("BRANCH_ARM:CASE:" + expression_signature(language, _attr(branch_node, "expr")))
                elif branch_kind == "Default":
                    features.append("BRANCH_ARM:DEFAULT")
                for _, nested in _neutral_children(language, branch_node):
                    collect_switch_arms(nested)
            statement = _attr(node, "stmt")
            if statement is not None:
                collect_switch_arms(statement)

        if language == "Python" and kind == "For":
            features.append("LOOP_SOURCE:" + expression_signature(language, _attr(node, "iter")))
        elif language == "JavaScript" and kind in {"ForOfStatement", "ForInStatement"}:
            features.append("LOOP_SOURCE:" + expression_signature(language, _attr(node, "right")))
        elif language == "C" and kind == "For":
            init, condition, update = (_attr(node, field) for field in ("init", "cond", "next"))
            if init is not None:
                if type(init).__name__ == "DeclList":
                    features.append("LOOP_INIT:DECLARATION")
                    for declaration in _attr(init, "decls", []) or []:
                        value = _attr(declaration, "init")
                        if value is not None:
                            features.append("LOOP_INIT_VALUE:" + expression_signature(language, value))
                else:
                    features.append("LOOP_INIT:" + expression_signature(language, init))
            if condition is not None:
                features.append("LOOP_PREDICATE:" + expression_signature(language, condition))
            if update is not None:
                target, update_op = _neutral_update(language, update, _neutral_kind(language, update))
                features.append("LOOP_UPDATE:" + (f"UPDATE:{update_op}" if target and update_op else expression_signature(language, update)))
        elif language == "JavaScript" and kind == "ForStatement":
            init, condition, update = (_attr(node, field) for field in ("init", "test", "update"))
            if init is not None:
                if _attr(init, "type") == "VariableDeclaration":
                    features.append("LOOP_INIT:DECLARATION")
                    for declaration in _attr(init, "declarations", []) or []:
                        value = _attr(declaration, "init")
                        if value is not None:
                            features.append("LOOP_INIT_VALUE:" + expression_signature(language, value))
                else:
                    features.append("LOOP_INIT:" + expression_signature(language, init))
            if condition is not None:
                features.append("LOOP_PREDICATE:" + expression_signature(language, condition))
            if update is not None:
                target, update_op = _neutral_update(language, update, _neutral_kind(language, update))
                features.append("LOOP_UPDATE:" + (f"UPDATE:{update_op}" if target and update_op else expression_signature(language, update)))
        elif kind in {"While", "WhileStatement", "DoWhile", "DoWhileStatement"}:
            predicate = _attr(node, "test") or _attr(node, "cond")
            if predicate is not None:
                features.append("LOOP_PREDICATE:" + expression_signature(language, predicate))

        if kind in {"Call", "CallExpression", "NewExpression", "FuncCall"}:
            features.append("CALL_CATEGORY:" + _neutral_call_category(language, node, kind))

        is_return = (language == "Python" and kind == "Return") or \
                    (language == "JavaScript" and kind == "ReturnStatement") or \
                    (language == "C" and kind == "Return")
        if is_return:
            value = _attr(node, "value")
            if value is None:
                value = _attr(node, "argument")
            if value is None:
                value = _attr(node, "expr")
            returns.append(value)
            features.append("RETURN:VOID" if value is None else "RETURN:" + expression_signature(language, value))

        if self_update:
            updates.append((target, update_op))
            features.extend((f"ACCUMULATOR_UPDATE:{update_op}", "ASSIGNMENT_ROLE:SELF_UPDATE"))
        else:
            assignment_value = None
            if language == "Python" and kind in {"Assign", "AnnAssign", "NamedExpr"}:
                assignment_value = _attr(node, "value")
            elif language == "JavaScript" and kind == "AssignmentExpression":
                assignment_value = _attr(node, "right")
            elif language == "JavaScript" and kind == "VariableDeclarator":
                assignment_value = _attr(node, "init")
            elif language == "C" and kind == "Assignment":
                assignment_value = _attr(node, "rvalue")
            elif language == "C" and kind == "Decl":
                assignment_value = _attr(node, "init")
            if assignment_value is not None:
                features.append("ASSIGNMENT_ROLE:SET:" + expression_signature(language, assignment_value))
            if in_body and (
                (language == "Python" and kind in {"Assign", "AnnAssign", "NamedExpr"})
                or (language == "JavaScript" and kind == "VariableDeclarator")
                or (language == "C" and kind == "Decl")
            ):
                local_declaration = True

        children = list(_neutral_children(language, node))
        body_fields = {"body", "block_items"}
        for field, child in children:
            child_in_body = in_body or (node is root and field in body_fields)
            rhs_fields = {"value", "right", "rvalue"}
            suppress_child_operator = self_update and field in rhs_fields
            walk(child, child_in_body, suppress_child_operator)

    walk(root)
    if local_declaration:
        features.append("DECL:LOCAL")
    updated_names = {name for name, _ in updates}
    if updated_names and any(value is not None and updated_names.intersection(_neutral_identifiers(language, value)) for value in returns):
        features.append("RETURN:UPDATED_ACCUMULATOR")
    return features
