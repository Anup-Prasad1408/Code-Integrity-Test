"""Comment stripping helpers shared by parser adapters and analysis engines.

These scanners preserve line positions and quoted literals. They intentionally
avoid attempting full language lexing; parser adapters remain the source of
syntax validation.
"""


def strip_c_comments(source: str) -> str:
    """Remove C // and /* */ comments while preserving strings and newlines."""
    result = []
    i = 0
    state = "normal"

    while i < len(source):
        char = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""

        if state == "normal":
            if char == '"':
                state = "string"
                result.append(char)
                i += 1
            elif char == "'":
                state = "character"
                result.append(char)
                i += 1
            elif char == "/" and nxt == "/":
                state = "line_comment"
                result.extend((" ", " "))
                i += 2
            elif char == "/" and nxt == "*":
                state = "block_comment"
                result.extend((" ", " "))
                i += 2
            else:
                result.append(char)
                i += 1
        elif state in {"string", "character"}:
            result.append(char)
            if char == "\\" and i + 1 < len(source):
                result.append(source[i + 1])
                i += 2
                continue
            if state == "string" and char == '"':
                state = "normal"
            elif state == "character" and char == "'":
                state = "normal"
            i += 1
        elif state == "line_comment":
            if char == "\n":
                result.append("\n")
                state = "normal"
            else:
                result.append(" ")
            i += 1
        else:  # block_comment
            if char == "*" and nxt == "/":
                result.extend((" ", " "))
                state = "normal"
                i += 2
            else:
                result.append("\n" if char == "\n" else " ")
                i += 1

    return "".join(result)


def strip_js_comments(source: str) -> str:
    """Remove JS comments while preserving strings, templates and line layout.

    Regex literals are recognized with a conservative expression-context
    heuristic so // inside common regex literals is not treated as a comment.
    This is still a comment stripper, not a JavaScript lexer.
    """
    result = []
    i = 0
    state = "normal"
    previous_significant = ""
    previous_word = ""

    # Characters after which a slash can start a regex literal rather than
    # division. This is a conservative approximation for token normalization.
    regex_prefix_chars = "=([{,:;!&|?+-*%^~<>"
    regex_prefix_words = {"return", "throw", "case", "delete", "void", "typeof", "instanceof", "in", "of", "yield", "await"}

    while i < len(source):
        char = source[i]
        nxt = source[i + 1] if i + 1 < len(source) else ""

        if state == "normal":
            if char == '"':
                state = "double"
                result.append(char)
                i += 1
                previous_significant = '"'
                previous_word = ""
            elif char == "'":
                state = "single"
                result.append(char)
                i += 1
                previous_significant = "'"
                previous_word = ""
            elif char == "`":
                state = "template"
                result.append(char)
                i += 1
                previous_significant = "`"
                previous_word = ""
            elif char == "/" and nxt == "/":
                state = "line_comment"
                result.extend((" ", " "))
                i += 2
            elif char == "/" and nxt == "*":
                state = "block_comment"
                result.extend((" ", " "))
                i += 2
            elif char == "/" and (
                not previous_significant
                or previous_significant in regex_prefix_chars
                or previous_significant in "([{,;"
                or previous_word in regex_prefix_words
            ):
                # Preserve a likely regex literal, respecting escapes and char sets.
                result.append(char)
                i += 1
                in_class = False
                escaped = False
                while i < len(source):
                    c = source[i]
                    result.append(c)
                    i += 1
                    if escaped:
                        escaped = False
                    elif c == "\\":
                        escaped = True
                    elif c == "[":
                        in_class = True
                    elif c == "]":
                        in_class = False
                    elif c == "/" and not in_class:
                        while i < len(source) and source[i].isalpha():
                            result.append(source[i])
                            i += 1
                        break
                previous_significant = "/"
                previous_word = ""
            else:
                result.append(char)
                if char.isalnum() or char in "_$":
                    previous_word += char
                    previous_significant = char
                elif not char.isspace():
                    previous_significant = char
                    previous_word = ""
                i += 1
        elif state in {"double", "single", "template"}:
            result.append(char)
            if char == "\\" and i + 1 < len(source):
                result.append(source[i + 1])
                i += 2
                continue
            if state == "double" and char == '"':
                state = "normal"
            elif state == "single" and char == "'":
                state = "normal"
            elif state == "template" and char == "`":
                state = "normal"
            i += 1
        elif state == "line_comment":
            if char == "\n":
                result.append("\n")
                state = "normal"
            else:
                result.append(" ")
            i += 1
        else:  # block_comment
            if char == "*" and nxt == "/":
                result.extend((" ", " "))
                state = "normal"
                i += 2
            else:
                result.append("\n" if char == "\n" else " ")
                i += 1

    return "".join(result)
