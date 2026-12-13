"""Evaluate the supported AST at a concrete state for semantic assertions."""

import operator

from verifier.nodes import BinaryExpr, BoolConst, Compare, IntConst, LogicExpr, LogicOp, Not, Variable


_ARITHMETIC = {"+": operator.add, "-": operator.sub, "*": operator.mul}
_COMPARISONS = {
    "==": operator.eq, "!=": operator.ne, "<": operator.lt,
    "<=": operator.le, ">": operator.gt, ">=": operator.ge,
}


def evaluate(node, state):
    match node:
        case Variable(name):
            return state[name]
        case IntConst(value) | BoolConst(value):
            return value
        case BinaryExpr(op, left, right):
            return _ARITHMETIC[op.value](evaluate(left, state), evaluate(right, state))
        case Compare(op, left, right):
            return _COMPARISONS[op.value](evaluate(left, state), evaluate(right, state))
        case Not(operand):
            return not evaluate(operand, state)
        case LogicExpr(LogicOp.AND, left, right):
            return evaluate(left, state) and evaluate(right, state)
        case LogicExpr(LogicOp.OR, left, right):
            return evaluate(left, state) or evaluate(right, state)
        case LogicExpr(LogicOp.IMPLIES, left, right):
            return not evaluate(left, state) or evaluate(right, state)
        case _:
            raise TypeError(f"Unsupported test expression: {node!r}")
