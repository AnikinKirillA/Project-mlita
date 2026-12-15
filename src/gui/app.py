from PySide6.QtWidgets import (
    QApplication, 
    QMainWindow, 
    QFileDialog,
    QMessageBox,
)
from .ui_mainwindow import Ui_MainWindow
from html import escape
from pathlib import Path
from dataclasses import replace
from textwrap import indent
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
from verifier.reporting import (
    VC_VALID_MESSAGES,
    VC_INVALID_MESSAGES,
    VC_UNKNOWN_MESSAGES,
    VERIFICATION_HEADINGS,
    VC_HEADINGS,
    format_formula,
)


class MainWindow(QMainWindow):
    MIN_FONT_SIZE = 11
    MAX_FONT_SIZE = 16

    def __init__(self):
        super().__init__()

        self.ui = Ui_MainWindow()
        self.ui.setupUi(self)

        self.ui.action_open.triggered.connect(self.open_file)
        self.ui.open_btn.clicked.connect(self.ui.action_open.trigger)

        self.ui.action_save_as.triggered.connect(self.save_as_file)
        self.ui.save_btn.clicked.connect(self.ui.action_save_as.trigger)

        self.ui.action_verify.triggered.connect(self.verify)
        self.ui.verify_btn.clicked.connect(self.ui.action_verify.trigger)

        self.ui.action_zoomin.triggered.connect(self.zoom_in)
        self.ui.action_zoomout.triggered.connect(self.zoom_out)
        
        self.ui.action_quit.triggered.connect(self.quit)

        self.ui.code_editor.setFocus()

    def open_file(self):
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Загрузить программу",
            "",
            "Все файлы (*)"
        )

        if not filename: 
            return
        
        try:
            src = Path(filename).read_text(encoding="utf-8")
            self.ui.code_editor.setPlainText(src)
        except (OSError, UnicodeError) as exc:
            QMessageBox.critical(
                self, "Ошибка загрузки", str(exc)
            )

    def save_as_file(self):
        filename, _ = QFileDialog.getSaveFileName(
            self,
            "Сохранить программу",
            "",
            "Все файлы (*)"
        )

        if not filename: 
            return
        
        try:
            source = self.ui.code_editor.toPlainText()
            Path(filename).write_text(source, encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            QMessageBox.critical(
                self, "Ошибка сохранения", str(exc)
            )

    def verify(self):
        self.ui.code_editor.clear_diagnostics()

        source = self.ui.code_editor.toPlainText()

        if not source.strip():
            QMessageBox.critical(
                self, "Ошибка верификатора", "Введите программу для верификации."
            )
            return

        try:
            program: Program = parse_program(source)
        except ParseError as exc:
            details = ["Не удалось разобрать программу.\n"]
            if exc.lineno is not None:
                source_line = (exc.text or "").rstrip("\r\n")
                details.append(f"{exc.lineno}| {source_line}" if source_line else f"Строка {exc.lineno}")
            details.append(f"Ошибка: {exc.msg}")
            QMessageBox.critical(
                self, "Ошибка парсера", "\n".join(details),
            )
            return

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
        self._show_verification_results(verification_status, vc_and_results)

    def _show_verification_results(
        self, status: VCStatus, checks: list[tuple[VerificationCondition, VCResult]],
    ) -> None:
        invalid_lines: set[int] = set()
        unknown_lines: set[int] = set()
        vc_count = len(checks)

        heading, color = VERIFICATION_HEADINGS[status]
        html_parts = [f'<p><b style="color: {color}">{escape(heading)}</b></p>']

        for result_status, messages in (
            (VCStatus.INVALID, VC_INVALID_MESSAGES),
            (VCStatus.VALID, VC_VALID_MESSAGES),
            (VCStatus.UNKNOWN, VC_UNKNOWN_MESSAGES),
        ):
            group = [(condition, vc) for condition, vc in checks if vc.status is result_status]
            if len(group) != 0:
                vc_heading, color = VC_HEADINGS[result_status]
                group_heading = escape(f"{vc_heading}{len(group)} / {vc_count}")
                html_parts.append(f'<p style="color: {color}">{group_heading}</p>')

            details = []
            for condition, vc in group:
                message = messages.get(vc.kind, vc.name)
                if vc.location is not None:
                    message = f"Строка {vc.location.line} - " + message

                    if result_status is VCStatus.INVALID:
                        invalid_lines.add(vc.location.line)
                    elif result_status is VCStatus.UNKNOWN:
                        unknown_lines.add(vc.location.line)

                formula_text = indent(format_formula(condition.formula), "    ")
                lines = [message, f"    УCЛОВИЕ:\n{formula_text}\n"]

                if vc.counterexample:
                    lines.append("    КОНТРПРИМЕР:")
                    lines.extend(f"        {name} = {value}" for name, value in vc.counterexample.items())
                elif vc.counterexample == {}:
                    lines.append("    Контрпример не требует значений переменных.")

                if vc.reason is not None:
                    lines.append(f"    Причина: {vc.reason}")

                details.append("\n".join(lines))

            if details:
                body = escape("\n\n".join(details))
                html_parts.append(f'<pre style="white-space: pre-wrap;">{body}</pre>')

        self.ui.result_window.setHtml("".join(html_parts))
        self.ui.code_editor.set_diagnostics(invalid_lines, unknown_lines - invalid_lines)

    def change_font_size(self, delta: int) -> None:
        font = self.ui.code_editor.font()

        size = font.pointSize() + delta
        size = max(self.MIN_FONT_SIZE, min(size, self.MAX_FONT_SIZE))

        font.setPointSize(size)
        self.ui.code_editor.setFont(font)

        font = self.ui.result_window.font()
        font.setPointSize(size)
        self.ui.result_window.setFont(font)

        self.ui.action_zoomin.setEnabled(size < self.MAX_FONT_SIZE)
        self.ui.action_zoomout.setEnabled(size > self.MIN_FONT_SIZE)

    def zoom_in(self) -> None:
        self.change_font_size(1)

    def zoom_out(self) -> None:
        self.change_font_size(-1)


    def quit(self):
        self.close()

        
def run_gui():
    app = QApplication([])

    window = MainWindow()
    window.show()

    return app.exec()
