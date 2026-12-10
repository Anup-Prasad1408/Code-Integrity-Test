from parsers.source_utils import strip_c_comments, strip_js_comments


def test_c_comment_stripping_keeps_comment_like_strings():
    source = 'char *url = "http://example.test/a/*b*/"; // real comment\n'
    cleaned = strip_c_comments(source)

    assert '"http://example.test/a/*b*/"' in cleaned
    assert "real comment" not in cleaned
    assert cleaned.count("\n") == source.count("\n")


def test_javascript_comment_stripping_keeps_urls_templates_and_regex_literals():
    source = (
        'const url = "https://example.test/a/*b*/"; // trailing comment\n'
        'const pattern = /https?:\\/\\//; /* block comment */\n'
        'function match(value) { return /a\\/\\/b/.test(value); }\n'
        'const template = `https://example.test/*literal*/`;\n'
    )
    cleaned = strip_js_comments(source)

    assert '"https://example.test/a/*b*/"' in cleaned
    assert r"/https?:\/\//" in cleaned
    assert r"/a\/\/b/" in cleaned
    assert "https://example.test/*literal*/" in cleaned
    assert "trailing comment" not in cleaned
    assert "block comment" not in cleaned
    assert cleaned.count("\n") == source.count("\n")
