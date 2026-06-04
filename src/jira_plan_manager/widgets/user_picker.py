from __future__ import annotations

from PyQt6.QtCore import QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QCompleter,
    QHBoxLayout,
    QLineEdit,
    QSizePolicy,
    QWidget,
)
from PyQt6.QtCore import Qt, QStringListModel


class UserPicker(QWidget):
    user_changed = pyqtSignal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._edit = QLineEdit()
        self._edit.setPlaceholderText("Type to search users...")
        layout.addWidget(self._edit)

        self._search_func = None
        self._users: list[dict] = []
        self._suppressing = False
        self._model = QStringListModel()
        self._completer = QCompleter()
        self._completer.setModel(self._model)
        self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._completer.setFilterMode(Qt.MatchFlag.MatchContains)
        self._completer.activated.connect(self._on_selected)
        self._edit.setCompleter(self._completer)

        self._debounce = QTimer()
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(300)
        self._debounce.timeout.connect(self._do_search)

        self._edit.textChanged.connect(self._on_text_changed)

    def set_search_func(self, func) -> None:
        self._search_func = func

    def set_user(self, user: dict | None) -> None:
        self._suppressing = True
        if user:
            display = user.get("displayName", user.get("name", ""))
            self._edit.setText(display)
            self._edit.setStyleSheet("")
        else:
            self._edit.setText("Unassigned")
            self._edit.setStyleSheet("color: gray; font-style: italic;")
        self._suppressing = False

    def _on_text_changed(self, text: str) -> None:
        if self._suppressing:
            return
        if not self._edit.hasFocus():
            return
        self._edit.setStyleSheet("")
        if text == "Unassigned":
            self._suppressing = True
            self._edit.clear()
            self._suppressing = False
            return
        if len(text) >= 2:
            self._debounce.start()

    def _do_search(self) -> None:
        query = self._edit.text()
        if not query or len(query) < 2 or not self._search_func:
            return
        self._users = self._search_func(query)
        display_names = [
            self._format_user(u) for u in self._users
        ]
        self._model.setStringList(display_names)
        self._completer.complete()

    def _on_selected(self, text: str) -> None:
        for user in self._users:
            if self._format_user(user) == text:
                self.user_changed.emit({"name": user.get("name", "")})
                return

    def _format_user(self, user: dict) -> str:
        display = user.get("displayName", "")
        name = user.get("name", "")
        if display and name:
            return f"{display} ({name})"
        return display or name
