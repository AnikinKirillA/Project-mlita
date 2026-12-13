import os
from pathlib import Path
import subprocess
import sys
from textwrap import dedent

import pytest


pytest.importorskip("PySide6", reason="CLI импортирует PySide6 при запуске")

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
    assert "--input_file" in result.stdout and "--gui" in result.stdout


def test_conflicting_input_modes_are_rejected():
    result = cli("-i", "program.txt", "--text", VALID_SOURCE)
    assert result.returncode == 2
    assert "--text" in result.stderr


@pytest.mark.parametrize("option", ["-t", "--text", "--program"])
def test_program_from_text(option):
    result = cli(option, VALID_SOURCE)
    assert result.returncode == 0
    assert "Программа разобрана корректно" in result.stdout


def test_utf8_file_with_spaces_in_path(tmp_path):
    path = tmp_path / "пример программы.txt"
    path.write_text(VALID_SOURCE.replace("def f", "def пример"), encoding="utf-8")
    result = cli("-i", str(path))
    assert result.returncode == 0
    assert "Программа разобрана корректно" in result.stdout


def test_missing_file_is_a_controlled_error(tmp_path):
    result = cli("-i", str(tmp_path / "missing.txt"))
    assert result.returncode == 1
    assert "не найден" in result.stdout
    assert "Traceback" not in result.stderr


def test_invalid_program_is_a_controlled_error():
    result = cli("--text", "def f(")
    assert result.returncode == 1
    assert "Не удалось разобрать" in result.stdout
    assert "Traceback" not in result.stderr


@pytest.mark.xfail(
    sys.platform == "win32", strict=True, raises=AssertionError,
    reason="В Windows чтение директории вызывает необработанный PermissionError",
)
def test_directory_is_a_controlled_error(tmp_path):
    result = cli("-i", str(tmp_path))
    assert result.returncode == 1
    assert "директория вместо файла" in result.stdout
    assert "Traceback" not in result.stderr


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="Пустая строка пропускает синтаксическую проверку")
def test_empty_text_is_a_controlled_error():
    result = cli("--text", "")
    assert result.returncode == 1
    assert "Не удалось разобрать" in result.stdout
