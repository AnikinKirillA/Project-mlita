from textwrap import dedent

import pytest

from verifier.nodes import BoolConst, Parameter, Return, Sequence, Type, Variable, While
from verifier.parser import ParseError, parse_formula, parse_program


def function(command, signature="x: int"):
    return f'@requires("True")\n@ensures("True")\ndef f({signature}) -> int:\n    {command}\n'


@pytest.mark.parametrize("formula, expected", [(" 1 ", True), ("\t0\n", False)])
def test_standalone_numeric_boolean_constants(formula, expected):
    assert parse_formula(formula) == BoolConst(expected)


@pytest.mark.parametrize("formula", ["", "2", "1 // 2 == 0", "x is y", "x in y", "f(x) > 0"])
def test_rejects_formulas_outside_the_current_grammar(formula):
    with pytest.raises(ParseError) as error:
        parse_formula(formula, filename="contract")
    assert error.value.filename == "contract"


@pytest.mark.parametrize(
    "source",
    [
        function("return x", "x: int = 0"),
        function("return x", "*, x: int"),
        function("return 0", "*xs: int"),
        function("return 0", "**xs: int"),
        function("return 0", "result: int"),
        function("return 0", "x: int, x: int"),
        '@requires("True")\n' + function("return x"),
        function("return x").replace('@ensures("True")', '@ensures(expr="True")'),
        function("return x").replace('@ensures("True")', '@ensures(True)'),
        function("return x") + "\nextra = 1\n",
        function("x = y = 0"),
        function("x: real = 0"),
        function("while False:\n        invariant(True, False)"),
        function("while False:\n        invariant(True)\n    else:\n        return x"),
    ],
    ids=[
        "default", "keyword-only", "vararg", "kwargs", "reserved-name", "duplicate-parameter",
        "duplicate-contract", "keyword-contract", "non-string-contract", "second-top-level-item",
        "multiple-targets", "conflicting-type", "invariant-arity", "while-else",
    ],
)
def test_rejects_out_of_subset_signatures_contracts_or_commands(source):
    with pytest.raises(ParseError):
        parse_program(source)


def test_positional_only_parameter_and_unicode_source():
    program = parse_program(function("return число", "число: int, /"))
    assert program.parameters == [Parameter("число", Type.INT)]
    assert program.body == Sequence([Return(Variable("число"))])


@pytest.mark.parametrize(
    "source, message",
    [
        (function("return unknown"), "Необъявленная переменная unknown"),
        (function("x = flag + 1\n    return x", "x: int, flag: bool"), "числовые операнды"),
        (function("return x").replace("-> int", "-> bool"), "return: ожидается bool, получен int"),
        (function("x = flag\n    return x", "x: int, flag: bool"), "ожидается int, получен bool"),
        (function("return True"), "return: ожидается int, получен bool"),
        (function("return +True"), "числовые операнды"),
        (function("return True and 0").replace("-> int", "-> bool"), "булева константа"),
        (function("if x:\n        return x\n    return 0"), "ожидается bool, получен int"),
        (function("return 0").replace('ensures("True")', 'ensures("result == False")'), "Несовместимые типы"),
    ],
)
def test_rejects_invalid_expression_types(source, message):
    with pytest.raises(ParseError, match=message):
        parse_program(source)


def test_error_column_counts_characters_instead_of_utf8_bytes():
    source = function("число = 1; return 3 / 2")
    with pytest.raises(ParseError) as error:
        parse_program(source, filename="пример.py")
    assert (error.value.filename, error.value.lineno, error.value.offset) == (
        "пример.py", 4, source.splitlines()[3].index("3 / 2") + 1,
    )


def test_annotation_only_loop_produces_an_empty_body():
    program = parse_program(dedent("""\
        @requires("True")
        @ensures("result == 0")
        def f() -> int:
            while False:
                # Comments may precede the annotation.
                invariant(True)
            return 0
        """))
    assert program.body.statements[0] == While(BoolConst(False), BoolConst(True), Sequence([]))
