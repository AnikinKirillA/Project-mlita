## РОЛЬ 2 
\
Пока что нет циклов сделаем минимум а по пути добавим\
получаешь на входе программу например
```python
@requires("x == 7")
@ensures("result == 10")
def calculate(x: int) -> int:
    y = x + 3

    if y > 5:
        y = y * 2
    else:
        y = y - 1

    return y
```

её необходимо преобразовать в дерево о котором пойдет речь дальше. \
Контракт: на входе `x == 7`, на выходе `result == 10`.
```python 
@requires("x == 7")
@ensures("result == 10")
```
\
\
ПРИМЕР ПОСТРОЕНИЯ ДЕРЕВА
```python 
class ArithmeticOp(Enum): - enum c операциями
class IntConst: - просто число (Например 7)
class Variable: - переменная (Например y)
class BinaryExpr: - арифметическая операция
```
преобразование `x + 3 * y` в дероево:
![img.png](img.png)
```python 
BinaryExpr(
    ArithmeticOp.ADD,
    Variable("x"),
    BinaryExpr(
        ArithmeticOp.MUL,
        IntConst(3),
        Variable("y")
    )
)
```

```python 
class CompareOp(Enum) - enum с операторами сравнения
class LogicOp(Enum) - enum с логическими операторами
class BoolConst - константа (1 или 0)
class Compare - операция сравнения
class LogicExpr - логическая операция
class Not - отрицание отдельно
```


преобразование `x + 3 > 5` в дероево:
```python
Compare(
    CompareOp.GT,
    BinaryExpr(
        ArithmeticOp.ADD,
        Variable("x"),
        IntConst(3)
    ),
    IntConst(5)
)
```
\
```python 
class Assign - Для присваивания переменной
class Sequence - Последовательность команд
class If - Условный оператор
class Return - Возврат результата кода программы
```
\
преобразование `y = x + 3` в дерево:
```python
Assign(
    target="y",
    value=BinaryExpr(
        op=ArithmeticOp.ADD,
        left=Variable("x"),
        right=IntConst(3)
    )
)
```


### Program — корневой узел AST

`Program` представляет всю проверяемую функцию и объединяет остальные элементы дерева.

Он содержит:

- `name` — имя проверяемой функции;
- `parameters` — список входных параметров с их типами;
- `variables` — словарь локальных переменных и их типов;
- `requires` — дерево логической формулы предусловия;
- `ensures` — дерево логической формулы постусловия;
- `body` — дерево команд функции;
- `return_type` — тип возвращаемого значения.

Пример:
```python
@requires("x == 7")
@ensures("result == 10")
def calculate(x: int) -> int:
    y = x + 3

    if y > 5:
        y = y * 2
    else:
        y = y - 1

    return y
```


```python
Program(
    name="calculate",
    parameters=[Parameter("x", Type.INT)],
    variables={"y": Type.INT},
    requires=Compare(
        CompareOp.EQ,
        Variable("x"),
        IntConst(7)
    ),
    ensures=Compare(
        CompareOp.EQ,
        Variable("result"),
        IntConst(10)
    ),
    body=Sequence([...]),
    return_type=Type.INT
)
```

Таким образом, `Program` является корневым узлом AST, а все остальные узлы образуют вложенные структуры.

**Результат работы парсера:** объект `Program`, содержащий полное внутреннее представление проверяемой функции.




## UPDATE
добавлена нода while
```python
@dataclass
class While(Statement):
    condition: Formula
    invariant: Formula
    body: Sequence
```
необходимо добавить её обработку
\
пример как будет выглядить инвариантв программе(всегда идет следующей строкой после while)
```python
@requires("x == 7")
@ensures("result == 10")
def calculate(x: int) -> int:
    y = x

    while y < 10:
        invariant(7 <= y and y <= 10)
        y = y + 1

    return y
```
