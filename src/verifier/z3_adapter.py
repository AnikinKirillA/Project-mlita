"""Адаптер Z3 для проверки условий корректности (роль 5)."""

import z3
from z3.z3util import get_vars

if __package__:
    from . import nodes
else:
    import nodes


TIMEOUT_MS = 5000


def _variable_types(program: nodes.Program) -> dict[str, nodes.Type]:
    types = {parameter.name: parameter.type for parameter in program.parameters}
    types.update(program.variables)
    types["result"] = program.return_type
    return types


def _make_variables(program: nodes.Program) -> dict[str, z3.ExprRef]:
    constructors = {
        nodes.Type.INT: z3.Int,
        nodes.Type.REAL: z3.Real,
        nodes.Type.BOOL: z3.Bool,
    }
    return {name: constructors[typ](name)
            for name, typ in _variable_types(program).items()}


def _to_z3(node: nodes.Expr | nodes.Formula,
           variables: dict[str, z3.ExprRef]) -> z3.ExprRef:
    """Рекурсивно преобразует узел AST проекта в выражение Z3."""
    if isinstance(node, nodes.IntConst):
        return z3.IntVal(node.value)

    if isinstance(node, nodes.BoolConst):
        return z3.BoolVal(node.value)

    if isinstance(node, nodes.Variable):
        if node.name not in variables:
            raise ValueError(f"Неизвестная переменная: {node.name}")
        return variables[node.name]

    if isinstance(node, nodes.BinaryExpr):
        left = _to_z3(node.left, variables)
        right = _to_z3(node.right, variables)
        if node.op == nodes.ArithmeticOp.ADD:
            return left + right
        if node.op == nodes.ArithmeticOp.SUB:
            return left - right
        if node.op == nodes.ArithmeticOp.MUL:
            return left * right

    if isinstance(node, nodes.Compare):
        left = _to_z3(node.left, variables)
        right = _to_z3(node.right, variables)
        if node.op == nodes.CompareOp.EQ:
            return left == right
        if node.op == nodes.CompareOp.NE:
            return left != right
        if node.op == nodes.CompareOp.LT:
            return left < right
        if node.op == nodes.CompareOp.LE:
            return left <= right
        if node.op == nodes.CompareOp.GT:
            return left > right
        if node.op == nodes.CompareOp.GE:
            return left >= right

    if isinstance(node, nodes.LogicExpr):
        left = _to_z3(node.left, variables)
        right = _to_z3(node.right, variables)
        if node.op == nodes.LogicOp.AND:
            return z3.And(left, right)
        if node.op == nodes.LogicOp.OR:
            return z3.Or(left, right)
        if node.op == nodes.LogicOp.IMPLIES:
            return z3.Implies(left, right)

    if isinstance(node, nodes.Not):
        return z3.Not(_to_z3(node.operand, variables))

    raise ValueError(f"Неподдерживаемый узел или операция: {node!r}")


def _make_solver(formula: z3.BoolRef) -> z3.Solver:
    # Общий Solver поддерживает сочетания Bool, Int, Real и нелинейные операции.
    solver = z3.Solver()
    solver.set(timeout=TIMEOUT_MS)
    solver.add(z3.Not(formula))
    return solver


def vc_to_smtlib(vc: nodes.VerificationCondition, program: nodes.Program) -> str:
    """Возвращает запрос SMT-LIB для проверки отрицания VC (для отладки)."""
    formula = _to_z3(vc.formula, _make_variables(program))
    if not z3.is_bool(formula):
        raise ValueError(f"Условие {vc.name} должно быть булевой формулой")
    return _make_solver(formula).to_smt2()


def check_vcs(
    vcs: list[nodes.VerificationCondition],
    program: nodes.Program,
) -> list[nodes.VCResult]:
    variables = _make_variables(program)
    results = []

    for vc in vcs:
        formula = _to_z3(vc.formula, variables)
        if not z3.is_bool(formula):
            raise ValueError(f"Условие {vc.name} должно быть булевой формулой")

        # У каждого VC свой решатель: формулы не влияют друг на друга.
        solver = _make_solver(formula)
        status = solver.check()

        if status == z3.unsat:
            result = nodes.VCResult(vc.name, vc.kind, nodes.VCStatus.VALID)
        elif status == z3.sat:
            model = solver.model()
            # Только переменные данного VC, а не все переменные программы.
            counterexample = {
                str(var.decl().name()): str(model.eval(var, model_completion=True))
                for var in get_vars(formula)
            }
            result = nodes.VCResult(
                vc.name, vc.kind, nodes.VCStatus.INVALID,
                counterexample=counterexample,
            )
        else:
            result = nodes.VCResult(
                vc.name, vc.kind, nodes.VCStatus.UNKNOWN,
                reason=solver.reason_unknown(),
            )

        results.append(result)

    return results
