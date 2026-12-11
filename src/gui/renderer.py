from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QApplication, QMainWindow

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Верификатор программ")

        self.setFixedSize(QSize(400, 400))
        
def run_gui():
    app = QApplication([])

    w = MainWindow()
    w.show()

    app.exec()