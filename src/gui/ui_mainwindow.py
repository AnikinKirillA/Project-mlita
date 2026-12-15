# -*- coding: utf-8 -*-

################################################################################
## Form generated from reading UI file 'main_window.ui'
##
## Created by: Qt User Interface Compiler version 6.12.1
##
## WARNING! All changes made in this file will be lost when recompiling UI file!
################################################################################

from PySide6.QtCore import (QCoreApplication, QDate, QDateTime, QLocale,
    QMetaObject, QObject, QPoint, QRect,
    QSize, QTime, QUrl, Qt)
from PySide6.QtGui import (QAction, QBrush, QColor, QConicalGradient,
    QCursor, QFont, QFontDatabase, QGradient,
    QIcon, QImage, QKeySequence, QLinearGradient,
    QPainter, QPalette, QPixmap, QRadialGradient,
    QTransform)
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QMainWindow, QMenu,
    QMenuBar, QPlainTextEdit, QSizePolicy, QSpacerItem,
    QSplitter, QStatusBar, QTextBrowser, QToolButton,
    QVBoxLayout, QWidget)

from gui.code_editor import CodeEditor

class Ui_MainWindow(object):
    def setupUi(self, MainWindow):
        if not MainWindow.objectName():
            MainWindow.setObjectName(u"MainWindow")
        MainWindow.resize(1000, 650)
        MainWindow.setMinimumSize(QSize(640, 400))
        self.action_open = QAction(MainWindow)
        self.action_open.setObjectName(u"action_open")
        icon = QIcon(QIcon.fromTheme(QIcon.ThemeIcon.DocumentOpen))
        self.action_open.setIcon(icon)
        self.action_open.setMenuRole(QAction.MenuRole.NoRole)
        self.action_save_as = QAction(MainWindow)
        self.action_save_as.setObjectName(u"action_save_as")
        icon1 = QIcon(QIcon.fromTheme(QIcon.ThemeIcon.DocumentSaveAs))
        self.action_save_as.setIcon(icon1)
        self.action_save_as.setMenuRole(QAction.MenuRole.NoRole)
        self.action_verify = QAction(MainWindow)
        self.action_verify.setObjectName(u"action_verify")
        self.action_verify.setMenuRole(QAction.MenuRole.NoRole)
        self.action_quit = QAction(MainWindow)
        self.action_quit.setObjectName(u"action_quit")
        icon2 = QIcon(QIcon.fromTheme(QIcon.ThemeIcon.ProcessStop))
        self.action_quit.setIcon(icon2)
        self.action_quit.setMenuRole(QAction.MenuRole.NoRole)
        self.action_zoomin = QAction(MainWindow)
        self.action_zoomin.setObjectName(u"action_zoomin")
        icon3 = QIcon(QIcon.fromTheme(QIcon.ThemeIcon.ZoomIn))
        self.action_zoomin.setIcon(icon3)
        self.action_zoomin.setMenuRole(QAction.MenuRole.NoRole)
        self.action_zoomout = QAction(MainWindow)
        self.action_zoomout.setObjectName(u"action_zoomout")
        icon4 = QIcon(QIcon.fromTheme(QIcon.ThemeIcon.ZoomOut))
        self.action_zoomout.setIcon(icon4)
        self.action_zoomout.setMenuRole(QAction.MenuRole.NoRole)
        self.centralwidget = QWidget(MainWindow)
        self.centralwidget.setObjectName(u"centralwidget")
        self.verticalLayout = QVBoxLayout(self.centralwidget)
        self.verticalLayout.setObjectName(u"verticalLayout")
        self.btn_layout = QHBoxLayout()
        self.btn_layout.setObjectName(u"btn_layout")
        self.open_btn = QToolButton(self.centralwidget)
        self.open_btn.setObjectName(u"open_btn")
        sizePolicy = QSizePolicy(QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Fixed)
        sizePolicy.setHorizontalStretch(0)
        sizePolicy.setVerticalStretch(0)
        sizePolicy.setHeightForWidth(self.open_btn.sizePolicy().hasHeightForWidth())
        self.open_btn.setSizePolicy(sizePolicy)
        self.open_btn.setMinimumSize(QSize(0, 32))
        self.open_btn.setStyleSheet(u"QToolButton {\n"
"    background-color: palette(button);\n"
"    color: palette(button-text);\n"
"\n"
"    border: 1px solid #909090;\n"
"    border-radius: 4px;\n"
"\n"
"    padding: 6px 12px;\n"
"}\n"
"\n"
"QToolButton:hover {\n"
"    background-color: rgba(128, 128, 128, 40);\n"
"    border-color: #808080;\n"
"}\n"
"\n"
"QToolButton:pressed {\n"
"    background-color: rgba(128, 128, 128, 90);\n"
"\n"
"    padding-top: 7px;\n"
"    padding-bottom: 5px;\n"
"}\n"
"\n"
"QToolButton:focus {\n"
"    border-color: palette(highlight);\n"
"}\n"
"\n"
"QToolButton:disabled {\n"
"    color: palette(mid);\n"
"    border-color: palette(mid);\n"
"}")
        self.open_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)

        self.btn_layout.addWidget(self.open_btn)

        self.save_btn = QToolButton(self.centralwidget)
        self.save_btn.setObjectName(u"save_btn")
        sizePolicy.setHeightForWidth(self.save_btn.sizePolicy().hasHeightForWidth())
        self.save_btn.setSizePolicy(sizePolicy)
        self.save_btn.setMinimumSize(QSize(0, 32))
        self.save_btn.setStyleSheet(u"QToolButton {\n"
"    background-color: palette(button);\n"
"    color: palette(button-text);\n"
"\n"
"    border: 1px solid #909090;\n"
"    border-radius: 4px;\n"
"\n"
"    padding: 6px 12px;\n"
"}\n"
"\n"
"QToolButton:hover {\n"
"    background-color: rgba(128, 128, 128, 40);\n"
"    border-color: #808080;\n"
"}\n"
"\n"
"QToolButton:pressed {\n"
"    background-color: rgba(128, 128, 128, 90);\n"
"\n"
"    padding-top: 7px;\n"
"    padding-bottom: 5px;\n"
"}\n"
"\n"
"QToolButton:focus {\n"
"    border-color: palette(highlight);\n"
"}\n"
"\n"
"QToolButton:disabled {\n"
"    color: palette(mid);\n"
"    border-color: palette(mid);\n"
"}")
        self.save_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)

        self.btn_layout.addWidget(self.save_btn)

        self.horizontalSpacer = QSpacerItem(40, 20, QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)

        self.btn_layout.addItem(self.horizontalSpacer)

        self.verify_btn = QToolButton(self.centralwidget)
        self.verify_btn.setObjectName(u"verify_btn")
        sizePolicy.setHeightForWidth(self.verify_btn.sizePolicy().hasHeightForWidth())
        self.verify_btn.setSizePolicy(sizePolicy)
        self.verify_btn.setMinimumSize(QSize(0, 32))
        self.verify_btn.setStyleSheet(u"QToolButton {\n"
"    background-color: #2E7D32;\n"
"    color: #FFFFFF;\n"
"\n"
"    border: 1px solid #256628;\n"
"    border-radius: 4px;\n"
"\n"
"    padding: 6px 20px;\n"
"}\n"
"\n"
"QToolButton:hover {\n"
"    background-color: #388E3C;\n"
"}\n"
"\n"
"QToolButton:pressed {\n"
"    background-color: #1B5E20;\n"
"\n"
"	padding-top: 7px;\n"
"    padding-bottom: 5px;\n"
"}\n"
"\n"
"QToolButton:disabled {\n"
"    background-color: palette(button);\n"
"    color: palette(mid);\n"
"    border-color: palette(mid);\n"
"}\n"
"\n"
"QToolButton:focus {\n"
"    border-color: palette(highlight);\n"
"}")
        self.verify_btn.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)

        self.btn_layout.addWidget(self.verify_btn)


        self.verticalLayout.addLayout(self.btn_layout)

        self.code_splitter = QSplitter(self.centralwidget)
        self.code_splitter.setObjectName(u"code_splitter")
        self.code_splitter.setOrientation(Qt.Orientation.Horizontal)
        self.code_editor = CodeEditor(self.code_splitter)
        self.code_editor.setObjectName(u"code_editor")
        self.code_editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.code_splitter.addWidget(self.code_editor)
        self.result_window = QTextBrowser(self.code_splitter)
        self.result_window.setObjectName(u"result_window")
        self.result_window.setMinimumSize(QSize(0, 0))
        self.code_splitter.addWidget(self.result_window)

        self.verticalLayout.addWidget(self.code_splitter)

        MainWindow.setCentralWidget(self.centralwidget)
        self.menubar = QMenuBar(MainWindow)
        self.menubar.setObjectName(u"menubar")
        self.file_menu = QMenu(self.menubar)
        self.file_menu.setObjectName(u"file_menu")
        self.verify_menu = QMenu(self.menubar)
        self.verify_menu.setObjectName(u"verify_menu")
        MainWindow.setMenuBar(self.menubar)
        self.statusbar = QStatusBar(MainWindow)
        self.statusbar.setObjectName(u"statusbar")
        MainWindow.setStatusBar(self.statusbar)

        self.menubar.addAction(self.file_menu.menuAction())
        self.menubar.addAction(self.verify_menu.menuAction())
        self.file_menu.addAction(self.action_open)
        self.file_menu.addAction(self.action_save_as)
        self.file_menu.addAction(self.action_quit)
        self.verify_menu.addAction(self.action_verify)
        self.verify_menu.addAction(self.action_zoomin)
        self.verify_menu.addAction(self.action_zoomout)

        self.retranslateUi(MainWindow)

        QMetaObject.connectSlotsByName(MainWindow)
    # setupUi

    def retranslateUi(self, MainWindow):
        MainWindow.setWindowTitle(QCoreApplication.translate("MainWindow", u"\u0412\u0435\u0440\u0438\u0444\u0438\u043a\u0430\u0442\u043e\u0440 \u043f\u0440\u043e\u0433\u0440\u0430\u043c\u043c", None))
        self.action_open.setText(QCoreApplication.translate("MainWindow", u"\u041e\u0442\u043a\u0440\u044b\u0442\u044c", None))
