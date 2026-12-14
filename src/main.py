import os
import sys
import argparse
from dataclasses import replace
from pathlib import Path
from gui.app import run_gui
from verifier.nodes import (
    Program,
    VCKind,
    VCStatus,
    VerificationCondition,
    VCResult
)
from verifier.parser import (
    ParseError,
    parse_program,
)
from verifier.vc_generator import VCGenerator
from verifier.propositional_solver import check_propositional_vcs
from verifier.z3_adapter import check_vcs


VC_INVALID_MESSAGES = {
    VCKind.MAIN: "Не выполнено основное условие корректности программы.",
    VCKind.LOOP_INITIALIZATION: "Инвариант может не выполняться перед первой итерацией цикла.",
    VCKind.LOOP_PRESERVATION: "Инвариант может нарушиться после одной итерации цикла.",
    VCKind.LOOP_EXIT: "При выходе из цикла требуемое условие может не выполняться.",
}

VC_UNKNOWN_MESSAGES = {
    VCKind.MAIN: "Не удалось проверить основное условие корректности программы.",
    VCKind.LOOP_INITIALIZATION: "Не удалось проверить инвариант перед первой итерацией цикла.",
    VCKind.LOOP_PRESERVATION: "Не удалось проверить сохранение инварианта после итерации цикла.",
    VCKind.LOOP_EXIT: "Не удалось проверить требуемое условие при выходе из цикла.",
}


def supports_ansi() -> bool:
    if os.environ.get("NO_COLOR"):
        return False

    if not hasattr(sys.stdout, "isatty") or not sys.stdout.isatty():
        return False

    if sys.platform == "win32":
        if os.environ.get("WT_SESSION") or os.environ.get("TERM_PROGRAM") == "vscode":
            return True

    term = os.environ.get("TERM", "")
    return term != "dumb"

def to_red(s: str) -> str:
    return "\x1b[31m" + s + "\x1b[0m"

def to_green(s: str) -> str:
    return "\x1b[32m" + s + "\x1b[0m"


def main() -> int:
    # Парсинг аргументов командной строки
    parser = argparse.ArgumentParser(
        prog='app',
        description='Верификатор программ'
    )

    group = parser.add_mutually_exclusive_group()
    group.add_argument("-i", "--input_file", help="Любой текстовый файл с программой")
    group.add_argument("-g", "--gui", action="store_true", help="Запуск программы в графическом режиме")

    args = parser.parse_args()

    if len(sys.argv) == 1: # Если аргументов нет - выводим справку
        parser.print_help()
        return 0

    if args.input_file:
        COLOR = supports_ansi() # Проверка на поддержку цветного вывода в терминал
        path = Path(args.input_file)

        try:
            source = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            print(f"Файл '{path}' не найден.", file=sys.stderr)
            return 1
        except OSError as exc:
            print(f"Путь '{path}' не может быть прочитан - {exc}", file=sys.stderr)
            return 1

        print(f"Проверяемая программа: {path}\n")
        source_lines = source.splitlines()
        for i, line in enumerate(source_lines):
            print(f"{i+1:>2}| {line}")
        print()

        try:
            program: Program = parse_program(source, filename=str(path))
        except ParseError as exc:
            heading = "ОШИБКА ПАРСЕРА!"
            heading = to_red(heading) if COLOR else heading
            print(
                f"{heading}\n"
                f"Ошибка: {exc.msg}\n"
                f"    {exc.lineno}| {exc.text}",
                file=sys.stderr
            )
            return 1

        vc_gen = VCGenerator(program)
        vc_list: list[VerificationCondition] = vc_gen.generate()

        vc_dpll = check_propositional_vcs(vc_list, program)
        vc_z3 = check_vcs(vc_list, program)
        vc_results: list[VCResult] = []

        verification_status: VCStatus = VCStatus.UNKNOWN # Итоговый статус верификатора

        for vc_d, vc_z in zip(vc_dpll, vc_z3, strict=True):
            if vc_z.status is VCStatus.UNKNOWN:
                reason = vc_z.reason
                if reason == "timeout":
                    reason = "Z3 превысил лимит времени."
                vc_unk = replace(vc_z, counterexample=None, reason=reason)
                vc_results.append(vc_unk)
            elif vc_d is not None and vc_d.status is not vc_z.status:
                vc_unk = replace(
                    vc_z,
                    status=VCStatus.UNKNOWN,
                    counterexample=None,
                    reason=(
                        "Решатели дали разные результаты "
                        f"(DPLL: {vc_d.status.value}, Z3: {vc_z.status.value})."
                    ),
                )
                vc_results.append(vc_unk)
            else:
                vc_results.append(vc_z)

        if any(vc.status is VCStatus.INVALID for vc in vc_results):
            verification_status = VCStatus.INVALID
        elif all(vc.status is VCStatus.VALID for vc in vc_results):
            verification_status = VCStatus.VALID

        if verification_status == VCStatus.VALID:
            heading = "Программа прошла проверку!"
            heading = to_green(heading) if COLOR else heading
            print(heading)
        elif verification_status == VCStatus.INVALID:
            heading = "Программа не прошла проверку!"
            heading = to_red(heading) if COLOR else heading
            print(heading)

            vc_invalid = [vc for vc in vc_results if vc.status is VCStatus.INVALID]
            for vc in vc_invalid:
                print(VC_INVALID_MESSAGES.get(vc.kind, vc.name))
                location = vc.location
                if location is not None:
                    source_line = location.source_line.rstrip("\r\n").strip()
                    print(f"    {location.line}| {source_line}")

                if vc.counterexample is not None:
                    print("    Контрпример:")
                    for var, val in vc.counterexample.items():
                        print(f"        {var} = {val}")
                print()
        else:
            heading = "Корректность программы не может быть установлена."
            heading = to_red(heading) if COLOR else heading
            print(heading)

        vc_unknown = [vc for vc in vc_results if vc.status is VCStatus.UNKNOWN]
        for vc in vc_unknown:
            print(VC_UNKNOWN_MESSAGES.get(vc.kind, vc.name))
            location = vc.location
            if location is not None:
                source_line = location.source_line.rstrip("\r\n").strip()
                print(f"    {location.line}| {source_line}")

            if vc.reason is not None:
                print(f"    Причина: {vc.reason}")
            print()

    if args.gui:
        run_gui()

    return 0

if __name__ == "__main__":
    sys.exit(main())
