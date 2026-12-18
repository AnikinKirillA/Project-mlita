from fractions import Fraction
from math import gcd
from pathlib import Path

import pytest

from _formula_oracle import evaluate
from verifier.nodes import VCKind, VCStatus
from verifier.parser import parse_program
from verifier.propositional_solver import check_propositional_vc
from verifier.vc_generator import generate_vcs
from verifier.z3_adapter import check_vcs


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
LOOP_CONDITIONS = {
    VCKind.LOOP_INITIALIZATION,
    VCKind.LOOP_PRESERVATION,
    VCKind.LOOP_EXIT,
}


def verify_example(filename):
    path = EXAMPLES / filename
    program = parse_program(path.read_text(encoding="utf-8"), filename=str(path))
    return program, check_vcs(generate_vcs(program), program)


def load_example(name):
    def contract(_formula):
        return lambda function: function

    def invariant(condition):
        assert condition

    path = EXAMPLES / f"{name}.txt"
    source = path.read_text(encoding="utf-8")
    program = parse_program(source, filename=str(path))
    namespace = {"requires": contract, "ensures": contract, "invariant": invariant}
    exec(compile(source, str(path), "exec"), namespace)
    return namespace[program.name]


@pytest.fixture(scope="module")
def gcd_example():
    return load_example("gcd")


@pytest.fixture(scope="module")
def floor_division_example():
    return load_example("floor_division")


@pytest.mark.parametrize(
    ("filename", "expected_kinds"),
    [
        ("gcd.txt", {VCKind.MAIN} | LOOP_CONDITIONS),
        ("floor_division.txt", {VCKind.MAIN} | LOOP_CONDITIONS),
        ("simplify.txt", {VCKind.MAIN} | LOOP_CONDITIONS),
    ],
)
def test_correct_role_7_examples_are_proved(filename, expected_kinds):
    _, results = verify_example(filename)

    assert {result.kind for result in results} == expected_kinds
    assert all(result.status is VCStatus.VALID for result in results), results


@pytest.mark.parametrize("a", range(1, 17))
@pytest.mark.parametrize("b", range(1, 17))
def test_gcd_agrees_with_python_on_small_positive_inputs(gcd_example, a, b):
    assert gcd_example(a, b) == gcd(a, b)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        (48, 18),
        (18, 48),
        (1071, 462),
        (462, 1071),
        (104729, 104723),
        (4096, 1),
        (1, 4096),
        (10**30, 10**30),
        (10**30, 2 * 10**30),
        (2 * 10**30, 10**30),
    ],
)
def test_gcd_agrees_with_python_on_larger_inputs(gcd_example, a, b):
    assert gcd_example(a, b) == gcd(a, b)


def test_gcd_contract_excludes_zero_and_negative_inputs():
    path = EXAMPLES / "gcd.txt"
    program = parse_program(path.read_text(encoding="utf-8"), filename=str(path))

    for a, b in [(0, 0), (0, 25), (25, 0), (-1, 25), (25, -1), (-1, -1)]:
        assert not evaluate(program.requires, {"a": a, "b": b}), (a, b)
    assert evaluate(program.requires, {"a": 1, "b": 1})


def test_gcd_contract_rejects_constant_one_when_gcd_is_larger():
    path = EXAMPLES / "gcd.txt"
    source = path.read_text(encoding="utf-8")
    mutated_source = source.replace("    return x\n", "    return 1\n")
    assert mutated_source != source
    program = parse_program(mutated_source, filename=str(path))
    results = check_vcs(generate_vcs(program), program)

    assert {result.kind: result.status for result in results} == {
        VCKind.MAIN: VCStatus.VALID,
        VCKind.LOOP_INITIALIZATION: VCStatus.VALID,
        VCKind.LOOP_PRESERVATION: VCStatus.VALID,
        VCKind.LOOP_EXIT: VCStatus.INVALID,
    }
    state = {"a": 48, "b": 18, "p": 3, "q": 5, "r": 1, "s": 2}
    assert evaluate(program.ensures, {**state, "result": gcd(48, 18)})
    assert not evaluate(program.ensures, {**state, "result": 1})


def test_broken_gcd_has_a_counterexample_at_loop_initialization():
    program, results = verify_example("gcd_broken.txt")

    assert {result.kind: result.status for result in results} == {
        VCKind.MAIN: VCStatus.INVALID,
        VCKind.LOOP_INITIALIZATION: VCStatus.INVALID,
        VCKind.LOOP_PRESERVATION: VCStatus.VALID,
        VCKind.LOOP_EXIT: VCStatus.VALID,
    }
    [initialization] = [
        result for result in results if result.kind is VCKind.LOOP_INITIALIZATION
    ]
    assert initialization.counterexample is not None
    state = {name: int(value) for name, value in initialization.counterexample.items()}
    [condition] = [
        vc for vc in generate_vcs(program) if vc.kind is VCKind.LOOP_INITIALIZATION
    ]
    assert evaluate(program.requires, state)
    assert not evaluate(condition.formula, state)


@pytest.mark.parametrize(("a", "b"), [(6, 18), (18, 6), (13, 14), (14, 13)])
def test_broken_gcd_violates_invariant_on_first_iteration(a, b):
    gcd_broken = load_example("gcd_broken")

    with pytest.raises(AssertionError):
        gcd_broken(a, b)


@pytest.mark.parametrize("dividend", range(33))
@pytest.mark.parametrize("divisor", range(1, 13))
def test_floor_division_matches_python(floor_division_example, dividend, divisor):
    assert floor_division_example(dividend, divisor) == dividend // divisor


