"""Вычисление слабейшего предусловия над AST верификатора."""

from .nodes import (
    Assign,
    BinaryExpr,
    BoolConst,
    Compare,
    Expr,
    Formula,
    If,
    IntConst,
    LogicExpr,
    LogicOp,
    Not,
    Return,
    Sequence,
    Statement,
    Variable,
    While,
)


def substitute_expr(
    expression: Expr,
    variable: str,
    replacement: Expr
) -> Expr:
    """Подставить выражение вместо переменной в AST.

    expression  — исходное выражение.
    variable    — имя заменяемой переменной.
    replacement — выражение, подставляемое вместо переменной.

    Пример:
        expression:  x * 2
        variable:    "x"
        replacement: y + 3

        Результат: (y + 3) * 2
    """
    match expression:
        case Compare() | LogicExpr() | Not():
            return substitute_formula(expression, variable, replacement)

        case Variable(name):
            # Если имя переменной совпадает, заменяем весь узел.
            # Внутрь replacement повторно не заходим, поскольку
            # оно само может содержать заменяемую переменную.
            return replacement if name == variable else expression

        case IntConst() | BoolConst():
            # Константы не содержат переменных.
            return expression

        case BinaryExpr(op, left, right):
            # op — арифметическая операция (+, -, *).
            # left, right — левый и правый операнды.
            # Сохраняем операцию и рекурсивно обходим операнды.
            return BinaryExpr(
                op,
                substitute_expr(left, variable, replacement),
                substitute_expr(right, variable, replacement),
            )

        case _:
            raise TypeError(
                f"Неизвестный узел выражения: "
                f"{type(expression).__name__}"
            )


def substitute_formula(
    formula: Formula,
    variable: str,
    replacement: Expr
) -> Formula:
    """Подставить выражение вместо переменной в логической формуле.

    formula     — исходная логическая формула.
    variable    — имя заменяемой переменной.
    replacement — выражение, подставляемое вместо переменной.

    Пример:
        formula:     x > 5 and x < 10
        variable:    "x"
        replacement: y + 3

        Результат: (y + 3 > 5) and (y + 3 < 10)
    """
    match formula:
        case Variable(name) if name == variable:
            if not isinstance(replacement, Formula):
                raise TypeError("В формуле ожидается логическое выражение")
            return replacement

        case Variable():
            return formula

        case BoolConst():
            # Логические константы True и False
            # не содержат переменных.
            return formula

        case Compare(op, left, right):
            # op — операция сравнения (==, !=, <, >, ...).
            # left, right — выражения.
            return Compare(
                op,
                substitute_expr(left, variable, replacement),
                substitute_expr(right, variable, replacement),
            )

        case LogicExpr(op, left, right):
            # op — логическая связка (AND, OR, IMPLIES).
            # left, right — логические формулы.
            return LogicExpr(
                op,
                substitute_formula(left, variable, replacement),
                substitute_formula(right, variable, replacement),
            )

        case Not(operand):
            # operand — логическая формула под отрицанием.
            return Not(
                substitute_formula(operand, variable, replacement)
            )

        case _:
            raise TypeError(
                f"Неизвестный узел формулы: "
                f"{type(formula).__name__}"
            )


def calculate_wp(
    statement: Statement,
    postcondition: Formula
) -> Formula:
    """Вычислить слабейшее предусловие WP(C, Q).

    statement     — команда или последовательность команд C.
    postcondition — заданное постусловие Q.

    Пример:
        statement:     x = x + 3
        postcondition: x == 10
        результат:     x + 3 == 10
    """
    return _calculate_wp(
        statement,
        postcondition,
        postcondition
    )


def _calculate_wp(
    statement: Statement,
    postcondition: Formula,
    function_postcondition: Formula
) -> Formula:
    """Рекурсивное вычисление WP по дереву команд.

    statement — текущий обрабатываемый узел AST программы.

    postcondition — условие, которое должно выполняться
        после нормального завершения текущей команды.
        Изменяется при обратном обходе последовательности.

    function_postcondition — исходное постусловие функции
        (program.ensures). Не изменяется при рекурсивном
        обходе и используется при обработке return.
    """
    match statement:
        case Assign(target, value):
            # target — имя переменной, которой присваивается
            # значение; value — присваиваемое выражение.
            #
            # Правило: WP(x := e, Q) = Q[e/x].
            #
            # Пример:
            #   команда: x = x + 3
            #   Q:       x == 10
            #   WP:      x + 3 == 10
            return substitute_formula(
                postcondition, target, value
            )

        case Sequence(statements):
            # statements — список команд в порядке исполнения.
            #
            # Правило:
            # WP(C1; C2, Q) = WP(C1, WP(C2, Q)).
            for command in reversed(statements):
                postcondition = _calculate_wp(
                    command,
                    postcondition,
                    function_postcondition
                )

            return postcondition

        case If(condition, then_branch, else_branch):
            # condition   — логическое условие ветвления.
            # then_branch — команда истинной ветви.
            # else_branch — команда ложной ветви.
            #
            # Вычисляем WP обеих ветвей независимо
            # относительно одного постусловия.
            then_wp = _calculate_wp(
                then_branch,
                postcondition,
                function_postcondition
            )

            else_wp = _calculate_wp(
                else_branch,
                postcondition,
                function_postcondition
            )

            # Правило:
            # WP(if b then C1 else C2, Q) =
            # (b -> WP(C1, Q)) AND (not b -> WP(C2, Q)).
            return LogicExpr(
                LogicOp.AND,
                LogicExpr(
                    LogicOp.IMPLIES,
                    condition,
                    then_wp
                ),
                LogicExpr(
                    LogicOp.IMPLIES,
                    Not(condition),
                    else_wp
                ),
            )

        case While():
            # Используем заданный инвариант как приближение WP.
            #
            # Правило: WP(while b do {I} C, Q) = I.
            return statement.invariant

        case Return(value):
            # value — возвращаемое выражение.
            #
            # Подставляем его вместо специальной переменной
            # result в исходном постусловии функции.
            #
            # Используем function_postcondition, поскольку
            # команды после return не будут выполнены.
            #
            # Пример:
            #   команда: return x + 3
            #   ensures: result == 10
            #   WP:      x + 3 == 10
            return substitute_formula(
                function_postcondition, "result", value
            )

        case _:
            raise TypeError(
                f"Неизвестный узел команды: "
                f"{type(statement).__name__}"
            )
