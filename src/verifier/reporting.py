"""Текст отчёта о верификации для CLI и GUI."""

from .nodes import (
    BinaryExpr,
    BoolConst,
    Compare,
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

# def format_formula(node: Formula | Expr) -> str:
#     """Преобразует формулу VC в текст, сохраняя порядок операций."""
#     match node:
#         case Variable(name):
#             return name
#         case BoolConst(value) | IntConst(value):
#             return str(value)
#         case Not(operand):
#             return f"(not {format_formula(operand)})"
#         case BinaryExpr(op, left, right) | Compare(op, left, right) | LogicExpr(op, left, right):
#             symbol = "→" if op is LogicOp.IMPLIES else op.value
#             return f"({format_formula(left)} {symbol} {format_formula(right)})"

#     raise TypeError(f"Неподдерживаемый узел формулы: {type(node).__name__}")

def flatten_logic(node: Formula, op: LogicOp) -> list[Formula]:
    match node:
        case LogicExpr(node_op, left, right) if node_op is op:
            return flatten_logic(left, op) + flatten_logic(right, op)
        case _:
            return [node]

def format_formula(node: Formula | Expr, level: int = 0) -> str:
    """Форматирует формулу VC с учётом уровня вложенности."""
    indent = "    " * level
    inner_indent = "    " * (level + 1)

    match node:
        case Variable(name):
            return name

        case BoolConst(value) | IntConst(value):
            return str(value)

        case Not(operand):
            return f"(not {format_formula(operand, level)})"

        case BinaryExpr(op, left, right) | Compare(op, left, right):
            return (
                f"({format_formula(left, level)} "
                f"{op.value} "
                f"{format_formula(right, level)})"
            )

        case LogicExpr(op, left, right):
            if op is LogicOp.IMPLIES:
                return (
                    f"(\n"
                    f"{inner_indent}{format_formula(left, level + 1)}\n"
                    f"{inner_indent}->\n"
                    f"{inner_indent}{format_formula(right, level + 1)}\n"
                    f"{indent})"
                )

            operands = flatten_logic(node, op)

            separator = f"\n{inner_indent}{op.value} "

            content = separator.join(
                format_formula(operand, level + 1)
                for operand in operands
            )

            return f"(\n{inner_indent}{content}\n{indent})"

    raise TypeError(
        f"Неподдерживаемый узел формулы: {type(node).__name__}"
    )
