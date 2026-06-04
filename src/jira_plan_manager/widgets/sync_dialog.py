from __future__ import annotations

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


class SyncDialog(QDialog):
    def __init__(
        self, changes: list[PendingChange], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Confirm Upload")
        self.setMinimumSize(700, 400)

        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(f"{len(changes)} pending change(s) will be pushed to Jira:")
        )

        table = QTableWidget(len(changes), 4)
        table.setHorizontalHeaderLabels(["Key", "Type", "Summary", "Details"])
        table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)

        for row, change in enumerate(changes):
            table.setItem(row, 0, QTableWidgetItem(change.issue.key))
            table.setItem(row, 1, QTableWidgetItem(change.change_type.name))
            table.setItem(row, 2, QTableWidgetItem(change.issue.summary))
            details = self._details(change)
            table.setItem(row, 3, QTableWidgetItem(details))

        layout.addWidget(table)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _details(self, change: PendingChange) -> str:
        if change.change_type == ChangeType.CREATED:
            return f"New {change.issue.issue_type} under {change.issue.parent_key}"
        if change.change_type == ChangeType.EDITED:
            fields = list(change.changed_fields.keys())
            return f"Changed: {', '.join(fields)}" if fields else "No field changes"
        return "Will be deleted"
