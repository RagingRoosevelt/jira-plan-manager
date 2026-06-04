from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QMenu,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..models.issue import Issue


class TreePanel(QWidget):
    issue_selected = pyqtSignal(str)
    create_child_requested = pyqtSignal(str)
    delete_requested = pyqtSignal(str)
    refresh_requested = pyqtSignal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._tree = QTreeWidget()
        self._tree.setHeaderLabels(["Key", "Summary"])
        self._tree.setColumnWidth(0, 120)
        self._tree.itemSelectionChanged.connect(self._on_selection_changed)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self._tree)

        self._key_to_item: dict[str, QTreeWidgetItem] = {}

    def load_issues(self, issues: list[Issue]) -> None:
        self._tree.clear()
        self._key_to_item.clear()
        for issue in issues:
            self._add_issue_item(issue, None)

    def _add_issue_item(
        self, issue: Issue, parent_item: QTreeWidgetItem | None
    ) -> None:
        item = QTreeWidgetItem()
        item.setText(0, issue.key)
        item.setText(1, issue.summary)
        item.setData(0, 256, issue.key)
        if parent_item:
            parent_item.addChild(item)
        else:
            self._tree.addTopLevelItem(item)
        self._key_to_item[issue.key] = item
        for child in issue.children:
            self._add_issue_item(child, item)

    def add_child_item(self, child: Issue, parent_key: str) -> None:
        parent_item = self._key_to_item.get(parent_key)
        if parent_item:
            self._add_issue_item(child, parent_item)
            parent_item.setExpanded(True)

    def refresh_item(self, issue: Issue) -> None:
        if item := self._key_to_item.get(issue.key):
            item.setText(1, issue.summary)

    def _on_selection_changed(self) -> None:
        items = self._tree.selectedItems()
        if items:
            key = items[0].data(0, 256)
            if key:
                self.issue_selected.emit(key)

    def _on_context_menu(self, pos) -> None:
        item = self._tree.itemAt(pos)
        if not item:
            return
        key = item.data(0, 256)
        menu = QMenu(self)
        refresh_action = menu.addAction("Refresh from Jira")
        create_action = menu.addAction("Create Child Issue")
        delete_action = menu.addAction("Delete")
        action = menu.exec(self._tree.viewport().mapToGlobal(pos))
        if action == refresh_action:
            self.refresh_requested.emit(key)
        elif action == create_action:
            self.create_child_requested.emit(key)
        elif action == delete_action:
            self.delete_requested.emit(key)
