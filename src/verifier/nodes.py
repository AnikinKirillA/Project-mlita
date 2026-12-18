
from dataclasses import dataclass, field
from enum import Enum


# ==========================================
# TYPES
# ==========================================

class Type(Enum):
    INT = "int"
    BOOL = "bool"
    REAL = "real"


@dataclass
class Parameter:
    name: str
    type: Type


# ==========================================
# BASE NODES
# ==========================================

class Expr:
    """Выражения, вычисляющие значения."""
    pass


class Formula(Expr):
    """Логические выражения и условия."""
    pass


class Statement:
    """Команды программы."""
    pass


# ==========================================
# ARITHMETIC EXPRESSIONS
# ==========================================

class ArithmeticOp(Enum):
    ADD = "+"
    SUB = "-"
    MUL = "*"


@dataclass
class IntConst(Expr):
    value: int


@dataclass
class Variable(Formula):
    """Тип переменной определяется её объявлением."""

    name: str


@dataclass
class BinaryExpr(Expr):
    op: ArithmeticOp
    left: Expr
    right: Expr


# ==========================================
# LOGICAL FORMULAS
# ==========================================

class CompareOp(Enum):
    EQ = "=="
    NE = "!="
    LT = "<"
    LE = "<="
    GT = ">"
    GE = ">="


class LogicOp(Enum):
    AND = "and"
    OR = "or"
    IMPLIES = "implies"


@dataclass
class BoolConst(Formula):
    value: bool


@dataclass
class Compare(Formula):
    op: CompareOp
    left: Expr
    right: Expr


@dataclass
class LogicExpr(Formula):
    op: LogicOp
    left: Formula
    right: Formula


@dataclass
class Not(Formula):
    operand: Formula


# ==========================================
# STATEMENTS
# ==========================================

@dataclass
class SourceLocation:
    filename: str
    line: int
    column: int
    source_line: str = ""


@dataclass
class Assign(Statement):
    target: str
    value: Expr


@dataclass
class Sequence(Statement):
    statements: list[Statement]


@dataclass
class If(Statement):
    condition: Formula
    then_branch: Statement
    else_branch: Statement


@dataclass
class While(Statement):
    condition: Formula
    invariant: Formula
    body: Sequence
    location: SourceLocation | None = field(default=None, compare=False, kw_only=True)


@dataclass
class Return(Statement):
    value: Expr


# ==========================================
# PROGRAM
# ==========================================

@dataclass
class Program:
    name: str
    parameters: list[Parameter]
    variables: dict[str, Type]
    requires: Formula
    ensures: Formula
    body: Statement
    return_type: Type
    location: SourceLocation | None = field(default=None, compare=False, kw_only=True)



# ==========================================
# VC GENERATOR
# ==========================================

class VCKind(Enum):
    MAIN = "main"                                # Основное условие корректности программы

    LOOP_INITIALIZATION = "loop_initialization"  # Проверка начального выполнения инварианта
    LOOP_PRESERVATION = "loop_preservation"      # Проверка сохранения инварианта
    LOOP_EXIT = "loop_exit"                      # Проверка постусловия после цикла

    # пока не нужны
    ASSERTION = "assertion"                      # Проверка пользовательского assert
    TERMINATION = "termination"                  # Проверка завершения цикла


@dataclass
class VerificationCondition:
    name: str
    kind: VCKind
    formula: Formula
    location: SourceLocation | None = field(default=None, compare=False, kw_only=True)


class VCStatus(Enum):
    VALID = "valid"
    INVALID = "invalid"
    UNKNOWN = "unknown"


@dataclass
class VCResult:
    name: str
    kind: VCKind
    status: VCStatus
    counterexample: dict[str, str] | None = None
    reason: str | None = None
    location: SourceLocation | None = field(default=None, compare=False, kw_only=True)