@pytest.mark.parametrize(
    ("dividend", "divisor"),
    [(100, 25), (1000, 25), (24, 25), (4096, 1), (10**30 + 7, 10**29)],
)
def test_floor_division_on_larger_inputs(floor_division_example, dividend, divisor):
    assert floor_division_example(dividend, divisor) == dividend // divisor


def test_floor_division_contract_excludes_invalid_inputs():
    path = EXAMPLES / "floor_division.txt"
    program = parse_program(path.read_text(encoding="utf-8"), filename=str(path))

    for dividend, divisor in [(1, 0), (0, 0), (12, -4), (-12, 4)]:
        assert not evaluate(program.requires, {"dividend": dividend, "divisor": divisor})
    assert evaluate(program.requires, {"dividend": 0, "divisor": 4})


def test_broken_floor_division_has_a_counterexample_at_loop_exit():
    program, results = verify_example("floor_division_broken.txt")

    assert {result.kind: result.status for result in results} == {
        VCKind.MAIN: VCStatus.VALID,
        VCKind.LOOP_INITIALIZATION: VCStatus.VALID,
        VCKind.LOOP_PRESERVATION: VCStatus.VALID,
        VCKind.LOOP_EXIT: VCStatus.INVALID,
    }
    [failure] = [result for result in results if result.kind is VCKind.LOOP_EXIT]
    assert failure.counterexample is not None
    state = {name: int(value) for name, value in failure.counterexample.items()}
    dividend, divisor = state["dividend"], state["divisor"]

    assert evaluate(program.requires, state)
    actual = load_example("floor_division_broken")(dividend, divisor)
    assert actual == dividend // divisor - 1
    assert not evaluate(program.ensures, {**state, "result": actual})


@pytest.fixture(scope="module")
def simplify_example():
    return load_example("simplify")


@pytest.mark.parametrize("numerator", range(-16, 17))
@pytest.mark.parametrize("denominator", range(1, 17))
def test_simplify_matches_fraction(simplify_example, numerator, denominator):
    expected = Fraction(numerator, denominator)

    assert simplify_example(numerator, denominator, 0) == expected.numerator
    assert simplify_example(numerator, denominator, 1) == expected.denominator


@pytest.mark.parametrize(
    ("numerator", "denominator", "expected"),
    [
        (18, 24, (3, 4)),
        (-18, 24, (-3, 4)),
        (35, 64, (35, 64)),
        (0, 103, (0, 1)),
        (-6 * 10**30, 8 * 10**30, (-3, 4)),
    ],
)
def test_simplify_examples(simplify_example, numerator, denominator, expected):
    assert (
        simplify_example(numerator, denominator, 0),
        simplify_example(numerator, denominator, 1),
    ) == expected


def test_simplify_contract_only_allows_positive_denominators_and_valid_parts():
    path = EXAMPLES / "simplify.txt"
    program = parse_program(path.read_text(encoding="utf-8"), filename=str(path))

    for denominator, part in [(0, 0), (-24, 1), (24, -1), (24, 2)]:
        assert not evaluate(
            program.requires, {"numerator": 18, "denominator": denominator, "part": part}
        )
    assert evaluate(program.requires, {"numerator": -18, "denominator": 24, "part": 1})


def test_broken_simplify_has_a_counterexample_at_loop_exit():
    program, results = verify_example("simplify_broken.txt")

    assert len(results) == 7
    assert all(result.status is not VCStatus.UNKNOWN for result in results)
    [failure] = [result for result in results if result.status is VCStatus.INVALID]
    assert failure.kind is VCKind.LOOP_EXIT
    assert failure.name == "loop_2_exit"
    assert failure.counterexample is not None
    state = {name: int(value) for name, value in failure.counterexample.items()}
    assert evaluate(program.requires, state)
    assert state["part"] == 1
    assert not evaluate(program.ensures, {**state, "result": state["denominator"]})


def test_broken_simplify_changes_the_fraction():
    simplify_broken = load_example("simplify_broken")
    numerator = simplify_broken(18, 24, 0)
    denominator = simplify_broken(18, 24, 1)

    assert (numerator, denominator) == (3, 24)
    assert Fraction(numerator, denominator) != Fraction(18, 24)


@pytest.mark.parametrize("left", range(4))
@pytest.mark.parametrize("right", range(4))
def test_binary_less_than_for_all_two_bit_numbers(left, right):
    a_high, a_low = map(bool, divmod(left, 2))
    b_high, b_low = map(bool, divmod(right, 2))

    compare = load_example("binary_less_than")
    assert compare(a_high, a_low, b_high, b_low) is (left < right)


@pytest.mark.parametrize(
    ("name", "expected_status"),
    [
        ("binary_less_than", VCStatus.VALID),
        ("binary_less_than_broken", VCStatus.INVALID),
    ],
)
def test_binary_less_than_verdict(name, expected_status):
    program, [smt] = verify_example(f"{name}.txt")
    [condition] = generate_vcs(program)
    sat = check_propositional_vc(condition, program)

    assert condition.kind is VCKind.MAIN
    assert sat is not None
    assert sat.status is smt.status is expected_status
    if expected_status is VCStatus.INVALID:
        counterexample = {"a_high": True, "a_low": False, "b_high": False, "b_low": True}
        expected_model = {name: str(value) for name, value in counterexample.items()}
        assert sat.counterexample == smt.counterexample == expected_model
        actual = load_example(name)(**counterexample)
        assert actual is True
        assert not evaluate(program.ensures, {**counterexample, "result": actual})
