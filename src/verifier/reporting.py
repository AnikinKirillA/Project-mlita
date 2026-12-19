"""Текст отчёта о верификации для CLI и GUI."""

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
    Variable,
    VCKind,
    VCStatus,
)

VC_VALID_MESSAGES = {
    VCKind.MAIN: "Выполнено основное условие корректности программы.",
    VCKind.LOOP_INITIALIZATION: "Инвариант выполняется перед первой итерацией цикла.",
    VCKind.LOOP_PRESERVATION: "Инвариант не нарушается после одной итерации цикла.",
    VCKind.LOOP_EXIT: "При выходе из цикла требуемое условие выполняется.",
}

VC_INVALID_MESSAGES = {
    VCKind.MAIN: "Не выполнено основное условие корректности программы.",
    VCKind.LOOP_INITIALIZATION: "Инвариант может не выполняться перед первой итерацией цикла.",
    VCKind.LOOP_PRESERVATION: "Инвариант может нарушиться после одной итерации цикла.",
    VCKind.LOOP_EXIT: "При выходе из цикла требуемое условие может не выполняться.",
}

VC_UNKNOWN_MESSAGES = {
    VCKind.MAIN: "Не удалось проверить основное условие корректности программы.",
    VCKind.LOOP_INITIALIZATION: "Не удалось проверить инвариант перед первой итерацией цикла.",
    VCKind.LOOP_PRESERVATION: "Не удалось проверить сохранение инварианта после итерации цикла.",
    VCKind.LOOP_EXIT: "Не удалось проверить требуемое условие при выходе из цикла.",
}

VERIFICATION_HEADINGS = {
    VCStatus.VALID: ("Программа прошла проверку!", "#238636"),
    VCStatus.INVALID: ("Программа не прошла проверку!", "#d1242f"),
    VCStatus.UNKNOWN: ("Корректность программы не может быть установлена.", "#d1242f"),
}

VC_HEADINGS = {
    VCStatus.VALID: ("Корректные условия: ", "#2AA142"),
    VCStatus.INVALID: ("Некорректные условия: ", "#d3444e"),
    VCStatus.UNKNOWN: ("Условия, для которых не удалось установить корректность: ", "#d3444e"),
}

_OPERATOR_PRECEDENCE = {
    LogicOp.IMPLIES: 1,
    LogicOp.OR: 2,
    LogicOp.AND: 3,
    ArithmeticOp.ADD: 6,
    ArithmeticOp.SUB: 6,
    ArithmeticOp.MUL: 7,
}
_NOT_PRECEDENCE = 4
_COMPARISON_PRECEDENCE = 5

_NEGATED_COMPARISON = {
    CompareOp.EQ: CompareOp.NE,
    CompareOp.NE: CompareOp.EQ,
    CompareOp.LT: CompareOp.GE,
    CompareOp.LE: CompareOp.GT,
    CompareOp.GT: CompareOp.LE,
    CompareOp.GE: CompareOp.LT,
}

def flatten_logic(node: Formula, op: LogicOp) -> list[Formula]:
    match node:
        case LogicExpr(node_op, left, right) if node_op is op:
            return flatten_logic(left, op) + flatten_logic(right, op)
        case _:
            return [node]


def format_formula(node: Formula | Expr, level: int = 0, *, min_precedence: int = 0) -> str:
    """Форматирует формулу VC с учётом приоритета операций."""

    match node:
        case Variable(name):
            return name

        case BoolConst(value) | IntConst(value):
            return str(value)

        case Not(Not(operand)):
            return format_formula(operand, level, min_precedence=min_precedence)

        case Not(Compare(op, left, right)):
            comparison = Compare(_NEGATED_COMPARISON[op], left, right)
            return format_formula(comparison, level, min_precedence=min_precedence)

        case Not(operand):
            operand_text = format_formula(operand, level, min_precedence=_NOT_PRECEDENCE)
            text = f"not {operand_text}"
            return f"({text})" if _NOT_PRECEDENCE < min_precedence else text

        case BinaryExpr(op, left, right):
            precedence = _OPERATOR_PRECEDENCE[op]
            left_text = format_formula(left, level, min_precedence=precedence)
            right_precedence = precedence + 1 if op is ArithmeticOp.SUB else precedence
            right_text = format_formula(right, level, min_precedence=right_precedence)
            text = f"{left_text} {op.value} {right_text}"
            return f"({text})" if precedence < min_precedence else text

        case Compare(op, left, right):
            # В сравнении явно выделяем арифметические операнды целиком.
            operand_precedence = _OPERATOR_PRECEDENCE[ArithmeticOp.MUL] + 1
            left_text = format_formula(left, level, min_precedence=operand_precedence)
            right_text = format_formula(right, level, min_precedence=operand_precedence)
            text = f"{left_text} {op.value} {right_text}"
            return f"({text})" if _COMPARISON_PRECEDENCE < min_precedence else text

        case LogicExpr(op, left, right):
            precedence = _OPERATOR_PRECEDENCE[op]
            parenthesized = precedence < min_precedence
            content_level = level + 1 if parenthesized else level
            indent = "    " * content_level

            if op is LogicOp.IMPLIES:
                operand_level = content_level + 1
                operand_indent = "    " * operand_level
                operands = []
                for operand in (left, right):
                    operand_text = format_formula(operand, operand_level)
                    if "\n" in operand_text:
                        operands.append(f"(\n{operand_indent}{operand_text}\n{indent})")
                    else:
                        operands.append(f"({operand_text})")
                content = " -> ".join(operands)
            else:
                separator = f"\n{indent}{op.value} "
                content = separator.join(
                    format_formula(operand, content_level, min_precedence=precedence)
                    for operand in flatten_logic(node, op)
                )

            if parenthesized:
                closing_indent = "    " * level
                return f"(\n{indent}{content}\n{closing_indent})"
            return content

    raise TypeError(
        f"Неподдерживаемый узел формулы: {type(node).__name__}"
    )
