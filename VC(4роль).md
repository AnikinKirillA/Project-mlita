## РОЛЬ 4 

У тебя уже есть все функции подсчитывающие wp тебе их делать не нужно.\
\
Суть задачи это составить условия VC

первое условие всегда будет `VC_1 = requires -> wp`\
для этого просто нужно будет сделать это
```python
wp = calculate_wp(program.body, program.ensures)

vc = LogicExpr(
    op=LogicOp.IMPLIES,
    left=program.requires,
    right=wp
)

return [
    VerificationCondition(
        name="main",
        kind=VCKind.MAIN,
        formula=vc
    )
]
```
`calculate_wp` - уже реализован

НО ДАЛЬШЕ ПРИПЛЫЛИ\
необходимо собрать VC для всех циклов\
Допустим есть такой код
```python
while condition:
    body - какой то код неважно
```
так же будет дан инвариант(как пока что хз но будет)\
Нужно проверить сохранение инварианта\
для этого нужно запустить это
```python
wp = calculate_wp(loop.body, loop.invariant)
```
`loop.body` - будет дан в дереве как поле\
`loop.invariant` - тоже будет дан в дереве\
\
Но ещё необходиом проверить услвоие перед циклом и после а как я пока что незнаю надо думать\
\
\
В итоге нужно сделать такую функцию
```python
def generate_vcs(program: Program) -> list[VerificationCondition]:
    ...
```