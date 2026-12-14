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
from verifier.reporting import VC_INVALID_MESSAGES, VC_UNKNOWN_MESSAGES, VERIFICATION_HEADINGS


class MainWindow(QMainWindow):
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
        
        self.ui.action_quit.triggered.connect(self.quit)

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

        self._show_verification_results(verification_status, vc_results)

    def _show_verification_results(self, status: VCStatus, results: list[VCResult]) -> None:
        invalid_lines: set[int] = set()
        unknown_lines: set[int] = set()
    
        heading, color = VERIFICATION_HEADINGS[status]
        html_parts = [f'<p><b style="color: {color}">{escape(heading)}</b></p>']

        details = []
        for result_status, messages in (
            (VCStatus.INVALID, VC_INVALID_MESSAGES),
            (VCStatus.UNKNOWN, VC_UNKNOWN_MESSAGES),
        ):
            for vc in results:
                if vc.status is not result_status:
                    continue

                message = messages.get(vc.kind, vc.name)
                if vc.location is not None:
                    message = f"Строка {vc.location.line} - " + message
  
                    if status == VCStatus.INVALID:
                        invalid_lines.add(vc.location.line)
                    elif status == VCStatus.UNKNOWN:
                        unknown_lines.add(vc.location.line)

                lines = [message]

                if vc.counterexample:
                    lines.append("    Контрпример:")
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
        self.ui.code_editor.set_diagnostics(invalid_lines, unknown_lines)

    def quit(self):
        self.close()

        
def run_gui():
    app = QApplication([])

    window = MainWindow()
    window.show()

    return app.exec()
