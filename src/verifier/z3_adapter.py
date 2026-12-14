"""Проверка условий корректности с помощью Z3."""

import operator

import z3
from z3.z3util import get_vars

from .nodes import (
    ArithmeticOp,
    BinaryExpr,
    BoolConst,
    Compare,
    CompareOp,
    Expr,
    Formula,
    IntConst,
    LogicExpr,
    LogicOp,
    Not,
    Program,
    Type,
    VCResult,
    VCStatus,
    Variable,
    VerificationCondition,
)


TIMEOUT_MS = 5000

_VARIABLE_CONSTRUCTORS = {
    Type.INT: z3.Int,
    Type.REAL: z3.Real,
    Type.BOOL: z3.Bool,
}
_ARITHMETIC_OPERATORS = {
    ArithmeticOp.ADD: operator.add,
    ArithmeticOp.SUB: operator.sub,
    ArithmeticOp.MUL: operator.mul,
}
_COMPARISON_OPERATORS = {
    CompareOp.EQ: operator.eq,
    CompareOp.NE: operator.ne,
    CompareOp.LT: operator.lt,
    CompareOp.LE: operator.le,
    CompareOp.GT: operator.gt,
    CompareOp.GE: operator.ge,
}
_LOGICAL_OPERATORS = {
    LogicOp.AND: z3.And,
    LogicOp.OR: z3.Or,
    LogicOp.IMPLIES: z3.Implies,
}


class _TranslationError(ValueError):
    """Формулу нельзя перевести в корректное выражение Z3."""


def _make_variables(program: Program) -> dict[str, z3.ExprRef]:
    types = program.variables | {parameter.name: parameter.type for parameter in program.parameters}
    types["result"] = program.return_type
    return {name: _VARIABLE_CONSTRUCTORS[typ](name) for name, typ in types.items()}


def _to_z3(
    node: Expr | Formula,
    variables: dict[str, z3.ExprRef],
) -> z3.ExprRef:
    match node:
        case IntConst(value):
            return z3.IntVal(value)

        case BoolConst(value):
            return z3.BoolVal(value)

        case Variable(name):
            if name not in variables:
                raise _TranslationError(f"Неизвестная переменная: {name}")
            return variables[name]

        case BinaryExpr(op, left, right):
            lhs, rhs = _to_z3(left, variables), _to_z3(right, variables)
            if not (z3.is_arith(lhs) and z3.is_arith(rhs)):
                raise _TranslationError(f"Операция {op.value} ожидает числовые операнды")
            return _ARITHMETIC_OPERATORS[op](lhs, rhs)

        case Compare(op, left, right):
            lhs, rhs = _to_z3(left, variables), _to_z3(right, variables)
            if z3.is_arith(lhs) and z3.is_arith(rhs):
                return _COMPARISON_OPERATORS[op](lhs, rhs)
            if op in (CompareOp.EQ, CompareOp.NE) and z3.is_bool(lhs) and z3.is_bool(rhs):
                return _COMPARISON_OPERATORS[op](lhs, rhs)
            raise _TranslationError(f"Несовместимые типы операндов для сравнения {op.value}")

        case LogicExpr(op, left, right):
            return _LOGICAL_OPERATORS[op](
                _to_bool(left, variables), _to_bool(right, variables),
            )

        case Not(operand):
            return z3.Not(_to_bool(operand, variables))

    raise _TranslationError(f"Неподдерживаемый узел: {type(node).__name__}")


def _to_bool(
    node: Expr | Formula,
    variables: dict[str, z3.ExprRef],
) -> z3.BoolRef:
    expression = _to_z3(node, variables)
    if not isinstance(expression, z3.BoolRef):
        raise _TranslationError("Ожидается булева формула")
    return expression


def _make_solver(formula: z3.BoolRef) -> z3.Solver:
    solver = z3.Solver()
    solver.set(timeout=TIMEOUT_MS)
    solver.add(z3.Not(formula))
    return solver


def vc_to_smtlib(vc: VerificationCondition, program: Program) -> str:
    """Возвращает запрос SMT-LIB для проверки отрицания VC."""
    formula = _to_bool(vc.formula, _make_variables(program))
    return _make_solver(formula).to_smt2()


def _check_vc(
    vc: VerificationCondition,
    variables: dict[str, z3.ExprRef],
) -> VCResult:
    try:
        formula = _to_bool(vc.formula, variables)
    except _TranslationError as exc:
        return VCResult(
            vc.name, vc.kind, VCStatus.UNKNOWN, reason=str(exc), location=vc.location,
        )

    solver = _make_solver(formula)
    status = solver.check()

    if status == z3.unsat:
        return VCResult(vc.name, vc.kind, VCStatus.VALID, location=vc.location)

    if status == z3.sat:
        model = solver.model()
        counterexample = {
            str(variable.decl().name()): str(model.eval(variable, model_completion=True))
            for variable in get_vars(formula)
        }
        return VCResult(
            vc.name, vc.kind, VCStatus.INVALID,
            counterexample=counterexample, location=vc.location,
        )

    return VCResult(
        vc.name, vc.kind, VCStatus.UNKNOWN,
        reason=solver.reason_unknown(), location=vc.location,
    )


def check_z3_vc(vc: VerificationCondition, program: Program) -> VCResult:
    """Проверяет одно условие корректности."""
    return _check_vc(vc, _make_variables(program))


def check_vcs(
    vcs: list[VerificationCondition],
    program: Program,
) -> list[VCResult]:
    """Проверяет каждое условие независимо и возвращает результаты в том же порядке."""
    variables = _make_variables(program)
    return [_check_vc(vc, variables) for vc in vcs]
