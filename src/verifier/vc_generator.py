"""Генерация verification conditions для AST верификатора."""

from __future__ import annotations

from dataclasses import dataclass

from .nodes import (
    BoolConst,
    Formula,
    If,
    LogicExpr,
    LogicOp,
    Not,
    Program,
    Return,
    Sequence,
    Statement,
    VerificationCondition,
    VCKind,
    While,
)
from .wp import calculate_wp

def make_not(formula: Formula) -> Formula:
    """Построить отрицание формулы с простыми упрощениями."""
    if isinstance(formula, BoolConst):
        return BoolConst(not formula.value)

    if isinstance(formula, Not):
        return formula.operand

    return Not(formula)


def make_and(left: Formula, right: Formula) -> Formula:
    """Построить конъюнкцию с упрощением булевых констант."""
    if isinstance(left, BoolConst):
        return right if left.value else BoolConst(False)

    if isinstance(right, BoolConst):
        return left if right.value else BoolConst(False)

    return LogicExpr(LogicOp.AND, left, right)


def make_implies(left: Formula, right: Formula) -> Formula:
    """Построить импликацию с упрощением булевых констант."""
    if isinstance(left, BoolConst):
        return right if left.value else BoolConst(True)

    if isinstance(right, BoolConst):
        return BoolConst(True) if right.value else make_not(left)

    return LogicExpr(LogicOp.IMPLIES, left, right)


def _contains_while(statement: Statement) -> bool:
    """Проверить, содержит ли команда цикл на любом уровне вложенности."""
    match statement:
        case While():
            return True
        case Sequence(statements):
            return any(_contains_while(command) for command in statements)
        case If(_condition, then_branch, else_branch):
            return _contains_while(then_branch) or _contains_while(else_branch)
        case _:
            return False


def _always_returns(statement: Statement) -> bool:
    """Проверить, завершает ли команда выполнение функции на всех путях."""
    match statement:
        case Return():
            return True
        case If(_condition, then_branch, else_branch):
            return _always_returns(then_branch) and _always_returns(else_branch)
        case Sequence(statements):
            # Достаточно первой команды, которая гарантированно завершает функцию:
            # всё, что расположено после неё, недостижимо.
            return any(_always_returns(command) for command in statements)
        case _:
            return False


def _reachable_prefix(statements: list[Statement]) -> list[Statement]:
    """Оставить последовательность только до первой безусловной остановки."""
    result: list[Statement] = []
    for command in statements:
        result.append(command)
        if _always_returns(command):
            break
    return result


def _calculate_vc_wp(
    statement: Statement,
    postcondition: Formula,
    return_postcondition: Formula | None = None,
) -> Formula:
    """WP-подобное преобразование для тела, содержащего вложенный цикл.

    Обычный calculate_wp теряет постусловие,
    которое должно проверяться после вложенного цикла.
    Здесь для вложенного while сохраняется условие выхода, а его собственные
    initialization/preservation/exit VC генерируются отдельным обходом.
    Для программ без вложенных циклов используется исходный calculate_wp.
    """
    match statement:
        case Sequence(statements):
            result = postcondition
            # Команды после return (или if, обе ветви которого возвращают)
            # не влияют на результат выполнения программы.
            for command in reversed(_reachable_prefix(statements)):
                result = _calculate_vc_wp(
                    command, result, return_postcondition
                )
            return result
        case If(condition, then_branch, else_branch):
            then_wp = _calculate_vc_wp(
                then_branch, postcondition, return_postcondition
            )
            else_wp = _calculate_vc_wp(
                else_branch, postcondition, return_postcondition
            )
            return make_and(
                make_implies(condition, then_wp),
                make_implies(make_not(condition), else_wp),
            )
        case While(condition, invariant, _body):
            exit_context = make_and(invariant, make_not(condition))
            return make_implies(exit_context, postcondition)
        case Return() if return_postcondition is not None:
            return calculate_wp(statement, return_postcondition)
        case _:
            return calculate_wp(statement, postcondition)


def _calculate_wp_for_if_loops(
    statement: Statement,
    postcondition: Formula,
    inside_if_branch: bool = False,
    return_postcondition: Formula | None = None,
) -> Formula:
    """Вычислить WP, исправляя только циклы, расположенные внутри ветвей If.

    Для обычных циклов сохраняется исходное поведение calculate_wp().
    Если while находится в ветви If, используем его контракт выхода:
    (invariant AND NOT(condition)) -> postcondition.
    """
    match statement:
        case Sequence(statements):
            result = postcondition
            # Не включаем в WP недостижимый хвост после безусловного return.
            for command in reversed(_reachable_prefix(statements)):
                result = _calculate_wp_for_if_loops(
                    command,
                    result,
                    inside_if_branch,
                    return_postcondition,
                )
            return result

        case If(condition, then_branch, else_branch):
            then_wp = _calculate_wp_for_if_loops(
                then_branch,
                postcondition,
                True,
                return_postcondition,
            )
            else_wp = _calculate_wp_for_if_loops(
                else_branch,
                postcondition,
                True,
                return_postcondition,
            )
            return make_and(
                make_implies(condition, then_wp),
                make_implies(make_not(condition), else_wp),
            )

        case While(condition, invariant, _body) if inside_if_branch:
            exit_context = make_and(invariant, make_not(condition))
            return make_implies(exit_context, postcondition)

        case Return() if return_postcondition is not None:
            return calculate_wp(statement, return_postcondition)

        case _:
            return calculate_wp(statement, postcondition)


