from engines.ast_engine import analyze as ast_analyze, compare_analyses
from engines.stylometry_engine import analyze as style_analyze
from analyzers.risk_engine import calculate_risk

def test_python_ast_valid_and_counts():
    result = ast_analyze("def add(a, b):\n    for x in [a, b]:\n        print(x)\n    return a + b\n", "Python")
    assert result["syntax_valid"] is True
    assert result["functions"] == 1
    assert result["loops"] == 1
    assert result["node_count"] > 0

def test_python_ast_syntax_error():
    result = ast_analyze("def broken(:\n  pass", "Python")
    assert result["syntax_valid"] is False
    assert result["parse_error"]

def test_renamed_python_code_has_structural_overlap():
    a = ast_analyze("def calc_sum(arr):\n total=0\n for x in arr:\n  total += x\n return total\n", "Python")
    b = ast_analyze("def compute(items):\n s=0\n for el in items:\n  s += el\n return s\n", "Python")
    comparison = compare_analyses(a,b)
    assert comparison["comparable"]
    assert comparison["similarity"] > 65

def test_different_languages_not_compared():
    a = ast_analyze("print('hi')", "Python")
    b = ast_analyze("int main(){return 0;}", "C")
    assert compare_analyses(a,b)["comparable"] is False

def test_stylometry_returns_explainable_features():
    result = style_analyze("def f(x):\n    y = x + 1\n    return y\n", "Python")
    assert 0 <= result["stylometry_score"] <= 100
    assert "normalized_entropy" in result["features"]
    assert result["signals"]

def test_risk_score_is_bounded():
    result = calculate_risk({"max_similarity": 90, "stylometry_score": 60, "syntax_valid": True})
    assert 0 <= result["review_score"] <= 100
    assert "not a finding" in result["disclaimer"]


def test_malformed_python_source_returns_lexical_fallback_without_crashing():
    result = ast_analyze("def broken(:\n  pass", "Python")
    assert result["syntax_valid"] is False
    assert result["normalized_tokens"]
    assert "fallback" in result["parse_status"]


def test_registered_adapters_expose_current_language_contract():
    from parsers import registry
    assert set(registry.languages()) == {"Python", "JavaScript", "C"}
    parsed = registry.parse("Python", "x = 1")
    assert parsed.syntax_valid
    assert parsed.parser_name == "native Python AST"
    assert parsed.node_labels


def test_risk_indicator_does_not_change_with_stylometry():
    low_style = calculate_risk({"max_similarity": 72, "stylometry_score": 5})
    high_style = calculate_risk({"max_similarity": 72, "stylometry_score": 99})
    assert low_style["review_score"] == high_style["review_score"] == 72
    assert high_style["stylometry_excluded"] is True


def test_c_adapter_parses_valid_c_when_dependency_is_available():
    import pytest
    pytest.importorskip("pycparser")
    result = ast_analyze("int main(void) { return 0; }", "C")
    assert result["syntax_valid"] is True
    assert result["parse_status"] == "pycparser AST"


def test_unavailable_javascript_parser_is_not_reported_as_valid_ast():
    import importlib.util
    if importlib.util.find_spec("esprima"):
        return
    result = ast_analyze("const x = 1;", "JavaScript")
    assert result["parse_status"] == "token fallback (parser unavailable)"
    assert result["syntax_valid"] is None


def test_python_stylometry_reports_pep8_capability_separately():
    result = style_analyze("x=1\n", "Python")
    assert "pep8" in result
    assert "available" in result["pep8"]
    assert "note" in result["pep8"]


def test_comment_density_does_not_treat_url_strings_as_comments():
    from engines.stylometry_engine import analyze as style
    js = style('const url = "https://example.com/path";\n', "JavaScript")
    assert js["features"]["comment_to_nonempty_line_ratio"] == 0
    py = style('url = "https://example.com/path"  # note\n', "Python")
    assert py["features"]["comment_to_nonempty_line_ratio"] == 1