#if QT_CONFIG(shortcut)
        self.action_open.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+O", None))
#endif // QT_CONFIG(shortcut)
        self.action_save_as.setText(QCoreApplication.translate("MainWindow", u"\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043a\u0430\u043a", None))
#if QT_CONFIG(shortcut)
        self.action_save_as.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+S", None))
#endif // QT_CONFIG(shortcut)
        self.action_verify.setText(QCoreApplication.translate("MainWindow", u"\u0412\u0435\u0440\u0438\u0444\u0438\u0446\u0438\u0440\u043e\u0432\u0430\u0442\u044c", None))
#if QT_CONFIG(shortcut)
        self.action_verify.setShortcut(QCoreApplication.translate("MainWindow", u"F5", None))
#endif // QT_CONFIG(shortcut)
        self.action_quit.setText(QCoreApplication.translate("MainWindow", u"\u0412\u044b\u0439\u0442\u0438", None))
#if QT_CONFIG(shortcut)
        self.action_quit.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+Q", None))
#endif // QT_CONFIG(shortcut)
        self.action_zoomin.setText(QCoreApplication.translate("MainWindow", u"\u0423\u0432\u0435\u043b\u0438\u0447\u0438\u0442\u044c", None))
#if QT_CONFIG(shortcut)
        self.action_zoomin.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+=", None))
