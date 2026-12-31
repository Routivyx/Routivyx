"""First-run choice, before importing localized UI definitions."""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout


class LanguagePicker(QDialog):
    def __init__(self, icon):
        super().__init__()
        self.language = None
        self.setWindowTitle("Routivyx")
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.setStyleSheet("""
            QDialog { background: #09111f; }
            QLabel { color: #f2f6ff; font: 600 16px 'Segoe UI'; }
            QPushButton { color: #55eed7; background: #112b34; border: 1px solid #297675;
                          border-radius: 9px; padding: 12px; font: 600 15px 'Segoe UI'; }
            QPushButton:hover, QPushButton:focus { border: 2px solid #55eed7; }
        """)
        column = QVBoxLayout(self)
        column.setContentsMargins(32, 28, 32, 32)
        column.setSpacing(20)
        logo = QLabel()
        logo.setPixmap(QPixmap(icon).scaledToWidth(58, Qt.TransformationMode.SmoothTransformation))
        column.addWidget(logo, alignment=Qt.AlignmentFlag.AlignCenter)
        title = QLabel("Choose a language   ·   انتخاب زبان")
        column.addWidget(title, alignment=Qt.AlignmentFlag.AlignCenter)
        row = QHBoxLayout()
        for name, code in (("English", "en"), ("فارسی", "fa")):
            button = QPushButton(name)
            button.setMinimumWidth(145)
            button.clicked.connect(lambda _, lang=code: self.choose(lang))
            row.addWidget(button)
        column.addLayout(row)

    def choose(self, language):
        self.language = language
        self.accept()
