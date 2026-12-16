from textwrap import dedent

import pytest

from _formula_oracle import evaluate
from verifier.parser import ParseError, parse_program
from verifier.vc_generator import generate_vcs


def test_branching_program_violates_contract_at_the_only_allowed_input():
    program = parse_program(dedent("""\
        @requires("x == 7")
        @ensures("result == 10")
        def calculate(x: int) -> int:
            y = x + 3

            if y > 5:
                y = y * 2
            else:
                y = y - 1

            return y
        """))
    [main] = generate_vcs(program)
    assert main.name == "main"
    assert evaluate(program.requires, {"x": 7}) is True
    assert evaluate(program.ensures, {"result": (7 + 3) * 2}) is False
    assert evaluate(main.formula, {"x": 7}) is False
    for outside_precondition in (6, 8):
        assert evaluate(main.formula, {"x": outside_precondition}) is True


def test_invalid_function_reports_the_syntax_error_with_its_source_location():
    source = dedent("""\
        @requires("x == 7")
        @ensures("result == 10")
        def calculate -> int
            y = x + 3

            if y > 5:

            return y
        """)
    filename = "invalid_function.txt"
    with pytest.raises(ParseError) as error:
        parse_program(source, filename=filename)
    assert error.value.filename == filename
    assert error.value.lineno == 3
