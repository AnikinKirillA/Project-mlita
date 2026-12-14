from math import gcd
from pathlib import Path

import pytest

from _formula_oracle import evaluate
from verifier.nodes import VCKind, VCStatus
from verifier.parser import parse_program
from verifier.vc_generator import generate_vcs
from verifier.z3_adapter import check_vcs


EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "role_7"
GCD_LOOP_CONDITIONS = {
    VCKind.LOOP_INITIALIZATION,
    VCKind.LOOP_PRESERVATION,
    VCKind.LOOP_EXIT,
}


def verify_example(filename):
    path = EXAMPLES / filename
    program = parse_program(path.read_text(encoding="utf-8"), filename=str(path))
    return program, check_vcs(generate_vcs(program), program)


@pytest.mark.parametrize(
    ("filename", "expected_kinds"),
    [
        ("gcd.txt", {VCKind.MAIN} | GCD_LOOP_CONDITIONS),
        ("derivative_coefficient.txt", {VCKind.MAIN}),
    ],
)
def test_correct_role_7_examples_are_proved(filename, expected_kinds):
    _, results = verify_example(filename)

    assert {result.kind for result in results} == expected_kinds
    assert all(result.status is VCStatus.VALID for result in results), results


def test_broken_gcd_has_a_counterexample_at_loop_exit():
    program, results = verify_example("gcd_broken.txt")

    assert {result.kind: result.status for result in results} == {
        VCKind.MAIN: VCStatus.VALID,
        VCKind.LOOP_INITIALIZATION: VCStatus.VALID,
        VCKind.LOOP_PRESERVATION: VCStatus.VALID,
        VCKind.LOOP_EXIT: VCStatus.INVALID,
    }
    [failure] = [result for result in results if result.status is VCStatus.INVALID]
    assert failure.counterexample is not None
    state = {name: int(value) for name, value in failure.counterexample.items()}
    expected = gcd(state["a"], state["b"])

    assert evaluate(program.requires, state)
    assert state["x"] == state["y"] == expected
    assert evaluate(program.ensures, {**state, "result": expected})
    assert not evaluate(program.ensures, {**state, "result": state["x"] + 1})


def test_broken_derivative_coefficient_has_a_counterexample():
    program, results = verify_example("derivative_coefficient_broken.txt")
    [failure] = results

    assert failure.kind is VCKind.MAIN
    assert failure.status is VCStatus.INVALID
    assert failure.counterexample is not None
    state = {name: int(value) for name, value in failure.counterexample.items()}
    coefficient, power = state["coefficient"], state["power"]

    assert evaluate(program.requires, state)
    assert evaluate(program.ensures, {**state, "result": coefficient * power})
    assert not evaluate(program.ensures, {**state, "result": coefficient * (power - 1)})
