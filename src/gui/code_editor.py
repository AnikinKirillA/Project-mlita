from PySide6.QtGui import (
    QResizeEvent, 
    QPaintEvent, 
    QColor, 
    QPainter,
    QFontDatabase,
    QKeyEvent,
    QTextCursor,
    QTextFormat,
    QPalette,
)
from PySide6.QtWidgets import QPlainTextEdit, QWidget, QTextEdit
from PySide6.QtCore import Qt, QSize, QRect, QEvent

class LineNumberArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def paintEvent(self, event: QPaintEvent) -> None:
        self.editor.line_number_area_paint_event(event)


class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)

        font = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.FixedFont
        )
        font.setPointSize(11)
        self.setFont(font)

        self.textChanged.connect(self.clear_diagnostics)

        self.line_number_area = LineNumberArea(self)

        self.blockCountChanged.connect(
            self.update_line_number_area_width
        )

        self.updateRequest.connect(
            self.update_line_number_area
        )

        self.update_line_number_area_width()

    # --- Функционал отображения номеров строк кода ---

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)

        if event.type() == QEvent.Type.PaletteChange:
            self.line_number_area.update()

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)

        rect = self.contentsRect()

        self.line_number_area.setGeometry(
            QRect(
                rect.left(),
                rect.top(),
                self.line_number_area_width(),
                rect.height()
            )
        )

    def line_number_area_width(self) -> int:
        digits = len(str(max(1, self.blockCount())))

        digit_width = self.fontMetrics().horizontalAdvance("9")

        return 12 + digits * digit_width

    def update_line_number_area_width(self) -> None:
        self.setViewportMargins(
            self.line_number_area_width(), 
            0, 0, 0
        )

    def line_number_area_paint_event(self, event: QPaintEvent) -> None:
        painter = QPainter(self.line_number_area)

        palette = self.palette()

        painter.fillRect(
            event.rect(),
            palette.color(QPalette.ColorRole.AlternateBase)
        )

        painter.setPen(
            palette.color(QPalette.ColorRole.PlaceholderText)
        )

        block = self.firstVisibleBlock()
        block_number = block.blockNumber()

        top = round(
            self.blockBoundingGeometry(block)
            .translated(self.contentOffset())
            .top()
        )

        bottom = top + round(
            self.blockBoundingRect(block).height()
        )

        while block.isValid() and top <= event.rect().bottom():

            if block.isVisible() and bottom >= event.rect().top():
                number = str(block_number + 1)

                # painter.setPen(QColor("#666666"))

                painter.drawText(
                    0,
                    top,
                    self.line_number_area.width() - 6,
                    self.fontMetrics().height(),
                    Qt.AlignmentFlag.AlignRight,
                    number
                )

            block = block.next()
            block_number += 1

            top = bottom

            if block.isValid():
                bottom = top + round(
                    self.blockBoundingRect(block).height()
                )

    def update_line_number_area(self, rect, dy) -> None:
        if dy:
            self.line_number_area.scroll(0, dy)
        else:
            self.line_number_area.update(
                0,
                rect.y(),
                self.line_number_area.width(),
                rect.height()
            )

        if rect.contains(self.viewport().rect()):
            self.update_line_number_area_width()

    # Табуляция в 4 пробела
    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Tab:
            self.insertPlainText("    ")
            return

        super().keyPressEvent(event)

    # --- Выделение строк при некорректной программе ---

    def _create_line_selection(self, line: int, color: QColor) -> QTextEdit.ExtraSelection | None:
        block = self.document().findBlockByNumber(line - 1)

        if not block.isValid():
            return None

        selection = QTextEdit.ExtraSelection()

        selection.cursor = QTextCursor(block)
        selection.format.setBackground(color)

        selection.format.setProperty(
            QTextFormat.Property.FullWidthSelection,
            True
        )

        return selection

    def set_diagnostics(self, invalid_lines: set[int], unknown_lines: set[int]) -> None:
        selections = []

        invalid_color = QColor(255, 0, 0, 45)
        unknown_color = QColor(255, 190, 0, 45)

        for line in invalid_lines:
            selection = self._create_line_selection(
                line, invalid_color
            )

            if selection is not None:
                selections.append(selection)

        for line in unknown_lines:
            selection = self._create_line_selection(
                line, unknown_color
            )

            if selection is not None:
                selections.append(selection)

        self.setExtraSelections(selections)

    def clear_diagnostics(self) -> None:
        self.setExtraSelections([])