@dataclass(frozen=True)
class _PathStep:
    """Один шаг пути до команды.

    kind:
        "statement" - команда, которую нужно выполнить;
        "guard"     - условие, которое должно быть истинно.
    """

    kind: str
    value: Statement | Formula


def _apply_path(
    formula: Formula,
    path: list[_PathStep],
) -> Formula:
    """Преобразовать формулу для состояния в конце пути
    в предусловие для состояния в начале пути.

    Команды обрабатываются через WP.
    Условия ветвлений добавляются как импликации.

    Пример:
    для
        x = x + 1
        if x > 0:
            y = y + 1

    и целевой формулы I получится:

        WP(x := x + 1, x + 1 > 0 -> WP(y := y + 1, I))
    """

    result = formula

    # Путь задан в порядке исполнения.
    # WP вычисляется в обратном порядке.
    for step in reversed(path):
        if step.kind == "statement":
            result = calculate_wp(step.value, result)

        elif step.kind == "guard":
            result = make_implies(step.value, result)

        else:
            raise ValueError(f"Неизвестный тип шага пути: {step.kind}")

    return result

class VCGenerator:
    """Генерирует обязанности корректности для программы."""

    def __init__(self, program: Program):
        self.program = program
        self.conditions: list[VerificationCondition] = []

        self._loop_counter = 0

    def generate(self) -> list[VerificationCondition]:
        """Сгенерировать все VC программы."""

        self.conditions = []
        self._loop_counter = 0

        # 1. Основное условие корректности функции:
        # requires -> WP(body, ensures)

        # Для while calculate_wp возвращает инвариант.
        # Дополнительно проверяется корректность самих циклов отдельными VC ниже.

        main_wp = _calculate_wp_for_if_loops(
            self.program.body,
            self.program.ensures,
            return_postcondition=self.program.ensures,
        )

        main_formula = make_implies(
            self.program.requires,
            main_wp,
        )

        self.conditions.append(
            VerificationCondition(
                name="main",
                kind=VCKind.MAIN,
                formula=main_formula,
                location=self.program.location,
            )
        )

        # 2. Найти все циклы и сгенерировать для них VC.

        # Начальный контекст - requires.
        # Начальный путь пустой.

        self._visit(
            statement=self.program.body,
            postcondition=self.program.ensures,
            context=self.program.requires,
            path=[],
        )

        return self.conditions

    def _visit(
        self,
        statement: Statement,
        postcondition: Formula,
        context: Formula,
        path: list[_PathStep],
    ) -> None:
        """Найти циклы внутри statement и сгенерировать для них VC.

        postcondition:
            Условие, которое должно выполняться после завершения
            текущей команды.

        context:
            Условие, известное при входе в текущий блок.

        path:
            Команды и guards, которые необходимо пройти от входа
            в текущий блок до рассматриваемой команды.
        """

        match statement:
            case Sequence(statements):
                self._visit_sequence(
                    statements=statements,
                    postcondition=postcondition,
                    context=context,
                    path=path,
                )

            case If(condition, then_branch, else_branch):
                # В истинной ветви известно condition.
                then_path = [
                    *path,
                    _PathStep("guard", condition),
                ]

                self._visit(
                    statement=then_branch,
                    postcondition=postcondition,
                    context=context,
                    path=then_path,
                )

                # В ложной ветви известно not condition.
                else_path = [
                    *path,
                    _PathStep("guard", make_not(condition)),
                ]

                self._visit(
                    statement=else_branch,
                    postcondition=postcondition,
                    context=context,
                    path=else_path,
                )

            case While():
                self._process_while(
                    loop=statement,
                    postcondition=postcondition,
                    context=context,
                    path=path,
                )

            case _:
                # Assign и Return сами по себе не содержат вложенных
                # циклов, поэтому дополнительно обходить их не нужно.
                return

    def _visit_sequence(
        self,
        statements: list[Statement],
        postcondition: Formula,
        context: Formula,
        path: list[_PathStep],
    ) -> None:
        """Обойти последовательность, учитывая границы циклов.

        До первого цикла путь строится от исходного контекста обычным WP.
        После цикла состояние на границе известно из его инварианта и
        отрицания условия выхода. Поэтому для следующих команд нельзя
        продолжать проталкивать WP через весь префикс: это
        превращало бы значения переменных после цикла в значения до него.

        Обычные команды между двумя циклами остаются в path и учитываются
        при проверке инициализации следующего цикла.
        """

        current_context = context
        current_path = list(path)

        for index, command in enumerate(statements):
            suffix = Sequence(statements[index + 1:])
            command_postcondition = _calculate_wp_for_if_loops(
                suffix,
                postcondition,
                return_postcondition=self.program.ensures,
            )

            self._visit(
                statement=command,
                postcondition=command_postcondition,
                context=current_context,
                path=current_path,
            )

            # Цикл создаёт cut point: после его завершения известно invariant AND NOT condition.
            # Сбрасываем старый путь, чтобы не применять WP к командам, выполненным до этого цикла.
            if isinstance(command, While):
                current_context = make_and(
                    command.invariant,
                    make_not(command.condition),
                )
                current_path = []
            else:
                current_path.append(_PathStep("statement", command))

            # return завершает функцию. То же верно для if, если обе его
            # ветви гарантированно завершаются через return.
            # Следующие команды недостижимы и не должны порождать VC.
            if _always_returns(command):
                break

    def _process_while(
        self,
        loop: While,
        postcondition: Formula,
        context: Formula,
        path: list[_PathStep],
    ) -> None:
        """Сгенерировать три стандартные обязанности цикла.

        1. Initialization:
               context AND path -> invariant

        2. Preservation:
               invariant AND condition -> WP(body, invariant)

        3. Exit:
               invariant AND NOT condition -> postcondition

        После генерации VC рекурсивно обрабатывается тело цикла, чтобы найти вложенные циклы.
        """

        self._loop_counter += 1
        loop_number = self._loop_counter

        invariant = loop.invariant
        condition = loop.condition


        # Нужно доказать, что при первом входе в цикл выполняется его инвариант.

        # Для цикла внутри последовательности учитываем команды, которые выполнялись до него.

        # Для цикла внутри if учитываем условие соответствующей ветви.

        # Для вложенного цикла context уже содержит инвариант внешнего цикла и условие продолжения внешнего цикла.

        invariant_at_entry = _apply_path(
            formula=invariant,
            path=path,
        )

        initialization_formula = make_implies(
            context,
            invariant_at_entry,
        )

        self.conditions.append(
            VerificationCondition(
                name=f"loop_{loop_number}_initialization",
                kind=VCKind.LOOP_INITIALIZATION,
                formula=initialization_formula,
                location=loop.location,
            )
        )


        # Предполагаем, что инвариант выполняется и условие цикла истинно.
        # После одного выполнения тела инвариант должен сохраниться.

        # WP тела вычисляется относительно инварианта.

        # Если внутри тела есть вложенный while, calculate_wp использует его собственный инвариант.
        # Обязанности вложенного цикла будут сгенерированы отдельным обходом.

        if _contains_while(loop.body):
            body_wp = _calculate_vc_wp(
                loop.body,
                invariant,
                return_postcondition=self.program.ensures,
            )
        else:
            body_wp = _calculate_wp_for_if_loops(
                loop.body,
                invariant,
                return_postcondition=self.program.ensures,
            )

        preservation_context = make_and(
            invariant,
            condition,
        )

        preservation_formula = make_implies(
            preservation_context,
            body_wp,
        )

        self.conditions.append(
            VerificationCondition(
                name=f"loop_{loop_number}_preservation",
                kind=VCKind.LOOP_PRESERVATION,
                formula=preservation_formula,
                location=loop.location,
            )
        )


        # При выходе из цикла:
        #   invariant AND NOT condition

        # должно выполняться постусловие, необходимое для
        # корректного выполнения оставшейся части программы.

        # postcondition уже учитывает суффикс после текущего цикла.

        exit_context = make_and(
            invariant,
            make_not(condition),
        )

        exit_formula = make_implies(
            exit_context,
            postcondition,
        )

        self.conditions.append(
            VerificationCondition(
                name=f"loop_{loop_number}_exit",
                kind=VCKind.LOOP_EXIT,
                formula=exit_formula,
                location=loop.location,
            )
        )

        # Внутри тела цикла известно:
        #   invariant AND condition

        # Это контекст для поиска вложенных циклов.
        # Постусловием тела является invariant внешнего цикла:
        # после выполнения тела внешний инвариант должен сохраниться.

        # Путь сбрасывается, потому что context уже описывает
        # состояние на входе в тело текущего цикла.

        body_context = preservation_context

        self._visit(
            statement=loop.body,
            postcondition=invariant,
            context=body_context,
            path=[],
        )

def generate_vcs(program: Program) -> list[VerificationCondition]:
    """Сгенерировать все vc программы.

    Args:
        program: AST программы.

    Returns:
        Список VerificationCondition.
    """

    return VCGenerator(program).generate()
