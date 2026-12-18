"""Преобразование подмножества синтаксиса Python в AST верификатора."""

import ast
from functools import reduce
from typing import Literal, overload

from .nodes import (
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
    Parameter,
    Program,
    Return,
    Sequence,
    SourceLocation,
    Statement,
    Type,
    Variable,
    While,
)


_ARITHMETIC = {ast.Add: ArithmeticOp.ADD, ast.Sub: ArithmeticOp.SUB, ast.Mult: ArithmeticOp.MUL}
_COMPARISONS = {
    ast.Eq: CompareOp.EQ,
    ast.NotEq: CompareOp.NE,
    ast.Lt: CompareOp.LT,
    ast.LtE: CompareOp.LE,
    ast.Gt: CompareOp.GT,
    ast.GtE: CompareOp.GE,
}
_LOGIC = {ast.And: LogicOp.AND, ast.Or: LogicOp.OR}


class ParseError(SyntaxError):
    """Некорректный ввод или конструкция вне поддерживаемого языка."""


def parse_program(source: str, *, filename: str = "<input>") -> Program:
    """Разобрать исходный текст одной функции с двумя контрактами."""
    return _Parser(source, filename).program()


def parse_formula(source: str, *, filename: str = "<formula>") -> Formula:
    """Разобрать формулу в том же синтаксисе, что и контракты."""
    parser = _Parser(source.strip(), filename)
    return parser.formula(parser.syntax(mode="eval").body)