def test_python_parser_uses_registry_and_emits_normalized_features():
    result = ast_analyze("def f(items):\n    for item in items:\n        if item > 0:\n            return item\n", "Python")

    assert result["parse_status"] == "native Python AST"
    assert result["ast_available"] is True
    assert "FUNCTION_DEF" in result["normalized_structure"]
    assert result["role_edge_features"]
    assert result["shape_features"]
    assert result["logic_features"]


def test_invalid_ast_is_not_used_for_pairwise_similarity():
    valid = ast_analyze("x = 1\n", "Python")
    invalid = ast_analyze("def broken(:\n  pass", "Python")

    comparison = compare_analyses(valid, invalid)

    assert comparison["comparable"] is False
    assert comparison["similarity_v1"] is None
    assert "AST comparison unavailable" in comparison["reason"]


def test_v3_ranks_same_task_above_similar_but_unrelated_python():
    same_a = ast_analyze(
        "numbers=[4,-2,7,0,3,-5]\ntotal=0\nfor number in numbers:\n"
        "    if number>0:\n        total+=number\nprint(total)\n", "Python"
    )
    same_b = ast_analyze(
        "numbers=[4,-2,7,0,3,-5]\ntotal=sum(value for value in numbers if value>0)\nprint(total)\n",
        "Python",
    )
    unrelated_a = ast_analyze(
        "values=[2,5,8,11,14,17]\nresult=0\nfor item in values:\n"
        "    if item>0:\n        result+=item\nprint(result)\n", "Python"
    )
    unrelated_b = ast_analyze(
        "words=['sun','planet','sky','universe','star','galaxy']\nresult=0\n"
        "for item in words:\n    if len(item)>4:\n        result+=1\nprint(result)\n", "Python"
    )

    same = compare_analyses(same_a, same_b)
    unrelated = compare_analyses(unrelated_a, unrelated_b)

    assert same["comparable"] and unrelated["comparable"]
    assert same["similarity_v3"] > unrelated["similarity_v3"]
    # V1/V2 remain untouched historical baselines.
    assert same["similarity"] == same["similarity_v1"]
    assert same["scoring_version_default"] == "v1"


def test_v3_preserves_renaming_and_comment_invariance_python():
    original = ast_analyze(
        "def average(nums):\n total=0\n for n in nums:\n  total+=n\n return total/len(nums)\n",
        "Python",
    )
    renamed = ast_analyze(
        "def calculate_mean(values):\n accumulated_value=0\n for current_value in values:\n"
        "  accumulated_value=accumulated_value+current_value\n return accumulated_value/len(values)\n",
        "Python",
    )
    commented = ast_analyze(
        "# comment\ndef average(nums):\n total=0 # note\n for n in nums:\n"
        "  total+=n\n return total/len(nums)\n", "Python"
    )

    renamed_score = compare_analyses(original, renamed)["similarity_v3"]
    comment_score = compare_analyses(original, commented)["similarity_v3"]

    assert renamed_score >= 85
    assert comment_score == 100


def test_v3_ranks_same_task_above_similar_but_unrelated_c():
    same_a = ast_analyze(
        "int main(void){int numbers[]={4,-2,7,0,3,-5};int total=0;int count=sizeof(numbers)/sizeof(numbers[0]);"
        "for(int i=0;i<count;i++){if(numbers[i]>0){total+=numbers[i];}}return total;}", "C"
    )
    same_b = ast_analyze(
        "int sum_positive(const int values[],int count){int result=0;"
        "for(int i=0;i<count;i++){if(values[i]>0){result+=values[i];}}return result;}", "C"
    )
    unrelated_a = ast_analyze(
        "int main(void){int values[]={2,5,8,11};int result=0;"
        "for(int i=0;i<4;i++){if(values[i]>0){result+=values[i];}}return result;}", "C"
    )
    unrelated_b = ast_analyze(
        "int main(void){char *words[]={\"sun\",\"planet\"};int result=0;"
        "for(int i=0;i<2;i++){if(strlen(words[i])>4){result+=1;}}return result;}", "C"
    )

    same = compare_analyses(same_a, same_b)
    unrelated = compare_analyses(unrelated_a, unrelated_b)

    assert same["similarity_v3"] > unrelated["similarity_v3"]


