from copy import deepcopy
from textwrap import dedent
import unittest

from verifier.nodes import (
    ArithmeticOp,
    Assign,
    BinaryExpr,
    BoolConst,
    Compare,
    CompareOp,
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
from verifier.parser import parse_program
from verifier.wp import calculate_wp, substitute_expr, substitute_formula


class SubstitutionTests(unittest.TestCase):
    def test_substitutes_all_occurrences_of_variable(self):
        x = Variable("x")
        formula = Compare(CompareOp.LE, x, x)
        self.assertEqual(
            substitute_formula(formula, "x", IntConst(3)),
            Compare(CompareOp.LE, IntConst(3), IntConst(3)),
        )

    def test_substitutes_inside_nested_arithmetic(self):
        expression = BinaryExpr(
            ArithmeticOp.MUL,
            BinaryExpr(ArithmeticOp.ADD, Variable("x"), IntConst(2)),
            BinaryExpr(ArithmeticOp.SUB, Variable("xx"), Variable("x")),
        )
        self.assertEqual(
            substitute_expr(expression, "x", IntConst(4)),
            BinaryExpr(
                ArithmeticOp.MUL,
                BinaryExpr(ArithmeticOp.ADD, IntConst(4), IntConst(2)),
                BinaryExpr(ArithmeticOp.SUB, Variable("xx"), IntConst(4)),
            ),
        )

    def test_substitutes_inside_logic_and_negation(self):
        x = Variable("x")
        formula = LogicExpr(
            LogicOp.IMPLIES,
            Not(Compare(CompareOp.EQ, x, IntConst(0))),
            LogicExpr(LogicOp.OR, BoolConst(False), Compare(CompareOp.GT, x, IntConst(1))),
        )
        self.assertEqual(
            substitute_formula(formula, "x", Variable("y")),
            LogicExpr(
                LogicOp.IMPLIES,
                Not(Compare(CompareOp.EQ, Variable("y"), IntConst(0))),
                LogicExpr(
                    LogicOp.OR,
                    BoolConst(False),
                    Compare(CompareOp.GT, Variable("y"), IntConst(1)),
                ),
            ),
        )

    def test_absent_variable_leaves_formula_unchanged(self):
        formula = Compare(CompareOp.EQ, Variable("xx"), IntConst(5))
        self.assertEqual(substitute_formula(formula, "x", IntConst(1)), formula)

    def test_rejects_unknown_nodes_during_substitution(self):
        with self.assertRaisesRegex(TypeError, "Expr"):
            substitute_expr(Expr(), "x", IntConst(1))
        with self.assertRaisesRegex(TypeError, "Formula"):
            substitute_formula(Not(Formula()), "x", IntConst(1))


class WeakestPreconditionTests(unittest.TestCase):
    def test_assignment(self):
        postcondition = Compare(CompareOp.EQ, Variable("x"), IntConst(5))
        self.assertEqual(
            calculate_wp(Assign("x", IntConst(3)), postcondition),
            Compare(CompareOp.EQ, IntConst(3), IntConst(5)),
        )

    def test_self_referential_assignment(self):
        x = Variable("x")
        increment = BinaryExpr(ArithmeticOp.ADD, x, IntConst(1))
        postcondition = Compare(CompareOp.EQ, x, IntConst(5))
        self.assertEqual(
            calculate_wp(Assign("x", increment), postcondition),
            Compare(CompareOp.EQ, increment, IntConst(5)),
        )

    def test_sequence_processes_assignments_in_reverse_order(self):
        statement = Sequence([
            Assign("x", IntConst(1)),
            Assign("y", BinaryExpr(ArithmeticOp.ADD, Variable("x"), IntConst(2))),
            Assign("x", IntConst(3)),
        ])
        postcondition = Compare(CompareOp.EQ, Variable("y"), Variable("x"))
        self.assertEqual(
            calculate_wp(statement, postcondition),
            Compare(
                CompareOp.EQ,
                BinaryExpr(ArithmeticOp.ADD, IntConst(1), IntConst(2)),
                IntConst(3),
            ),
        )

    def test_empty_sequence_returns_original_postcondition(self):
        postcondition = Compare(CompareOp.EQ, Variable("x"), IntConst(5))
        self.assertIs(calculate_wp(Sequence([]), postcondition), postcondition)

    def test_if_with_both_branches(self):
        x = Variable("x")
        condition = Compare(CompareOp.GT, x, IntConst(0))
        statement = If(condition, Assign("x", IntConst(1)), Assign("x", IntConst(2)))
        postcondition = Compare(CompareOp.EQ, x, IntConst(5))
        self.assertEqual(
            calculate_wp(statement, postcondition),
            LogicExpr(
                LogicOp.AND,
                LogicExpr(
                    LogicOp.IMPLIES, condition, Compare(CompareOp.EQ, IntConst(1), IntConst(5))
                ),
                LogicExpr(
                    LogicOp.IMPLIES, Not(condition), Compare(CompareOp.EQ, IntConst(2), IntConst(5))
                ),
            ),
        )

    def test_if_without_else(self):
        x = Variable("x")
        condition = Compare(CompareOp.GT, x, IntConst(0))
        statement = If(condition, Assign("x", IntConst(1)), Sequence([]))
        postcondition = Compare(CompareOp.EQ, x, IntConst(5))
        then_wp = Compare(CompareOp.EQ, IntConst(1), IntConst(5))
        self.assertEqual(
            calculate_wp(statement, postcondition),
            LogicExpr(
                LogicOp.AND,
                LogicExpr(LogicOp.IMPLIES, condition, then_wp),
                LogicExpr(LogicOp.IMPLIES, Not(condition), postcondition),
            ),
        )

    def test_nested_if(self):
        x = Variable("x")
        outer_condition = Compare(CompareOp.GE, x, IntConst(0))
        inner_condition = Compare(CompareOp.EQ, x, IntConst(0))
        inner = If(inner_condition, Assign("x", IntConst(1)), Sequence([]))
        outer = If(outer_condition, inner, Assign("x", IntConst(2)))
        postcondition = Compare(CompareOp.LT, x, IntConst(10))
        inner_wp = LogicExpr(
            LogicOp.AND,
            LogicExpr(
                LogicOp.IMPLIES, inner_condition, Compare(CompareOp.LT, IntConst(1), IntConst(10))
            ),
            LogicExpr(LogicOp.IMPLIES, Not(inner_condition), postcondition),
        )
        outer_else_wp = Compare(CompareOp.LT, IntConst(2), IntConst(10))
        self.assertEqual(
            calculate_wp(outer, postcondition),
            LogicExpr(
                LogicOp.AND,
                LogicExpr(LogicOp.IMPLIES, outer_condition, inner_wp),
                LogicExpr(LogicOp.IMPLIES, Not(outer_condition), outer_else_wp),
            ),
        )

    def test_return_substitutes_result(self):
        postcondition = Compare(CompareOp.EQ, Variable("result"), Variable("result_value"))
        self.assertEqual(
            calculate_wp(Return(Variable("x")), postcondition),
            Compare(CompareOp.EQ, Variable("x"), Variable("result_value")),
        )

    def test_early_return_uses_original_function_postcondition(self):
        program = parse_program(dedent("""\
            @requires("True")
            @ensures("result == 5")
            def f(x: int) -> int:
                if x > 0:
                    x = x - 1
                    return x
                x = x + 1
                return x
            """))
        x = Variable("x")
        condition = Compare(CompareOp.GT, x, IntConst(0))
        then_wp = Compare(
            CompareOp.EQ, BinaryExpr(ArithmeticOp.SUB, x, IntConst(1)), IntConst(5)
        )
        else_wp = Compare(
            CompareOp.EQ, BinaryExpr(ArithmeticOp.ADD, x, IntConst(1)), IntConst(5)
        )
        self.assertEqual(
            calculate_wp(program.body, program.ensures),
            LogicExpr(
                LogicOp.AND,
                LogicExpr(LogicOp.IMPLIES, condition, then_wp),
                LogicExpr(LogicOp.IMPLIES, Not(condition), else_wp),
            ),
        )

    def test_while_returns_invariant(self):
        x = Variable("x")
        invariant = Compare(CompareOp.GE, x, IntConst(0))
        loop = While(
            Compare(CompareOp.GT, x, IntConst(0)),
            invariant,
            Sequence([Assign("x", BinaryExpr(ArithmeticOp.SUB, x, IntConst(1)))]),
        )
        self.assertIs(calculate_wp(loop, BoolConst(False)), invariant)

    def test_while_skips_bodies_of_nested_loops(self):
        # Обход любой из последовательностей привёл бы к TypeError.
        inner = While(BoolConst(True), BoolConst(False), Sequence([Statement()]))
        outer = While(BoolConst(False), BoolConst(True), Sequence([inner, Statement()]))
        self.assertIs(calculate_wp(outer, BoolConst(False)), outer.invariant)
        self.assertIs(calculate_wp(inner, BoolConst(True)), inner.invariant)

    def test_calculation_does_not_mutate_input_asts(self):
        x = Variable("x")
        increment = BinaryExpr(ArithmeticOp.ADD, x, IntConst(1))
        statement = Sequence([
            Assign("x", increment),
            If(Compare(CompareOp.GT, x, IntConst(0)), Return(x), Return(IntConst(0))),
        ])
        postcondition = Not(Compare(CompareOp.EQ, Variable("result"), IntConst(5)))
        original_statement = deepcopy(statement)
        original_postcondition = deepcopy(postcondition)

        calculate_wp(statement, postcondition)

        self.assertEqual(statement, original_statement)
        self.assertEqual(postcondition, original_postcondition)

    def test_rejects_unknown_statement(self):
        with self.assertRaisesRegex(TypeError, "Statement"):
            calculate_wp(Sequence([Statement()]), BoolConst(True))

    def test_wp_of_parsed_example_program(self):
        program = parse_program(dedent("""\
            @requires("x == 7")
            @ensures("result == 10")
            def calculate(x: int) -> int:
                y = x + 3

                if y > 5:
                    y = y * 2
                else:
                    y = y - 1

                return y
            """))
        initial_y = BinaryExpr(ArithmeticOp.ADD, Variable("x"), IntConst(3))
        condition = Compare(CompareOp.GT, initial_y, IntConst(5))
        then_wp = Compare(
            CompareOp.EQ, BinaryExpr(ArithmeticOp.MUL, initial_y, IntConst(2)), IntConst(10)
        )
        else_wp = Compare(
            CompareOp.EQ, BinaryExpr(ArithmeticOp.SUB, initial_y, IntConst(1)), IntConst(10)
        )
        self.assertEqual(
            calculate_wp(program.body, program.ensures),
            LogicExpr(
                LogicOp.AND,
                LogicExpr(LogicOp.IMPLIES, condition, then_wp),
                LogicExpr(LogicOp.IMPLIES, Not(condition), else_wp),
            ),
        )