#endif // QT_CONFIG(shortcut)
        self.action_zoomout.setText(QCoreApplication.translate("MainWindow", u"\u041e\u0442\u0434\u0430\u043b\u0438\u0442\u044c", None))
#if QT_CONFIG(shortcut)
        self.action_zoomout.setShortcut(QCoreApplication.translate("MainWindow", u"Ctrl+-", None))
#endif // QT_CONFIG(shortcut)
        self.open_btn.setText(QCoreApplication.translate("MainWindow", u"\u041e\u0442\u043a\u0440\u044b\u0442\u044c", None))
        self.save_btn.setText(QCoreApplication.translate("MainWindow", u"\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u043a\u0430\u043a", None))
        self.verify_btn.setText(QCoreApplication.translate("MainWindow", u"\u0412\u0435\u0440\u0438\u0444\u0438\u0446\u0438\u0440\u043e\u0432\u0430\u0442\u044c", None))
        self.code_editor.setPlainText("")
        self.code_editor.setPlaceholderText(QCoreApplication.translate("MainWindow", u"\u0412\u0432\u0435\u0434\u0438\u0442\u0435 \u043a\u043e\u0434 \u043f\u0440\u043e\u0433\u0440\u0430\u043c\u043c\u044b...", None))
        self.result_window.setHtml(QCoreApplication.translate("MainWindow", u"<!DOCTYPE HTML PUBLIC \"-//W3C//DTD HTML 4.0//EN\" \"http://www.w3.org/TR/REC-html40/strict.dtd\">\n"
"<html><head><meta name=\"qrichtext\" content=\"1\" /><meta charset=\"utf-8\" /><style type=\"text/css\">\n"
"p, li { white-space: pre-wrap; }\n"
"hr { height: 1px; border-width: 0; }\n"
"li.unchecked::marker { content: \"\\2610\"; }\n"
"li.checked::marker { content: \"\\2612\"; }\n"
"</style></head><body style=\" font-family:'Adwaita Sans'; font-size:11pt; font-weight:400; font-style:normal;\">\n"
"<p style=\"-qt-paragraph-type:empty; margin-top:0px; margin-bottom:0px; margin-left:0px; margin-right:0px; -qt-block-indent:0; text-indent:0px;\"><br /></p></body></html>", None))
        self.file_menu.setTitle(QCoreApplication.translate("MainWindow", u"\u0424\u0430\u0439\u043b", None))
        self.verify_menu.setTitle(QCoreApplication.translate("MainWindow", u"\u0412\u0435\u0440\u0438\u0444\u0438\u043a\u0430\u0442\u043e\u0440", None))
    # retranslateUi