class _Parser:
    def __init__(self, source: str, filename: str):
        self.source = source
        self.lines = source.splitlines(keepends=True)
        self.filename = filename
        self.parameter_types: dict[str, Type] = {}
        self.variables: dict[str, Type] = {}
        self.return_type: Type

    def source_location(self, node: ast.AST) -> SourceLocation:
        line = getattr(node, "lineno", 1)
        source_line = self.lines[line - 1] if line <= len(self.lines) else ""
        byte_offset = getattr(node, "col_offset", 0)
        column = len(source_line.encode("utf-8")[:byte_offset].decode("utf-8")) + 1
        return SourceLocation(self.filename, line, column, source_line)

    def error(self, node: ast.AST, message: str) -> ParseError:
        location = self.source_location(node)
        return ParseError(
            message,
            (location.filename, location.line, location.column, location.source_line),
        )

    @overload
    def syntax(self, *, mode: Literal["exec"]) -> ast.Module: ...

    @overload
    def syntax(self, *, mode: Literal["eval"]) -> ast.Expression: ...

    def syntax(self, *, mode: Literal["exec", "eval"]) -> ast.Module | ast.Expression:
        try:
            return ast.parse(self.source, filename=self.filename, mode=mode)
        except SyntaxError as exc:
            raise ParseError(*exc.args) from exc

    def program(self) -> Program:
        module = self.syntax(mode="exec")
        if not module.body:
            raise self.error(module, "Ожидается одна функция")
        function = module.body[0]
        if not isinstance(function, ast.FunctionDef):
            raise self.error(function, "Ожидается объявление функции def")
        if len(module.body) != 1:
            raise self.error(module.body[1], "На вход подаётся ровно одна функция")

        parameters = self.parameters(function)
        self.return_type = self.annotation_type(function.returns, function)
        body = Sequence([self.statement(stmt) for stmt in function.body])
        contracts = self.contracts(function)
        return Program(
            name=function.name,
            parameters=parameters,
            variables=self.variables,
            requires=contracts["requires"],
            ensures=contracts["ensures"],
            body=body,
            return_type=self.return_type,
            location=self.source_location(function),
        )

    def parameters(self, function: ast.FunctionDef) -> list[Parameter]:
        args = function.args
        if args.defaults or args.kwonlyargs or args.vararg or args.kwarg:
            raise self.error(function, "Поддерживаются только обязательные позиционные параметры")
        if getattr(function, "type_params", ()):
            raise self.error(function, "Параметры типов не поддерживаются")
        parameters = []
        for arg in [*args.posonlyargs, *args.args]:
            if arg.arg == "result":
                raise self.error(arg, "Имя result зарезервировано для постусловия")
            if arg.arg in self.parameter_types:
                raise self.error(arg, f"Повторный параметр {arg.arg}")
            parameter_type = self.annotation_type(arg.annotation, arg)
            parameters.append(Parameter(arg.arg, parameter_type))
            self.parameter_types[arg.arg] = parameter_type
        return parameters

    def annotation_type(self, annotation: ast.expr | None, owner: ast.AST) -> Type:
        if isinstance(annotation, ast.Name):
            try:
                return Type(annotation.id)
            except ValueError:
                pass
        raise self.error(annotation or owner, "Укажите тип int, bool или real")

    def contracts(self, function: ast.FunctionDef) -> dict[str, Formula]:
        contracts: dict[str, Formula] = {}
        for decorator in function.decorator_list:
            if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Name):
                raise self.error(decorator, "Ожидается @requires(\"...\") или @ensures(\"...\")")
            name = decorator.func.id
            if name not in ("requires", "ensures"):
                raise self.error(decorator, f"Неизвестный декоратор @{name}")
            if name in contracts:
                raise self.error(decorator, f"Повторный декоратор @{name}")
            if len(decorator.args) != 1 or decorator.keywords:
                raise self.error(decorator, f"@{name} ожидает одну строку с формулой")
            argument = decorator.args[0]
            if not isinstance(argument, ast.Constant) or not isinstance(argument.value, str):
                raise self.error(argument, f"@{name} ожидает строку с формулой")
            try:
                parser = _Parser(argument.value.strip(), self.filename)
                parser.parameter_types = self.parameter_types | self.variables
                if name == "ensures":
                    parser.parameter_types["result"] = self.return_type
                contracts[name] = parser.condition(parser.syntax(mode="eval").body)
            except ParseError as exc:
                raise self.error(argument, f"Ошибка в @{name}: {exc.msg}") from exc
        for name in ("requires", "ensures"):
            if name not in contracts:
                raise self.error(function, f"Отсутствует обязательный декоратор @{name}")
        return contracts

    def statement(self, node: ast.stmt) -> Statement:
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            return self.assignment(node.targets[0], node.value)
        if isinstance(node, ast.AnnAssign) and node.value is not None:
            return self.assignment(node.target, node.value, node.annotation)
        if isinstance(node, ast.If):
            return If(self.condition(node.test), self.block(node.body), self.block(node.orelse))
        if isinstance(node, ast.While):
            return self.while_statement(node)
        if isinstance(node, ast.Return) and node.value is not None:
            expression = self.expression(node.value)
            actual_type = self.infer_type(expression, node.value)
            self.check_value_type(node.value, actual_type, self.return_type, "return")
            return Return(expression)
        if isinstance(node, ast.Pass):
            return Sequence([])
        raise self.error(node, f"Неподдерживаемая команда: {type(node).__name__}")

    def while_statement(self, node: ast.While) -> While:
        if node.orelse:
            raise self.error(node.orelse[0], "Ветка else у цикла while не поддерживается")

        marker, *statements = node.body
        match marker:
            case ast.Expr(value=ast.Call(func=ast.Name(id="invariant")) as call):
                if len(call.args) != 1 or call.keywords:
                    raise self.error(call, "invariant(...) ожидает одну формулу")
            case _:
                raise self.error(marker, "Первой командой в теле while должен быть invariant(...)")

        return While(
            condition=self.condition(node.test),
            invariant=self.condition(call.args[0]),
            body=Sequence([self.statement(stmt) for stmt in statements]),
            location=self.source_location(node),
        )

    def block(self, statements: list[ast.stmt]) -> Statement:
        if len(statements) == 1:
            return self.statement(statements[0])
        return Sequence([self.statement(stmt) for stmt in statements])

    def assignment(
        self, target: ast.expr, value: ast.expr, annotation: ast.expr | None = None
    ) -> Assign:
        if not isinstance(target, ast.Name):
            raise self.error(target, "Присваивание допускается только простой переменной")
        name = target.id
        if name == "result":
            raise self.error(target, "Имя result зарезервировано для постусловия")
        expression = self.expression(value)
        actual_type = self.infer_type(expression, value)
        known_type = self.parameter_types.get(name) or self.variables.get(name)
        declared_type = self.annotation_type(annotation, target) if annotation else known_type
        if declared_type is None:
            declared_type = actual_type
        if known_type is not None and declared_type != known_type:
            raise self.error(target, f"Повторное объявление {name} с другим типом")
        self.check_value_type(value, actual_type, declared_type, f"Переменная {name}")
        if name not in self.parameter_types:
            self.variables[name] = declared_type
        return Assign(name, expression)

    def check_value_type(self, node: ast.expr, actual: Type, expected: Type, context: str) -> None:
        if actual == expected or (actual == Type.INT and expected == Type.REAL):
            return
        raise self.error(node, f"{context}: ожидается {expected.value}, получен {actual.value}")

    def infer_type(self, expression: Expr, source_node: ast.expr) -> Type:
        if isinstance(expression, IntConst):
            return Type.INT
        if isinstance(expression, BoolConst):
            return Type.BOOL
        if isinstance(expression, Variable):
            known_type = self.parameter_types.get(expression.name) or self.variables.get(expression.name)
            if known_type is None:
                raise self.error(source_node, f"Необъявленная переменная {expression.name}")
            return known_type
        if isinstance(expression, BinaryExpr):
            left = self.infer_type(expression.left, source_node)
            right = self.infer_type(expression.right, source_node)
            if Type.BOOL in (left, right):
                raise self.error(source_node, "Арифметика ожидает числовые операнды")
            return Type.REAL if Type.REAL in (left, right) else Type.INT
        if isinstance(expression, Compare):
            left = self.infer_type(expression.left, source_node)
            right = self.infer_type(expression.right, source_node)
            if Type.BOOL in (left, right) and (
                left != right or expression.op not in (CompareOp.EQ, CompareOp.NE)
            ):
                raise self.error(source_node, "Несовместимые типы операндов для сравнения")
            return Type.BOOL
        if isinstance(expression, LogicExpr):
            for operand in (expression.left, expression.right):
                actual_type = self.infer_type(operand, source_node)
                self.check_value_type(source_node, actual_type, Type.BOOL, "Условие")
            return Type.BOOL
        if isinstance(expression, Not):
            actual_type = self.infer_type(expression.operand, source_node)
            self.check_value_type(source_node, actual_type, Type.BOOL, "Условие")
            return Type.BOOL
        raise TypeError(f"Неизвестный узел выражения: {type(expression).__name__}")

    def expression(self, node: ast.expr) -> Expr:
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return IntConst(node.value)
        if isinstance(node, ast.Name):
            return Variable(node.id)
        if (
            isinstance(node, (ast.BoolOp, ast.Compare))
            or isinstance(node, ast.Constant) and type(node.value) is bool
            or isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not)
        ):
            return self.formula(node, allow_numeric_constants=False)
        if isinstance(node, ast.BinOp):
            op = _ARITHMETIC.get(type(node.op))
            if op is not None:
                return BinaryExpr(op, self.expression(node.left), self.expression(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            operand = self.expression(node.operand)
            if isinstance(operand, IntConst):
                return operand if isinstance(node.op, ast.UAdd) else IntConst(-operand.value)
            op = ArithmeticOp.ADD if isinstance(node.op, ast.UAdd) else ArithmeticOp.SUB
            return BinaryExpr(op, IntConst(0), operand)
        raise self.error(node, "Ожидается переменная, булево или арифметическое выражение")

    def condition(self, node: ast.expr) -> Formula:
        formula = self.formula(node)
        self.check_value_type(node, self.infer_type(formula, node), Type.BOOL, "Условие")
        return formula

    def formula(self, node: ast.expr, *, allow_numeric_constants: bool = True) -> Formula:
        if isinstance(node, ast.Name):
            return Variable(node.id)
        if isinstance(node, ast.Constant):
            if type(node.value) is bool or (
                allow_numeric_constants and type(node.value) is int and node.value in (0, 1)
            ):
                return BoolConst(bool(node.value))
        if isinstance(node, ast.BoolOp):
            operands = [
                self.formula(value, allow_numeric_constants=allow_numeric_constants)
                for value in node.values
            ]
            return self.join_formulas(_LOGIC[type(node.op)], operands)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            return Not(self.formula(node.operand, allow_numeric_constants=allow_numeric_constants))
        if isinstance(node, ast.Compare):
            comparisons = []
            left = self.expression(node.left)
            for operator, right_node in zip(node.ops, node.comparators):
                op = _COMPARISONS.get(type(operator))
                if op is None:
                    raise self.error(node, "Поддерживаются только сравнения ==, !=, <, <=, >, >=")
                right = self.expression(right_node)
                comparisons.append(Compare(op, left, right))
                left = right
            return self.join_formulas(LogicOp.AND, comparisons)
        raise self.error(node, "Ожидается сравнение, логическая связка или булева константа")

    @staticmethod
    def join_formulas(op: LogicOp, formulas: list[Formula]) -> Formula:
        return reduce(lambda left, right: LogicExpr(op, left, right), formulas)
