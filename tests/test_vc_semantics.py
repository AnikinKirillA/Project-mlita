from textwrap import dedent

import pytest

from _formula_oracle import evaluate
from verifier.nodes import VCKind
from verifier.parser import parse_program
from verifier.vc_generator import VCGenerator, generate_vcs


@pytest.mark.parametrize(
    "requires,guard,invariant,step,ensures,failing_check,state",
    [
        ("x >= 0", "x > 0", "x >= 0", "1", "result == 0", None, {"x": 0}),
        ("x >= 0", "False", "x >= 0", "100", "result >= 0", None, {"x": 0}),
        ("x >= 0", "x > 0", "x >= 0", "0", "result == 0", None, {"x": 1}),
        ("True", "x > 0", "x >= 0", "1", "result == 0", "initialization", {"x": -1}),
        ("x >= 0", "x > 0", "x >= 0", "2", "result == 0", "preservation", {"x": 1}),
        ("x >= 0", "x > 0", "True", "1", "result == 0", "exit", {"x": -1}),
    ],
    ids=["ordinary", "zero-iterations", "partial-correctness", "bad-entry", "bad-step", "weak-invariant"],
)
def test_each_loop_obligation_at_its_boundary(
    requires, guard, invariant, step, ensures, failing_check, state,
):
    program = parse_program(dedent(f"""\
        @requires("{requires}")
        @ensures("{ensures}")
        def f(x: int) -> int:
            while {guard}:
                invariant({invariant})
                x = x - {step}
            return x
        """))
    vcs = {vc.name: vc for vc in generate_vcs(program)}
    assert {name: vc.kind for name, vc in vcs.items()} == {
        "main": VCKind.MAIN,
        "loop_1_initialization": VCKind.LOOP_INITIALIZATION,
        "loop_1_preservation": VCKind.LOOP_PRESERVATION,
        "loop_1_exit": VCKind.LOOP_EXIT,
    }
    if failing_check is not None:
        assert evaluate(vcs[f"loop_1_{failing_check}"].formula, state) is False
    else:
        for sample in [-10, -1, 0, 1, 2, 100, state["x"]]:
            assert all(evaluate(vc.formula, {"x": sample}) for vc in vcs.values()), sample


def test_repeated_generation_resets_loop_names_and_results():
    program = parse_program(dedent("""\
        @requires("x >= 0")
        @ensures("result == 0")
        def f(x: int) -> int:
            while x > 0:
                invariant(x >= 0)
                x = x - 1
            return x
        """))
    generator = VCGenerator(program)
    first = generator.generate()
    assert first == generator.generate()
    assert len(first) == len({vc.name for vc in first}) == 4


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="MAIN использует постусловие суффикса для раннего return")
def test_main_vc_detects_wrong_early_return():
    program = parse_program(dedent("""\
        @requires("x == 0")
        @ensures("result == 0")
        def f(x: int) -> int:
            if x == 0:
                return 1
            return 0
        """))
    [main] = generate_vcs(program)
    assert evaluate(main.formula, {"x": 0}) is False


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="VC цикла проверяет return по инварианту вместо ensures")
def test_vcs_detect_a_wrong_return_from_a_loop():
    program = parse_program(dedent("""\
        @requires("x == 1")
        @ensures("result == 0")
        def f(x: int) -> int:
            while x > 0:
                invariant(x >= 0)
                return 1
            return 0
        """))
    assert any(not evaluate(vc.formula, {"x": 1}) for vc in generate_vcs(program))
