from itertools import product
import unittest

from verifier.nodes import (
    BoolConst, Compare, CompareOp, IntConst, LogicExpr, LogicOp, Not,
    Parameter, Program, Sequence, Type, Variable, VCKind, VCStatus,
    VerificationCondition,
)
from verifier.propositional_solver import check_propositional_vc


class PropositionalSolverTests(unittest.TestCase):
    def setUp(self):
        self.program = Program('f', [Parameter('a', Type.BOOL)],
                               {'b': Type.BOOL, 'x': Type.INT},
                               BoolConst(True), BoolConst(True), Sequence([]), Type.BOOL)

    def check(self, formula):
        vc = VerificationCondition('check', VCKind.LOOP_EXIT, formula)
        result = check_propositional_vc(vc, self.program)
        if result is not None:
            self.assertEqual((result.name, result.kind), (vc.name, vc.kind))
        return result

    def test_constants(self):
        self.assertEqual(self.check(BoolConst(True)).status, VCStatus.VALID)
        result = self.check(BoolConst(False))
        self.assertEqual(result.status, VCStatus.INVALID)
        self.assertEqual(result.counterexample, {})

    def test_result_type(self):
        self.assertEqual(self.check(Variable('result')).counterexample, {'result': 'False'})
        self.program.return_type = Type.INT
        self.assertIsNone(self.check(Variable('result')))

    def test_unsupported(self):
        for node in (Variable('x'), Variable('missing'),
                     Compare(CompareOp.LT, Variable('x'), IntConst(10))):
            self.assertIsNone(self.check(LogicExpr(LogicOp.OR, BoolConst(True), node)))

    def test_against_truth_table(self):
        a, b = Variable('a'), Variable('b')
        models = [dict(zip(('a', 'b'), values)) for values in product((False, True), repeat=2)]

        def evaluate(node, model):
            if isinstance(node, Variable):
                return model[node.name]
            if isinstance(node, BoolConst):
                return node.value
            if isinstance(node, Not):
                return not evaluate(node.operand, model)
            left, right = evaluate(node.left, model), evaluate(node.right, model)
            return {LogicOp.AND: left and right, LogicOp.OR: left or right,
                    LogicOp.IMPLIES: not left or right}[node.op]

        atoms = [a, b, Not(a), Not(b), BoolConst(True), BoolConst(False)]
        inner = [LogicExpr(op, left, right) for op, left, right in product(LogicOp, atoms, atoms)]
        for op, left, right in product(LogicOp, inner, atoms):
            formula = LogicExpr(op, left, Not(right))
            result = self.check(formula)
            if all(evaluate(formula, model) for model in models):
                self.assertEqual(result.status, VCStatus.VALID)
                self.assertIsNone(result.counterexample)
            else:
                self.assertEqual(result.status, VCStatus.INVALID)
                self.assertLessEqual(result.counterexample.keys(), {'a', 'b'})
                model = {k: v == 'True' for k, v in result.counterexample.items()}
                self.assertFalse(evaluate(formula, model))

    def test_unsatisfiable_without_initial_units(self):
        a, b = Variable('a'), Variable('b')
        clauses = [LogicExpr(LogicOp.OR, left, right)
                   for left, right in product((a, Not(a)), (b, Not(b)))]
        conjunction = clauses[0]
        for clause in clauses[1:]:
            conjunction = LogicExpr(LogicOp.AND, conjunction, clause)
        self.assertEqual(self.check(Not(conjunction)).status, VCStatus.VALID)
