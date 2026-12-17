import os
import sys
from dataclasses import replace
from textwrap import indent
from pathlib import Path
from verifier.nodes import (
    Program,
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
from verifier.reporting import (
    VC_VALID_MESSAGES,
    VC_INVALID_MESSAGES,
    VC_UNKNOWN_MESSAGES,
    VERIFICATION_HEADINGS,
    VC_HEADINGS,
    format_formula,
)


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

def _show_verification_results(
    status: VCStatus, checks: list[tuple[VerificationCondition, VCResult]]
) -> None:
    # invalid_lines: set[int] = set()
    # unknown_lines: set[int] = set()
    vc_count = len(checks)

    heading, _ = VERIFICATION_HEADINGS[status]
    if status == VCStatus.VALID:
        heading = to_green(heading)
    else:
        heading = to_red(heading)

    parts_to_print = [heading]

    for result_status, messages in (
        (VCStatus.INVALID, VC_INVALID_MESSAGES),
        (VCStatus.VALID, VC_VALID_MESSAGES),
        (VCStatus.UNKNOWN, VC_UNKNOWN_MESSAGES),
    ):
        group = [(condition, vc) for condition, vc in checks if vc.status is result_status]
        if not group:
            continue

        vc_heading, _ = VC_HEADINGS[result_status]
        group_heading = f"{vc_heading}{len(group)} / {vc_count}"
        if result_status == VCStatus.VALID:
            group_heading = to_green(group_heading)
        else:
            group_heading = to_red(group_heading)

        details = []
        for condition, vc in group:
            message = messages.get(vc.kind, vc.name)
            if vc.location is not None:
                message = f"Строка {vc.location.line} - " + message

                # if result_status is VCStatus.INVALID:
                #     invalid_lines.add(vc.location.line)
                # elif result_status is VCStatus.UNKNOWN:
                #     unknown_lines.add(vc.location.line)

            formula_text = indent(format_formula(condition.formula), "    ")
            lines = [message, f"    УCЛОВИЕ:\n{formula_text}\n"]

            if vc.counterexample:
                lines.append("    КОНТРПРИМЕР:")
                lines.extend(f"        {name} = {value}" for name, value in vc.counterexample.items())
            elif vc.counterexample == {}:
                lines.append("    Контрпример не требует значений переменных.")

            if vc.reason is not None:
                lines.append(f"    Причина: {vc.reason}")

            details.append("\n".join(lines).rstrip("\n"))

        body = "\n\n".join(details)
        parts_to_print.append(f"{group_heading}\n{body}")

    print("\n\n".join(parts_to_print))


def run_cli(input_file) -> int:
    COLOR = supports_ansi() # Проверка на поддержку цветного вывода в терминал
    path = Path(input_file)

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

    vc_and_results = list(zip(vc_list, vc_results, strict=True))
    _show_verification_results(verification_status, vc_and_results)

    return 0
