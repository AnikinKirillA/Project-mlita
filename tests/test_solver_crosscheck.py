from itertools import product
from random import Random

import pytest

from _formula_oracle import evaluate
from verifier.nodes import (
    BoolConst, LogicExpr, LogicOp, Not, Variable, VCKind, VCStatus, VerificationCondition,
)
from verifier.parser import parse_program
from verifier.propositional_solver import check_propositional_vc


@pytest.mark.parametrize("seed", [0, 7, 42])
def test_generated_boolean_formulas_agree_with_z3(seed):
    z3 = pytest.importorskip("z3", reason="Кросс-проверка требует пакет z3-solver")
    program = parse_program(
        '@requires("True")\n@ensures("True")\n'
        'def f(a: bool, b: bool, c: bool, d: bool) -> bool:\n'
        '    return a\n'
    )
    variables = {parameter.name: z3.Bool(parameter.name) for parameter in program.parameters}
    atoms = [(Variable(name), symbol) for name, symbol in variables.items()]
    atoms += [(BoolConst(value), z3.BoolVal(value)) for value in (False, True)]
    operators = {
        LogicOp.AND: z3.And,
        LogicOp.OR: z3.Or,
        LogicOp.IMPLIES: z3.Implies,
    }
    random = Random(seed)

    def generate(depth):
        if depth == 0:
            return random.choice(atoms)
        if random.randrange(4) == 0:
            expression, z3_expression = generate(depth - 1)
            return Not(expression), z3.Not(z3_expression)
        op = random.choice(list(operators))
        left, z3_left = generate(depth - 1)
        right, z3_right = generate(depth - 1)
        return LogicExpr(op, left, right), operators[op](z3_left, z3_right)

    for index, depth in enumerate([2, 3, 4, 5] * 16):
        formula, z3_formula = generate(depth)
        vc = VerificationCondition(f"seed_{seed}_formula_{index}", VCKind.MAIN, formula)
        result = check_propositional_vc(vc, program)
        solver = z3.Solver()
        solver.add(z3.Not(z3_formula))
        assert result is not None, vc
        assert (result.name, result.kind, result.reason) == (vc.name, vc.kind, None)
        decision = solver.check()
        assert decision in (z3.sat, z3.unsat), vc
        assert result.status is (VCStatus.VALID if decision == z3.unsat else VCStatus.INVALID), vc
        if result.status is VCStatus.INVALID:
            model = result.counterexample
            assert model is not None and model.keys() <= variables.keys(), vc
            assert set(model.values()) <= {"True", "False"}, vc
            missing = sorted(variables.keys() - model.keys())
            assigned = {name: value == "True" for name, value in model.items()}
            for values in product((False, True), repeat=len(missing)):
                state = assigned | dict(zip(missing, values))
                assert evaluate(formula, state) is False, (vc, state)
        else:
            assert result.counterexample is None, vc
