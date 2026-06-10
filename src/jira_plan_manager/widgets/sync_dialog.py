from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..models.issue import ChangeType, PendingChange

_COLOR_CHANGED = QColor(0, 100, 0)
_COLOR_UNCHANGED = QColor(160, 160, 160)


class ChangeDetailDialog(QDialog):
    def __init__(
        self,
        change: PendingChange,
        field_names: dict[str, str],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"Changes — {change.issue.key}")
        self.setMinimumSize(500, 300)

        layout = QVBoxLayout(self)

        if change.change_type == ChangeType.CREATED:
            layout.addWidget(QLabel(
                f"New {change.issue.issue_type} under {change.issue.parent_key}"
            ))
            table = QTableWidget(len(change.issue.fields) + 1, 2)
            table.setHorizontalHeaderLabels(["Field", "Value"])
            table.setItem(0, 0, QTableWidgetItem("summary"))
            table.setItem(0, 1, QTableWidgetItem(change.issue.summary))
            for row, (k, v) in enumerate(change.issue.fields.items(), start=1):
                table.setItem(row, 0, QTableWidgetItem(self._field_label(k, field_names)))
                table.setItem(row, 1, QTableWidgetItem(str(v)))
        elif change.change_type == ChangeType.EDITED:
            changed = change.changed_fields
            all_fields = ["summary"] + list(change.issue.fields.keys())
            seen: set[str] = set()
            unique_fields: list[str] = []
            for f in all_fields:
                if f not in seen:
                    seen.add(f)
                    unique_fields.append(f)

            table = QTableWidget(len(unique_fields), 3)
            table.setHorizontalHeaderLabels(["Field", "Old Value", "New Value"])
            bold = QFont()
            bold.setBold(True)

            for row, field_name in enumerate(unique_fields):
                is_changed = field_name in changed
                old_val = (
                    change.original_summary
                    if field_name == "summary"
                    else change.original_fields.get(field_name, "")
                )
                new_val = (
                    change.issue.summary
                    if field_name == "summary"
                    else change.issue.fields.get(field_name, "")
                )
                items = [
                    QTableWidgetItem(self._field_label(field_name, field_names)),
                    QTableWidgetItem(str(old_val)),
                    QTableWidgetItem(str(new_val)),
                ]
                for item in items:
                    if is_changed:
                        item.setForeground(_COLOR_CHANGED)
                        item.setFont(bold)
                    else:
                        item.setForeground(_COLOR_UNCHANGED)
                for col, item in enumerate(items):
                    table.setItem(row, col, item)
        else:
            layout.addWidget(QLabel("This issue will be deleted."))
            table = None

        if table:
            table.setWordWrap(True)
            table.setTextElideMode(Qt.TextElideMode.ElideNone)
            table.horizontalHeader().setSectionResizeMode(
                QHeaderView.ResizeMode.Stretch
            )
            table.verticalHeader().setSectionResizeMode(
                QHeaderView.ResizeMode.ResizeToContents
            )
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            layout.addWidget(table)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def _field_label(field_id: str, field_names: dict[str, str]) -> str:
        name = field_names.get(field_id)
        if name and name != field_id:
            return f"{name} ({field_id})"
        return field_id


class SyncDialog(QDialog):
    def __init__(
        self,
        changes: list[PendingChange],
        field_names: dict[str, str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Confirm Upload")
        self.setMinimumSize(700, 400)
        self._changes = changes
        self._field_names = field_names or {}

        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(f"{len(changes)} pending change(s) will be pushed to Jira:")
        )

        self._table = QTableWidget(len(changes), 4)
        self._table.setHorizontalHeaderLabels(["Key", "Type", "Summary", "Details"])
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.cellDoubleClicked.connect(self._on_double_click)

        for row, change in enumerate(changes):
            self._table.setItem(row, 0, QTableWidgetItem(change.issue.key))
            self._table.setItem(row, 1, QTableWidgetItem(change.change_type.name))
            self._table.setItem(row, 2, QTableWidgetItem(change.issue.summary))
            details = self._details(change)
            self._table.setItem(row, 3, QTableWidgetItem(details))

        layout.addWidget(self._table)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_double_click(self, row: int, _column: int) -> None:
        if 0 <= row < len(self._changes):
            dlg = ChangeDetailDialog(self._changes[row], self._field_names, self)
            dlg.exec()

    def _details(self, change: PendingChange) -> str:
        if change.change_type == ChangeType.CREATED:
            return f"New {change.issue.issue_type} under {change.issue.parent_key}"
        if change.change_type == ChangeType.EDITED:
            fields = list(change.changed_fields.keys())
            return f"Changed: {', '.join(fields)}" if fields else "No field changes"
        return "Will be deleted"
