from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QDialog,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)


class ProgressDialog(QDialog):
    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setFixedSize(350, 120)
        self.setWindowFlags(
            self.windowFlags() & ~Qt.WindowType.WindowCloseButtonHint
        )

        layout = QVBoxLayout(self)
        self._spinner = QProgressBar()
        self._spinner.setRange(0, 0)
        layout.addWidget(self._spinner)

        self._key_label = QLabel("")
        self._key_label.setStyleSheet("font-weight: bold;")
        layout.addWidget(self._key_label)

        self._summary_label = QLabel("")
        self._summary_label.setWordWrap(True)
        layout.addWidget(self._summary_label)

    def set_issue(self, key: str, summary: str) -> None:
        self._key_label.setText(key)
        self._summary_label.setText(summary)

    def set_status(self, text: str) -> None:
        self._key_label.setText(text)
        self._summary_label.setText("")
