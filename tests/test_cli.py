import os
from pathlib import Path
import subprocess
import sys
from textwrap import dedent

import pytest


ROOT = Path(__file__).resolve().parents[1]
VALID_SOURCE = dedent("""\
    @requires("x == 0")
    @ensures("result == 0")
    def f(x: int) -> int:
        return x
    """)


def cli(*args):
    env = {"PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(ROOT / "src")}
    if os.environ.get("PYTHONPATH"):
        env["PYTHONPATH"] += os.pathsep + os.environ["PYTHONPATH"]
    return subprocess.run(
        [sys.executable, "-m", "main", *args],
        cwd=ROOT, env=os.environ | env, capture_output=True, encoding="utf-8", timeout=15,
    )


def test_no_arguments_shows_help():
    result = cli()
    assert result.returncode == 0
    assert "--input_file" in result.stdout


@pytest.mark.parametrize("option", ["-i", "--input_file"])
def test_utf8_file_with_spaces_in_path(tmp_path, option):
    path = tmp_path / "пример программы.txt"
    path.write_text(VALID_SOURCE.replace("def f", "def пример"), encoding="utf-8")
    result = cli(option, str(path))
    assert result.returncode == 0
    assert "def пример" in result.stdout
    assert "Программа прошла проверку!" in result.stdout


def test_invalid_contract_reports_counterexample(tmp_path):
    path = tmp_path / "broken.txt"
    path.write_text(VALID_SOURCE.replace("return x", "return 1"), encoding="utf-8")
    result = cli("-i", str(path))
    assert result.returncode == 0
    assert "Программа не прошла проверку!" in result.stdout
    assert "КОНТРПРИМЕР:" in result.stdout
    assert "        x = 0" in result.stdout.splitlines()


@pytest.mark.parametrize(
    ("returned", "verdict"),
    [
        ("True", "Программа прошла проверку!"),
        ("False", "Программа не прошла проверку!"),
    ],
)
def test_boolean_return_literals(tmp_path, returned, verdict):
    path = tmp_path / "boolean.txt"
    path.write_text(dedent(f"""\
        @requires("flag")
        @ensures("result == True")
        def f(flag: bool) -> bool:
            if flag:
                return {returned}
            return False
        """), encoding="utf-8")

    result = cli("-i", str(path))

    assert result.returncode == 0
    assert verdict in result.stdout


def test_missing_file_is_a_controlled_error(tmp_path):
    result = cli("-i", str(tmp_path / "missing.txt"))
    assert result.returncode == 1
    assert "не найден" in result.stderr
    assert "Traceback" not in result.stderr


def test_invalid_program_is_a_controlled_error(tmp_path):
    path = tmp_path / "syntax-error.txt"
    path.write_text("def f(", encoding="utf-8")
    result = cli("-i", str(path))
    assert result.returncode == 1
    assert "ОШИБКА ПАРСЕРА!" in result.stderr
    assert "1| def f(" in result.stderr
    assert "Traceback" not in result.stderr


def test_directory_is_a_controlled_error(tmp_path):
    result = cli("-i", str(tmp_path))
    assert result.returncode == 1
    assert "не может быть прочитан" in result.stderr
    assert "Traceback" not in result.stderr


def test_empty_file_is_a_controlled_error(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_text("", encoding="utf-8")
    result = cli("-i", str(path))
    assert result.returncode == 1
    assert "ОШИБКА ПАРСЕРА!" in result.stderr
    assert "Traceback" not in result.stderr
