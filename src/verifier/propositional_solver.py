"""Проверка булевых условий корректности с помощью DPLL."""

from itertools import count

from .nodes import (
    BoolConst, Compare, CompareOp, Expr, Formula, LogicExpr, LogicOp, Not, Program, Type,
    Variable, VCResult, VCStatus, VerificationCondition,
)

Clause = tuple[int, ...]


class _UnsupportedFormula(Exception):
    pass


def _to_cnf(formula: Formula, types: dict[str, Type]):
    clauses: list[Clause] = []
    variables: dict[str, int] = {}
    numbers = count(1)

    # положительное число — переменная, отрицательное - её отрицание
    def encode(node: Expr) -> int:
        if isinstance(node, Variable):
            if types.get(node.name) is not Type.BOOL:
                raise _UnsupportedFormula
            if node.name not in variables:
                variables[node.name] = next(numbers)
            return variables[node.name]

        # для константы сразу закрепляем нужное значение клаузой из одного литерала
        if isinstance(node, BoolConst):
            number = next(numbers)
            clauses.append((number if node.value else -number,))
            return number

        if isinstance(node, Not):
            return -encode(node.operand)

        if isinstance(node, Compare):
            if node.op not in (CompareOp.EQ, CompareOp.NE):
                raise _UnsupportedFormula
            left = encode(node.left)
            right = encode(node.right)
            result = next(numbers)
            # result истинно, когда операнды равны.
            clauses.extend([
                (-result, -left, right),
                (-result, left, -right),
                (result, left, right),
                (result, -left, -right),
            ])
            return result if node.op is CompareOp.EQ else -result

        if not isinstance(node, LogicExpr):
            raise _UnsupportedFormula

        left = encode(node.left)
        right = encode(node.right)
        op = node.op
        if op is LogicOp.IMPLIES:
            left, op = -left, LogicOp.OR

        # вводим переменную для результата операции
        # и добавляем дизъюнкции, которые связывают её с операндами
        result = next(numbers)
        # Например, для AND первые две клаузы задают "результат -> оба операнда",
        # а третья - "оба операнда -> результат".
        if op is LogicOp.AND:
            clauses.extend([(-result, left), (-result, right), (result, -left, -right)])
        elif op is LogicOp.OR:
            clauses.extend([(result, -left), (result, -right), (-result, left, right)])
        else:
            raise _UnsupportedFormula
        return result

    # ищем, когда исходная формула ложна: это и считаем контрпримером
    clauses.append((-encode(formula),))
    return clauses, variables


def _assign(clauses: list[Clause], literal: int) -> list[Clause]:
    # Истинные дизъюнкции убираем, из остальных вычёркиваем ложный литерал
    return [tuple(x for x in clause if x != -literal)
            for clause in clauses if literal not in clause]


def _dpll(clauses: list[Clause]) -> dict[int, bool] | None:
    branches: list[tuple[list[Clause], dict[int, bool]]] = [(clauses, {})]
    while branches:
        clauses, values = branches.pop()
        # пустая дизъюнкция - противоречие, пустой список - всё выполнено
        while clauses and () not in clauses: # если в клаузе остался один литерал, он обязан быть истинным
            shortest = min(clauses, key=len)
            literal = shortest[0]
            if len(shortest) > 1:
                literals = {x for clause in clauses for x in clause}
                # Литерал без противоположного знака можно сделать истинным:
                # это выполнит несколько клауз и не помешает остальным
                pure = next((x for x in literals if -x not in literals), None)
                if pure is not None:
                    literal = pure
                else: # если текущий выбор не сработает, попробуем обратный
                    opposite = values | {abs(literal): literal < 0}
                    branches.append((_assign(clauses, -literal), opposite))
            values[abs(literal)] = literal > 0
            clauses = _assign(clauses, literal)
        if not clauses:
            return values
    return None


def check_propositional_vc(
    vc: VerificationCondition, program: Program,
) -> VCResult | None:
    """Проверка условия, для небулевой формулы возвращает None."""
    types = program.variables | {p.name: p.type for p in program.parameters}
    types['result'] = program.return_type
    try:
        clauses, variables = _to_cnf(vc.formula, types)
    except _UnsupportedFormula:
        return None

    values = _dpll(clauses) # если отрицание невыполнимо, опровергнуть исходное условие нельзя

    if values is None:
        return VCResult(vc.name, vc.kind, VCStatus.VALID, location=vc.location)

    # В контрпримере оставляем только исходные переменные
    # Если DPLL не понадобилось значение переменной, можно подставить false
    counterexample = {name: str(values.get(number, False))
                      for name, number in variables.items()}
    return VCResult(
        vc.name, vc.kind, VCStatus.INVALID, counterexample, location=vc.location,
    )


def check_propositional_vcs(
    vcs: list[VerificationCondition], program: Program,
) -> list[VCResult | None]:
    """Проверяет VC по отдельности и сохраняет порядок результатов, включая None."""
    return [check_propositional_vc(vc, program) for vc in vcs]
