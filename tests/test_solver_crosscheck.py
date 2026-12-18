from itertools import product
from random import Random
from textwrap import dedent

import pytest
import z3

from _formula_oracle import evaluate
from verifier.nodes import (
    BoolConst, Compare, CompareOp, LogicExpr, LogicOp, Not, Variable, VCKind, VCStatus,
    VerificationCondition,
)
from verifier.parser import parse_program
from verifier.propositional_solver import check_propositional_vc
from verifier.vc_generator import generate_vcs
from verifier.z3_adapter import check_z3_vc


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("""
            @requires("True")
            @ensures("result == True")
            def f() -> bool:
                return True
        """, VCStatus.VALID),
        ("""
            @requires("flag")
            @ensures("result == True")
            def f(flag: bool) -> bool:
                if flag:
                    return False
                return True
        """, VCStatus.INVALID),
        ("""
            @requires("True")
            @ensures("result == flag")
            def f(flag: bool) -> bool:
                if flag:
                    return True
                return False
        """, VCStatus.VALID),
        ("""
            @requires("True")
            @ensures("result == ((a and not b) or (not a and b))")
            def xor(a: bool, b: bool) -> bool:
                different = a != b
                return different
        """, VCStatus.VALID),
        ("""
            @requires("True")
            @ensures("not result")
            def f(flag: bool) -> bool:
                while flag:
                    invariant(True)
                    flag = False
                return flag
        """, VCStatus.VALID),
        ("""
            @requires("True")
            @ensures("((a_high != b_high) and result == b_high) or ((a_high == b_high) and result == (not a_low and b_low))")
            def binary_less_than(a_high: bool, a_low: bool, b_high: bool, b_low: bool) -> bool:
                return (not a_high and b_high) or (a_high == b_high and not a_low and b_low)
        """, VCStatus.VALID),
    ],
    ids=["return-true", "counterexample", "if-flag", "xor", "while-flag", "binary-less-than"],
)
def test_boolean_programs_agree_in_dpll_and_z3(source, expected):
    program = parse_program(dedent(source))
    for vc in generate_vcs(program):
        dpll = check_propositional_vc(vc, program)
        smt = check_z3_vc(vc, program)
        assert dpll is not None
        assert dpll.status is smt.status is expected
        if expected is VCStatus.INVALID:
            for result in (dpll, smt):
                assert result.counterexample == {"flag": "True"}
                assert evaluate(vc.formula, {"flag": True}) is False


@pytest.mark.parametrize("seed", [0, 7, 42])
def test_generated_boolean_formulas_agree_with_z3(seed):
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
        CompareOp.EQ: lambda left, right: left == right,
        CompareOp.NE: z3.Xor,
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
        formula = Compare(op, left, right) if isinstance(op, CompareOp) else LogicExpr(op, left, right)
        return formula, operators[op](z3_left, z3_right)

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
