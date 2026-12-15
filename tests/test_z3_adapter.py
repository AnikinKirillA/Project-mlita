from dataclasses import replace
from fractions import Fraction
from unittest.mock import Mock

import pytest
import z3

from verifier import z3_adapter
from verifier.nodes import (
    BoolConst, Compare, CompareOp, Formula, LogicExpr, LogicOp, Not, Parameter,
    Program, Sequence, SourceLocation, Type, Variable, VCKind, VCStatus,
    VerificationCondition,
)
from verifier.parser import parse_formula


@pytest.fixture
def program():
    return Program(
        name="f",
        parameters=[Parameter("x", Type.INT), Parameter("flag", Type.BOOL)],
        variables={"y": Type.REAL},
        requires=BoolConst(True),
        ensures=BoolConst(True),
        body=Sequence([]),
        return_type=Type.REAL,
    )


def condition(formula, *, name="main", kind=VCKind.MAIN, location=None):
    if isinstance(formula, str):
        formula = parse_formula(formula)
    return VerificationCondition(name, kind, formula, location=location)


def test_empty_batch(program):
    assert z3_adapter.check_vcs([], program) == []


def test_batch_preserves_order_metadata_and_independent_models(program):
    location = SourceLocation("example.txt", 8, 5, "    while x > 0:")
    vcs = [
        condition("x != 0", name="zero", kind=VCKind.LOOP_EXIT, location=location),
        condition("x + 1 > x", name="increase"),
        condition("x != 1", name="one", kind=VCKind.LOOP_PRESERVATION),
    ]

    results = z3_adapter.check_vcs(vcs, program)

    assert [(r.name, r.kind, r.location) for r in results] == [
        (vc.name, vc.kind, vc.location) for vc in vcs
    ]
    assert [r.status for r in results] == [VCStatus.INVALID, VCStatus.VALID, VCStatus.INVALID]
    assert [r.counterexample for r in results] == [{"x": "0"}, None, {"x": "1"}]
    assert all(r.reason is None for r in results)


def test_same_formula_distinguishes_integer_and_real_parameters(program):
    vc = condition("2 * (x - 1) != 1")
    real_program = replace(program, parameters=[Parameter("x", Type.REAL)])

    integer = z3_adapter.check_z3_vc(vc, program)
    real = z3_adapter.check_z3_vc(vc, real_program)

    assert integer.status is VCStatus.VALID
    assert integer.counterexample is None
    assert real.status is VCStatus.INVALID
    assert Fraction(real.counterexample["x"]) == Fraction(3, 2)


def test_model_uses_local_and_result_types_and_omits_unused_variables(program):
    vc = condition("2 * y != 1 or 2 * result != -1")

    result = z3_adapter.check_z3_vc(vc, program)

    assert result.status is VCStatus.INVALID
    assert {name: Fraction(value) for name, value in result.counterexample.items()} == {
        "y": Fraction(1, 2),
        "result": Fraction(-1, 2),
    }


@pytest.mark.parametrize(
    "formula, expected_model",
    [
        (LogicExpr(LogicOp.IMPLIES, Variable("flag"), Variable("result")),
         {"flag": "True", "result": "False"}),
            (
                LogicExpr(
                    LogicOp.OR,
                    Not(Compare(CompareOp.EQ, Variable("flag"), Variable("result"))),
                    Not(Variable("flag")),
                ),
                {"flag": "True", "result": "True"},
            ),
            (
                LogicExpr(
                    LogicOp.OR,
                    Compare(CompareOp.NE, Variable("flag"), Variable("result")),
                    Not(Variable("flag")),
                ),
                {"flag": "True", "result": "True"},
            ),
    ],
    ids=["implication", "boolean-equality", "boolean-inequality"],
)
def test_boolean_formulas_produce_boolean_models(program, formula, expected_model):
    result = z3_adapter.check_z3_vc(condition(formula), replace(program, return_type=Type.BOOL))

    assert result.status is VCStatus.INVALID
    assert result.counterexample == expected_model


@pytest.mark.parametrize(
    "value, expected_status, expected_model",
    [(True, VCStatus.VALID, None), (False, VCStatus.INVALID, {})],
)
def test_constant_formulas(program, value, expected_status, expected_model):
    result = z3_adapter.check_z3_vc(condition(BoolConst(value)), program)

    assert result.status is expected_status
    assert result.counterexample == expected_model
    assert result.reason is None


@pytest.mark.parametrize(
    "formula, reason",
    [
        ("missing == 0", "Неизвестная переменная: missing"),
        ("flag + 1 == 2", "ожидает числовые операнды"),
        ("flag == x", "Несовместимые типы"),
        ("flag < flag", "Несовместимые типы"),
        (Variable("x"), "Ожидается булева формула"),
        (Formula(), "Неподдерживаемый узел"),
    ],
    ids=["missing-name", "boolean-arithmetic", "mixed-comparison", "boolean-order",
         "numeric-formula", "unsupported-node"],
)
def test_translation_error_reports_unknown_without_stopping_the_batch(program, formula, reason):
    location = SourceLocation("invalid.txt", 3, 1)
    vcs = [condition(formula, location=location), condition("x >= x", name="next")]

    invalid, following = z3_adapter.check_vcs(vcs, program)

    assert invalid.status is VCStatus.UNKNOWN
    assert invalid.counterexample is None
    assert reason in invalid.reason
    assert invalid.location == location
    assert following.status is VCStatus.VALID


@pytest.mark.parametrize(
    "formula, expected_solver_status",
    [("x + 1 > x", z3.unsat), ("x <= 0", z3.sat)],
)
def test_smtlib_is_a_parseable_query_for_the_negated_condition(
    program, formula, expected_solver_status,
):
    query = z3_adapter.vc_to_smtlib(condition(formula), program)
    solver = z3.Solver()
    solver.from_string(query)

    assert solver.check() == expected_solver_status
    if expected_solver_status == z3.sat:
        assert solver.model().eval(z3.Int("x")).as_long() > 0


def test_solver_unknown_preserves_timeout_reason_and_location(program, monkeypatch):
    solver = Mock()
    solver.check.return_value = z3.unknown
    solver.reason_unknown.return_value = "timeout"
    monkeypatch.setattr(z3_adapter.z3, "Solver", lambda: solver)
    location = SourceLocation("timeout.txt", 2, 1)

    result = z3_adapter.check_z3_vc(condition("x > 0", location=location), program)

    solver.set.assert_called_once_with(timeout=z3_adapter.TIMEOUT_MS)
    solver.model.assert_not_called()
    assert result.status is VCStatus.UNKNOWN
    assert result.reason == "timeout"
    assert result.counterexample is None
    assert result.location == location
