from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class DefaultsDialog(QDialog):
    def __init__(
        self,
        field_ids: list[str],
        field_names: dict[str, str],
        allowed_values: dict[str, list[dict]],
        current_defaults: dict[str, object],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Default Field Values")
        self.setMinimumSize(500, 400)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Check fields to apply a default value when creating new issues:"))

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        self._form = QFormLayout(content)
        scroll.setWidget(content)
        layout.addWidget(scroll)

        self._checkboxes: dict[str, QCheckBox] = {}
        self._widgets: dict[str, QWidget] = {}

        for fid in field_ids:
            name = field_names.get(fid, fid)
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)

            cb = QCheckBox()
            cb.setChecked(fid in current_defaults)
            self._checkboxes[fid] = cb
            row_layout.addWidget(cb)

            avs = allowed_values.get(fid, [])
            if avs:
                widget = QComboBox()
                for av in avs:
                    widget.addItem(av.get("name", ""), av)
                current = current_defaults.get(fid, "")
                if isinstance(current, str):
                    idx = widget.findText(current)
                    if idx >= 0:
                        widget.setCurrentIndex(idx)
            else:
                widget = QLineEdit()
                current = current_defaults.get(fid, "")
                widget.setText(str(current) if current else "")

            self._widgets[fid] = widget
            row_layout.addWidget(widget)

            label = QLabel(f"{name}:")
            if fid != name:
                label.setToolTip(fid)
            self._form.addRow(label, row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @property
    def defaults(self) -> dict[str, object]:
        result = {}
        for fid, cb in self._checkboxes.items():
            if not cb.isChecked():
                continue
            widget = self._widgets[fid]
            if isinstance(widget, QComboBox):
                data = widget.currentData()
                if data:
                    result[fid] = data.get("name", "")
                else:
                    result[fid] = widget.currentText()
            else:
                result[fid] = widget.text()
        return result
