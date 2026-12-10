## РОЛЬ 3 
\
Представим, что парсер вернул следующий объект:
```python
Program(
    name="calculate",
    parameters=[Parameter("x", Type.INT)],
    variables={"y": Type.INT},

    requires=Compare(EQ, Variable("x"), IntConst(7)),

    ensures=Compare(EQ, Variable("result"), IntConst(10)),

    body=Sequence([
        Assign("y", BinaryExpr(
            ADD,
            Variable("x"),
            IntConst(3)
        )),
        If(
            Compare(GT, Variable("y"), IntConst(5)),
            Assign("y", BinaryExpr(
                MUL,
                Variable("y"),
                IntConst(2)
            )),
            Assign("y", BinaryExpr(
                SUB,
                Variable("y"),
                IntConst(1)
            ))
        ),
        Return(Variable("y"))
    ]),

    return_type=Type.INT
)
```
Первое, что должна сделать система после получения Program, — убедиться, что 
он корректен с точки зрения модели языка.

Например:
- переменная x объявлена в параметрах;
- переменная y объявлена среди локальных переменных;
- нельзя складывать несовместимые типы;
- условие if должно быть логическим;
- возвращаемое значение должно соответствовать return_type.
- и т.д.

Это называется семантической проверкой (semantic analysis).
\
\
Weakest Precondition (WP), или слабейшее предусловие, — это условие, 
которое должно выполняться до выполнения команды, чтобы после её выполнения 
гарантированно выполнялось заданное постусловие.

Обозначается: `WP(C,Q)`

Где:
- \(C\) — команда или последовательность команд;
- \(Q\) — условие, которое должно выполняться после команды;
- \(WP(C,Q)\) — условие, которое должно выполняться до команды.

ПРИМЕР1:
```python
x = x + 3
y = x * 2
return y
```
постусловие - `result=20`\
Получим:\
![img_2.png](img_2.png)
\
\
ПРИМЕР2:
```python
if x > 5:
    y = x * 2
else:
    y = x - 1
```
Допустим, после выполнения мы хотим получить(наше постусловие): `y=10`

Получим:\
![img_1.png](img_1.png)

Итого выход программы это структура `LogicExpr(Formula)`
\
\
Нужно реализовать (но так же могут быть ещё функции при необходимости)
```python
def calculate_wp(
    statement: Statement,
    postcondition: Formula
) -> Formula:
    ...
```

## UPDATE
необходимо сдлелать обработку while, при обработке достаточно вернуть инвариант цикла, в тело цикла при этом входить нре нужно