from pathlib import Path

import pytest

from _formula_oracle import evaluate
from verifier.parser import ParseError, parse_program
from verifier.vc_generator import generate_vcs


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_program_01_violates_its_contract_at_the_only_allowed_input():
    path = EXAMPLES / "program_01.txt"
    program = parse_program(path.read_text(encoding="utf-8"), filename=str(path))
    [main] = generate_vcs(program)
    assert main.name == "main"
    assert evaluate(program.requires, {"x": 7}) is True
    assert evaluate(program.ensures, {"result": (7 + 3) * 2}) is False
    assert evaluate(main.formula, {"x": 7}) is False
    for outside_precondition in (6, 8):
        assert evaluate(main.formula, {"x": outside_precondition}) is True


def test_program_02_reports_the_syntax_error_with_its_source_location():
    path = EXAMPLES / "program_02.txt"
    with pytest.raises(ParseError) as error:
        parse_program(path.read_text(encoding="utf-8"), filename=str(path))
    assert error.value.filename == str(path)
    assert error.value.lineno == 3
