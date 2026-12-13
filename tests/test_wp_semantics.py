from itertools import product
from textwrap import dedent

from _formula_oracle import evaluate
from verifier.parser import parse_program
from verifier.wp import calculate_wp


def test_wp_matches_execution_for_branches_and_overwritten_variables():
    program = parse_program(dedent("""\
        @requires("True")
        @ensures("result == 0 or result == 3")
        def f(x: int, y: int) -> int:
            if x == 0:
                return y
            x = x - y
            if x < 0:
                y = -x
            else:
                y = x * 2
            return y - x
        """))
    wp = calculate_wp(program.body, program.ensures)

    def run(x, y):
        if x == 0:
            return y
        difference = x - y
        return -2 * difference if difference < 0 else difference

    for x, y in product(range(-4, 5), repeat=2):
        assert evaluate(wp, {"x": x, "y": y}) == (run(x, y) in {0, 3}), (x, y)
