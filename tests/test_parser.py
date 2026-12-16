from textwrap import dedent
import unittest

from verifier.nodes import (
    ArithmeticOp,
    Assign,
    BinaryExpr,
    BoolConst,
    Compare,
    CompareOp,
    If,
    IntConst,
    LogicExpr,
    LogicOp,
    Not,
    Parameter,
    Program,
    Return,
    Sequence,
    Type,
    Variable,
    While,
)
from verifier.parser import ParseError, parse_formula, parse_program


# python3 -m unittest discover -s tests -v
class ParserTests(unittest.TestCase):
    def test_architect_example(self):
        source = dedent("""\
            @requires("x == 7")
            @ensures("result == 10")
            def calculate(x: int) -> int:
                y = x + 3

                if y > 5:
                    y = y * 2
                else:
                    y = y - 1

                return y
            """)
        x = Variable("x")
        y = Variable("y")
        self.assertEqual(
            parse_program(source),
            Program(
                name="calculate",
                parameters=[Parameter("x", Type.INT)],
                variables={"y": Type.INT},
                requires=Compare(CompareOp.EQ, x, IntConst(7)),
                ensures=Compare(CompareOp.EQ, Variable("result"), IntConst(10)),
                body=Sequence([
                    Assign("y", BinaryExpr(ArithmeticOp.ADD, x, IntConst(3))),
                    If(
                        Compare(CompareOp.GT, y, IntConst(5)),
                        Assign("y", BinaryExpr(ArithmeticOp.MUL, y, IntConst(2))),
                        Assign("y", BinaryExpr(ArithmeticOp.SUB, y, IntConst(1))),
                    ),
                    Return(y),
                ]),
                return_type=Type.INT,
            ),
        )

    def test_while_with_invariant(self):
        program = parse_program(dedent("""\
            @requires("x == 7")
            @ensures("result == 10")
            def calculate(x: int) -> int:
                y = x
                while y < 10:
                    invariant(7 <= y and y <= 10)
                    y = y + 1
                return y
            """))
        y = Variable("y")
        self.assertEqual(program.body, Sequence([
            Assign("y", Variable("x")),
            While(
                condition=Compare(CompareOp.LT, y, IntConst(10)),
                invariant=LogicExpr(
                    LogicOp.AND,
                    Compare(CompareOp.LE, IntConst(7), y),
                    Compare(CompareOp.LE, y, IntConst(10)),
                ),
                body=Sequence([Assign("y", BinaryExpr(ArithmeticOp.ADD, y, IntConst(1)))]),
            ),
            Return(y),
        ]))

    def test_nested_while_with_invariants(self):
        program = parse_program(dedent("""\
            @requires("True")
            @ensures("True")
            def f(x: int) -> int:
                while x > 0:
                    invariant(x >= 0)
                    while x > 1:
                        invariant(x >= 1)
                        x = x - 1
                    x = x - 1
                return x
            """))
        outer = program.body.statements[0]
        inner = outer.body.statements[0]
        self.assertIsInstance(inner, While)
        self.assertEqual(inner.invariant, parse_formula("x >= 1"))

    def test_formula_precedence_and_constants(self):
        self.assertEqual(
            parse_formula("  x + 3 * y > -5 or not False and 1  "),
            LogicExpr(
                LogicOp.OR,
                Compare(
                    CompareOp.GT,
                    BinaryExpr(
                        ArithmeticOp.ADD,
                        Variable("x"),
                        BinaryExpr(ArithmeticOp.MUL, IntConst(3), Variable("y")),
                    ),
                    IntConst(-5),
                ),
                LogicExpr(LogicOp.AND, Not(BoolConst(False)), BoolConst(True)),
            ),
        )

    def test_chained_comparisons(self):
        self.assertEqual(
            parse_formula("0 <= x < 10"),
            LogicExpr(
                LogicOp.AND,
                Compare(CompareOp.LE, IntConst(0), Variable("x")),
                Compare(CompareOp.LT, Variable("x"), IntConst(10)),
            ),
        )

    def test_nested_blocks_and_missing_else(self):
        program = parse_program(dedent("""\
            @ensures("result != 0")
            @requires("True")
            def f(x: int) -> int:
                if x >= 0:
                    y = x + 1
                    if y == 3:
                        x = y
                elif x < -5:
                    pass
                return x
            """))
        self.assertEqual(program.variables, {"y": Type.INT})
        branch = program.body.statements[0]
        self.assertIsInstance(branch.then_branch, Sequence)
        self.assertEqual(branch.then_branch.statements[1].else_branch, Sequence([]))
        self.assertIsInstance(branch.else_branch, If)
        self.assertEqual(branch.else_branch.then_branch, Sequence([]))
        self.assertEqual(branch.else_branch.else_branch, Sequence([]))

    def test_local_type_inference(self):
        program = parse_program(dedent("""\
            @requires("True")
            @ensures("result > 0")
            def f(a: real, b: int) -> real:
                c = a + b
                d = b
                e: real = 1
                b = d
                return c + e
            """))
        self.assertEqual(program.variables, {"c": Type.REAL, "d": Type.INT, "e": Type.REAL})
        self.assertEqual(program.return_type, Type.REAL)

    def test_rejects_invalid_programs(self):
        header = '@requires("True")\n@ensures("True")\n'
        signature = "def f(x: int) -> int:\n"
        cases = {
            "missing invariant": (header + signature + "    while x > 0:\n        x = x - 1", "Первой командой"),
            "late invariant": (header + signature + "    while x > 0:\n        pass\n        invariant(True)", "Первой командой"),
            "invariant arity": (header + signature + "    while x > 0:\n        invariant(True, False)", "одну формулу"),
            "invariant string": (header + signature + '    while x > 0:\n        invariant("True")', "Ожидается сравнение"),
            "while else": (header + signature + "    while x > 0:\n        invariant(True)\n    else:\n        pass", "Ветка else"),
            "import": ("import os\n" + header + signature + "    return x", "def"),
            "call": (header + signature + "    return f(x)", "арифметическое"),
            "division": (header + signature + "    return x / 2", "арифметическое"),
            "no value": (header + signature + "    return", "Return"),
            "multiple targets": (header + signature + "    x = y = 1", "Assign"),
            "untyped signature": (header + "def f(x):\n    return x", "Укажите тип"),
            "missing contract": ('@requires("True")\n' + signature + "    return x", "@ensures"),
            "duplicate contract": ('@requires("True")\n' + header + signature + "    return x", "Повторный"),
            "invalid decorator": ("@other()\n" + header + signature + "    return x", "@other"),
            "second function": ((header + signature + "    return x\n") * 2, "ровно одна"),
        }
        for name, (source, message) in cases.items():
            with self.subTest(name=name), self.assertRaisesRegex(ParseError, message):
                parse_program(source)

    def test_reports_formula_error_at_the_decorator(self):
        for expression in ("x >", "x is 5", "f(x)"):
            source = f'@requires("True")\n@ensures("{expression}")\ndef f(x: int) -> int:\n    return x'
            with self.subTest(expression=expression), self.assertRaises(ParseError) as error:
                parse_program(source, filename="example.py")
            self.assertEqual(error.exception.filename, "example.py")
            self.assertEqual(error.exception.lineno, 2)
            self.assertIn("@ensures", error.exception.msg)

    def test_reports_python_syntax_error(self):
        with self.assertRaises(ParseError) as error:
            parse_program("def f(\n", filename="broken.py")
        self.assertEqual(error.exception.filename, "broken.py")
        self.assertEqual(error.exception.lineno, 1)
