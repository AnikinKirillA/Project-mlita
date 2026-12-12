from textwrap import dedent
import unittest

from verifier.nodes import (
    ArithmeticOp,
    BinaryExpr,
    Compare,
    CompareOp,
    IntConst,
    LogicExpr,
    LogicOp,
    Not,
    Variable,
)
from verifier.parser import parse_program
from verifier.vc_generator import generate_vcs


def var(name):
    return Variable(name)


def num(value):
    return IntConst(value)


def cmp(op, left, right):
    return Compare(op, left, right)


def add(left, right):
    return BinaryExpr(ArithmeticOp.ADD, left, right)


def and_(left, right):
    return LogicExpr(LogicOp.AND, left, right)


def implies(left, right):
    return LogicExpr(LogicOp.IMPLIES, left, right)


def not_(formula):
    return Not(formula)


def parse(source):
    return parse_program(dedent(source))


class VCGeneratorTests(unittest.TestCase):
    """Проверки генерации VC для простых, последовательных и вложенных циклов."""

    def assert_vc_kinds(self, vcs, expected):
        self.assertEqual([vc.kind.value for vc in vcs], expected)

    def test_simple_while(self):
        program = parse("""\
            @requires("x >= 0")
            @ensures("result >= 5")
            def f(x: int) -> int:
                y = x
                while y < 5:
                    invariant(y >= 0)
                    y = y + 1
                return y
        """)

        vcs = generate_vcs(program)
        x, y = var("x"), var("y")
        invariant = cmp(CompareOp.GE, y, num(0))
        condition = cmp(CompareOp.LT, y, num(5))

        self.assert_vc_kinds(vcs, [
            "main", "loop_initialization", "loop_preservation", "loop_exit",
        ])
        self.assertEqual(vcs[0].name, "main")
        self.assertEqual(vcs[0].formula, implies(
            cmp(CompareOp.GE, x, num(0)),
            cmp(CompareOp.GE, x, num(0)),
        ))
        self.assertEqual(vcs[1].formula, implies(
            cmp(CompareOp.GE, x, num(0)),
            cmp(CompareOp.GE, x, num(0)),
        ))
        self.assertEqual(vcs[2].formula, implies(
            and_(invariant, condition),
            cmp(CompareOp.GE, add(y, num(1)), num(0)),
        ))
        self.assertEqual(vcs[3].formula, implies(
            and_(invariant, not_(condition)),
            cmp(CompareOp.GE, y, num(5)),
        ))

    def test_if_inside_while(self):
        program = parse("""\
            @requires("x >= 0")
            @ensures("result >= 0")
            def f(x: int) -> int:
                y = x
                while y < 10:
                    invariant(y >= 0)
                    if y < 5:
                        y = y + 1
                    else:
                        y = y + 2
                return y
        """)

        vcs = generate_vcs(program)
        y = var("y")
        invariant = cmp(CompareOp.GE, y, num(0))
        loop_condition = cmp(CompareOp.LT, y, num(10))
        branch_condition = cmp(CompareOp.LT, y, num(5))

        expected_body_wp = and_(
            implies(branch_condition, cmp(CompareOp.GE, add(y, num(1)), num(0))),
            implies(not_(branch_condition), cmp(CompareOp.GE, add(y, num(2)), num(0))),
        )
        self.assertEqual(len(vcs), 4)
        self.assertEqual(vcs[2].formula, implies(
            and_(invariant, loop_condition),
            expected_body_wp,
        ))
        self.assertEqual(vcs[3].formula, implies(
            and_(invariant, not_(loop_condition)),
            cmp(CompareOp.GE, y, num(0)),
        ))

    def test_two_sequential_loops(self):
        program = parse("""\
            @requires("x >= 0")
            @ensures("result >= 10")
            def f(x: int) -> int:
                y = x
                while y < 5:
                    invariant(y >= 0)
                    y = y + 1
                while y < 10:
                    invariant(y >= 0)
                    y = y + 1
                return y
        """)

        vcs = generate_vcs(program)
        y = var("y")
        invariant = cmp(CompareOp.GE, y, num(0))

        self.assertEqual(len(vcs), 7)
        self.assertEqual(
            [vc.name for vc in vcs],
            [
                "main",
                "loop_1_initialization", "loop_1_preservation", "loop_1_exit",
                "loop_2_initialization", "loop_2_preservation", "loop_2_exit",
            ],
        )
        first_exit_context = and_(
            invariant,
            not_(cmp(CompareOp.LT, y, num(5))),
        )
        self.assertEqual(vcs[4].formula, implies(first_exit_context, invariant))
        self.assertEqual(vcs[5].formula, implies(
            and_(invariant, cmp(CompareOp.LT, y, num(10))),
            cmp(CompareOp.GE, add(y, num(1)), num(0)),
        ))
        self.assertEqual(vcs[6].formula, implies(
            and_(invariant, not_(cmp(CompareOp.LT, y, num(10)))),
            cmp(CompareOp.GE, y, num(10)),
        ))

    def test_nested_loops(self):
        program = parse("""\
            @requires("x >= 0")
            @ensures("result >= 0")
            def f(x: int) -> int:
                y = x
                while y < 10:
                    invariant(y >= 0)
                    while y < 5:
                        invariant(y >= 0)
                        y = y + 1
                    y = y + 1
                return y
        """)

        vcs = generate_vcs(program)
        y = var("y")
        invariant = cmp(CompareOp.GE, y, num(0))
        inner_exit = implies(
            and_(invariant, not_(cmp(CompareOp.LT, y, num(5)))),
            cmp(CompareOp.GE, add(y, num(1)), num(0)),
        )

        self.assertEqual(len(vcs), 7)
        self.assertEqual(vcs[2].formula, implies(
            and_(invariant, cmp(CompareOp.LT, y, num(10))),
            inner_exit,
        ))
        self.assertEqual(vcs[4].formula, implies(
            and_(invariant, cmp(CompareOp.LT, y, num(10))),
            invariant,
        ))
        self.assertEqual(vcs[5].formula, implies(
            and_(invariant, cmp(CompareOp.LT, y, num(5))),
            cmp(CompareOp.GE, add(y, num(1)), num(0)),
        ))
        self.assertEqual(vcs[6].formula, inner_exit)

    def test_commands_before_and_after_loop(self):
        program = parse("""\
            @requires("x >= 0")
            @ensures("result >= 12")
            def f(x: int) -> int:
                y = x + 2
                while y < 10:
                    invariant(y >= 2)
                    y = y + 1
                z = y + 2
                return z
        """)

        vcs = generate_vcs(program)
        x, y = var("x"), var("y")

        self.assertEqual(len(vcs), 4)
        self.assertEqual(vcs[1].formula, implies(
            cmp(CompareOp.GE, x, num(0)),
            cmp(CompareOp.GE, add(x, num(2)), num(2)),
        ))
        self.assertEqual(vcs[2].formula, implies(
            and_(
                cmp(CompareOp.GE, y, num(2)),
                cmp(CompareOp.LT, y, num(10)),
            ),
            cmp(CompareOp.GE, add(y, num(1)), num(2)),
        ))
        self.assertEqual(vcs[3].formula, implies(
            and_(
                cmp(CompareOp.GE, y, num(2)),
                not_(cmp(CompareOp.LT, y, num(10))),
            ),
            cmp(CompareOp.GE, add(y, num(2)), num(12)),
        ))

    def test_loop_inside_if_branch(self):
        program = parse("""\
            @requires("x >= 0")
            @ensures("result >= 0")
            def f(x: int) -> int:
                y = x
                if y < 5:
                    while y < 10:
                        invariant(y >= 0)
                        y = y + 1
                else:
                    y = y + 1
                return y
        """)

        vcs = generate_vcs(program)
        x, y = var("x"), var("y")
        if_condition_x = cmp(CompareOp.LT, x, num(5))
        if_condition_y = cmp(CompareOp.LT, y, num(5))
        invariant_x = cmp(CompareOp.GE, x, num(0))
        invariant_y = cmp(CompareOp.GE, y, num(0))
        loop_condition_x = cmp(CompareOp.LT, x, num(10))
        loop_condition_y = cmp(CompareOp.LT, y, num(10))

        expected_main = implies(
            cmp(CompareOp.GE, x, num(0)),
            and_(
                implies(
                    if_condition_x,
                    implies(
                        and_(invariant_x, not_(loop_condition_x)),
                        cmp(CompareOp.GE, x, num(0)),
                    ),
                ),
                implies(
                    not_(if_condition_x),
                    cmp(CompareOp.GE, add(x, num(1)), num(0)),
                ),
            ),
        )

        self.assertEqual(len(vcs), 4)
        self.assertEqual(vcs[0].formula, expected_main)
        self.assertEqual(vcs[1].formula, implies(
            cmp(CompareOp.GE, x, num(0)),
            implies(if_condition_x, invariant_x),
        ))
        self.assertEqual(vcs[2].formula, implies(
            and_(invariant_y, loop_condition_y),
            cmp(CompareOp.GE, add(y, num(1)), num(0)),
        ))
        self.assertEqual(vcs[3].formula, implies(
            and_(invariant_y, not_(loop_condition_y)),
            invariant_y,
        ))


if __name__ == "__main__":
    unittest.main()