def test_javascript_adapter_emits_logic_features_with_esprima_stub(monkeypatch):
    import sys
    from types import SimpleNamespace as Node

    def ident(name):
        return Node(type="Identifier", name=name)

    predicate = Node(
        type="BinaryExpression", operator=">", left=ident("value"),
        right=Node(type="Literal", value=0),
    )
    callback = Node(type="ArrowFunctionExpression", params=[ident("value")], body=predicate)
    callee = Node(
        type="MemberExpression", object=ident("numbers"), property=ident("filter"), computed=False,
    )
    call = Node(type="CallExpression", callee=callee, arguments=[callback])
    tree = Node(type="Program", body=[Node(type="ExpressionStatement", expression=call)])
    fake_esprima = Node(parseScript=lambda source: tree, parseModule=lambda source: tree)
    monkeypatch.setitem(sys.modules, "esprima", fake_esprima)

    result = ast_analyze("numbers.filter(value => value > 0)", "JavaScript")

    assert result["syntax_valid"] is True
    assert result["ast_available"] is True
    assert "ITERATION" in result["logic_features"]
    assert "LOOP_ITER:IDENTIFIER" in result["logic_features"]
    assert any(key.startswith("BRANCH:BINARY:>") for key in result["logic_features"])


def test_v3_javascript_logic_features_distinguish_predicate_shapes_with_esprima_stub(monkeypatch):
    import sys
    from types import SimpleNamespace as Node

    def ident(name):
        return Node(type="Identifier", name=name)

    def literal(value):
        return Node(type="Literal", value=value)

    def binary(operator, left, right):
        return Node(type="BinaryExpression", operator=operator, left=left, right=right)

    def member(obj, name):
        return Node(type="MemberExpression", object=obj, property=ident(name), computed=False)

    def loop_program(left_operand):
        condition = binary(">", left_operand, literal(4 if getattr(left_operand, "type", "") == "MemberExpression" else 0))
        assignment = Node(
            type="AssignmentExpression", operator="+=", left=ident("total"), right=ident("item")
        )
        body = Node(type="BlockStatement", body=[
            Node(type="IfStatement", test=condition,
                 consequent=Node(type="BlockStatement", body=[
                     Node(type="ExpressionStatement", expression=assignment)
                 ]), alternate=None)
        ])
        loop = Node(
            type="ForOfStatement", left=ident("item"), right=ident("items"), body=body,
        )
        return Node(type="Program", body=[loop])

    def filter_reduce_program():
        predicate = Node(
            type="ArrowFunctionExpression", params=[ident("value")],
            body=binary(">", ident("value"), literal(0)),
        )
        combine = Node(
            type="ArrowFunctionExpression", params=[ident("sum"), ident("value")],
            body=binary("+", ident("sum"), ident("value")),
        )
        filter_call = Node(
            type="CallExpression", callee=member(ident("items"), "filter"), arguments=[predicate]
        )
        reduce_call = Node(
            type="CallExpression", callee=member(ident("items"), "reduce"), arguments=[combine, literal(0)]
        )
        return Node(type="Program", body=[
            Node(type="ExpressionStatement", expression=filter_call),
            Node(type="ExpressionStatement", expression=reduce_call),
        ])

    selected_tree = {"tree": None}

    fake_esprima = Node(
        parseScript=lambda source: selected_tree["tree"],
        parseModule=lambda source: selected_tree["tree"],
    )
    monkeypatch.setitem(sys.modules, "esprima", fake_esprima)

    selected_tree["tree"] = loop_program(ident("item"))
    same_a = ast_analyze("same_loop", "JavaScript")
    selected_tree["tree"] = filter_reduce_program()
    same_b = ast_analyze("filter_reduce", "JavaScript")
    selected_tree["tree"] = loop_program(member(ident("item"), "length"))
    unrelated_b = ast_analyze("length_check", "JavaScript")

    same = compare_analyses(same_a, same_b)
    unrelated = compare_analyses(same_a, unrelated_b)

    assert same["comparable"] and unrelated["comparable"]
    assert same["similarity_v3"] > unrelated["similarity_v3"]
