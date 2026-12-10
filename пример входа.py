
@requires("x == 7")
@ensures("result == 10")
def calculate(x: int) -> int:
    y = x + 3

    if y > 5:
        y = y * 2
    else:
        y = y - 1

    return y




@requires("x == 7")
@ensures("result == 10")
def calculate(x: int) -> int:
    y = x

    while y < 10:
        invariant(7 <= y and y <= 10)
        y = y + 1

    return y