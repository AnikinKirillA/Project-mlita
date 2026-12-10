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
нода цикла while: 
```python
@dataclass
class While(Statement):
    condition: Formula
    invariant: Formula
    body: Sequence
```

Нужно проверить сохранение инварианта\
для этого нужно запустить это
```python
wp = calculate_wp(loop.body, loop.invariant)
VC_preserve = (loop.invariant ∧ b) -> wp
```
`b` - условие проделжения цикла\
`loop.body` - будет дан в дереве как поле\
`loop.invariant` - тоже будет дан в дереве\
\
Но ещё необходиом проверить услвоие перед циклом и после а как я пока что незнаю надо думать\
Там что то типа нужно посчитать wp команд до цикла и wp команд после цикла

```python
wp = calculate_wp(commands_before_loop, loop.invariant)
VC_init = requires -> wp
```
```python
wp = calculate_wp(commands_after_loop, program.ensures)
VC_exit = (loop.invariant ∧ not(b)) -> wp
```
\
\
В итоге нужно сделать такую функцию
```python
def generate_vcs(program: Program) -> list[VerificationCondition]:
    ...
```