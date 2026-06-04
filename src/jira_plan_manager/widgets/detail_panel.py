from __future__ import annotations

import webbrowser

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..models.issue import Issue
from ..services.jira_service import JiraService
from .user_picker import UserPicker


class DetailPanel(QWidget):
    field_changed = pyqtSignal(str, str, object)
    summary_changed = pyqtSignal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)

        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._layout.addWidget(self._scroll)

        self._content: QWidget | None = None
        self._form: QFormLayout | None = None
        self._current_key: str | None = None
        self._field_widgets: dict[str, QWidget] = {}
        self._summary_edit: QLineEdit | None = None
        self._base_url: str = ""
        self._field_names: dict[str, str] = {}
        self._field_types: dict[str, str] = {}
        self._field_custom_types: dict[str, str] = {}
        self._required_fields: dict[str, set[str]] = {}
        self._user_search_func = None

    def set_base_url(self, url: str) -> None:
        self._base_url = url.rstrip("/")
        if self._base_url and not self._base_url.startswith(("http://", "https://")):
            self._base_url = "https://" + self._base_url

    def set_field_names(self, names: dict[str, str]) -> None:
        self._field_names = names

    def set_field_types(self, types: dict[str, str]) -> None:
        self._field_types = types

    def set_field_custom_types(self, custom_types: dict[str, str]) -> None:
        self._field_custom_types = custom_types

    def set_required_fields(self, required: dict[str, set[str]]) -> None:
        self._required_fields = required

    def set_user_search_func(self, func) -> None:
        self._user_search_func = func

    def show_issue(
        self,
        issue: Issue,
        editable_fields: list[str],
        allowed_values: dict[str, list[dict]] | None = None,
    ) -> None:
        self._current_key = issue.key
        self._rebuild_form()

        key_row = QWidget()
        key_row.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        key_layout = QHBoxLayout(key_row)
        key_layout.setContentsMargins(0, 0, 0, 0)
        key_label = QLabel(issue.key)
        key_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        key_layout.addWidget(key_label)
        open_btn = QPushButton("Open in Browser")
        open_btn.setMaximumWidth(120)
        open_btn.clicked.connect(lambda: self._open_in_browser(issue.key))
        key_layout.addWidget(open_btn)
        key_layout.addStretch()
        self._form.addRow("Key:", key_row)

        type_label = QLabel(issue.issue_type)
        type_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self._form.addRow("Type:", type_label)

        self._summary_edit = QLineEdit(issue.summary)
        self._summary_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._summary_edit.editingFinished.connect(self._on_summary_changed)
        self._form.addRow("Summary:", self._summary_edit)

        avs = allowed_values or {}
        type_required = self._required_fields.get(issue.issue_type, set())
        for field_id in editable_fields:
            value = issue.fields.get(field_id, "")
            display_value = self._format_value(value)
            label_text = self._field_names.get(field_id, field_id)
            is_required = field_id in type_required
            label_suffix = " *:" if is_required else ":"
            field_label = QLabel(f"{label_text}{label_suffix}")
            field_label.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
            if is_required:
                field_label.setStyleSheet("font-weight: bold;")
            if field_id != label_text:
                field_label.setToolTip(field_id)
            field_type = self._field_types.get(field_id, "")
            field_avs = avs.get(field_id, [])
            if field_type == "user" and self._user_search_func:
                widget = UserPicker()
                widget.set_search_func(self._user_search_func)
                widget.set_user(value if isinstance(value, dict) else None)
                widget.user_changed.connect(
                    lambda val, fn=field_id: self._on_user_changed(fn, val)
                )
            elif field_avs:
                widget = QComboBox()
                widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                widget.addItem("(None)", None)
                for av in field_avs:
                    widget.addItem(av.get("name", ""), av)
                current_name = self._format_value(value)
                if current_name:
                    idx = widget.findText(current_name)
                    if idx >= 0:
                        widget.setCurrentIndex(idx)
                widget.currentIndexChanged.connect(
                    lambda _idx, fn=field_id, w=widget: self._on_combo_changed(fn, w)
                )
            elif self._is_multiline_field(field_id, label_text, display_value):
                widget = QTextEdit()
                widget.setPlainText(display_value)
                widget.setMinimumHeight(5 * widget.fontMetrics().lineSpacing() + 10)
                widget.textChanged.connect(
                    lambda fn=field_id, w=widget: self._on_field_changed(fn, w)
                )
            else:
                widget = QLineEdit(display_value)
                widget.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                widget.editingFinished.connect(
                    lambda fn=field_id, w=widget: self._on_field_changed(fn, w)
                )
            self._form.addRow(field_label, widget)
            self._field_widgets[field_id] = widget

        self._form.addItem(
            QSpacerItem(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        )

    def clear(self) -> None:
        self._current_key = None
        self._rebuild_form()

    def _rebuild_form(self) -> None:
        if self._content:
            self._content.deleteLater()
        self._content = QWidget()
        self._form = QFormLayout(self._content)
        self._scroll.setWidget(self._content)
        self._field_widgets.clear()
        self._summary_edit = None

    def _on_summary_changed(self) -> None:
        if self._current_key and self._summary_edit:
            self.summary_changed.emit(self._current_key, self._summary_edit.text())

    def _on_field_changed(self, field_name: str, widget: QWidget) -> None:
        if not self._current_key:
            return
        if isinstance(widget, QTextEdit):
            value = widget.toPlainText()
        else:
            value = widget.text()
        self.field_changed.emit(self._current_key, field_name, value)

    def _on_combo_changed(self, field_name: str, widget: QComboBox) -> None:
        if not self._current_key:
            return
        data = widget.currentData()
        if data is None:
            self.field_changed.emit(self._current_key, field_name, None)
            return
        field_type = self._field_types.get(field_name, "")
        custom_type = self._field_custom_types.get(field_name, "")
        if "sprint" in custom_type.lower():
            value = int(data["id"]) if data.get("id") else None
        elif field_type == "option":
            value = {"value": data["id"]} if data.get("id") else None
        elif data.get("id"):
            value = {"id": data["id"]}
        else:
            value = widget.currentText()
        self.field_changed.emit(self._current_key, field_name, value)

    def _on_user_changed(self, field_name: str, value: object) -> None:
        if not self._current_key:
            return
        self.field_changed.emit(self._current_key, field_name, value)

    MULTILINE_FIELDS = {"description"}
    MULTILINE_KEYWORDS = {"description", "acceptance criteria", "comment", "notes"}

    def _is_multiline_field(self, field_id: str, label: str, value: str) -> bool:
        if field_id in self.MULTILINE_FIELDS:
            return True
        if label.lower() in self.MULTILINE_KEYWORDS:
            return True
        if len(value) > 100 or "\n" in value:
            return True
        return False

    def _open_in_browser(self, key: str) -> None:
        if self._base_url:
            webbrowser.open(f"{self._base_url}/browse/{key}")

    def _format_value(self, value: object) -> str:
        if value is None:
            return ""
        if isinstance(value, dict):
            return value.get("displayName", value.get("value", value.get("name", value.get("key", str(value)))))
        if isinstance(value, list):
            if value and isinstance(value[0], str) and "Sprint@" in value[0]:
                parsed = JiraService.parse_sprint_string(value[0])
                return parsed.get("name", value[0])
            return ", ".join(self._format_value(v) for v in value)
        return str(value)
