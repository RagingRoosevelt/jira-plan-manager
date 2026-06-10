from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QByteArray, QSettings
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from ..models.config import AppConfig
from ..services.config_service import ConfigService
from ..services.import_export_service import ImportExportService
from ..services.jira_service import JiraService
from ..services.pending_storage import PendingStorage
from ..services.state_service import StateService
from .defaults_dialog import DefaultsDialog
from .detail_panel import DetailPanel
from .progress_dialog import ProgressDialog
from .setup_wizard import SetupWizard
from .sync_dialog import SyncDialog
from .tree_panel import TreePanel
from .workers import RefreshWorker, UploadWorker


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Jira Plan Manager")
        self.resize(1200, 700)

        self._config_service = ConfigService()
        self._state = StateService()
        self._import_export = ImportExportService()
        self._pending_storage = PendingStorage()
        self._jira: JiraService | None = None
        self._config: AppConfig | None = None

        self._setup_ui()
        self._setup_menu()
        self._restore_ui_state()

        from PyQt6.QtCore import QTimer
        QTimer.singleShot(0, self._load_config)

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(4, 4, 4, 4)

        toolbar = QHBoxLayout()
        self._menu_btn = QPushButton("Menu")
        self._menu_btn.clicked.connect(self._show_menu)
        toolbar.addWidget(self._menu_btn)
        toolbar.addWidget(QLabel("Query:"))
        self._query_combo = QComboBox()
        self._query_combo.setMinimumContentsLength(30)
        self._query_combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self._query_combo.currentIndexChanged.connect(self._on_query_changed)
        toolbar.addWidget(self._query_combo)
        self._refresh_btn = QPushButton("Refresh from Jira")
        self._refresh_btn.clicked.connect(self._refresh)
        self._upload_btn = QPushButton("Upload Changes")
        self._upload_btn.clicked.connect(self._upload)
        self._defaults_btn = QPushButton("Defaults")
        self._defaults_btn.clicked.connect(self._open_defaults)
        toolbar.addWidget(self._refresh_btn)
        toolbar.addWidget(self._upload_btn)
        toolbar.addWidget(self._defaults_btn)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        self._splitter = QSplitter()
        self._tree_panel = TreePanel()
        self._detail_panel = DetailPanel()
        self._splitter.addWidget(self._tree_panel)
        self._splitter.addWidget(self._detail_panel)
        self._splitter.setSizes([350, 850])
        layout.addWidget(self._splitter)

        self._tree_panel.issue_selected.connect(self._on_issue_selected)
        self._tree_panel.create_child_requested.connect(self._on_create_child)
        self._tree_panel.delete_requested.connect(self._on_delete)
        self._tree_panel.refresh_requested.connect(self._on_refresh_single)
        self._detail_panel.field_changed.connect(self._on_field_changed)
        self._detail_panel.summary_changed.connect(self._on_summary_changed)

    def _setup_menu(self) -> None:
        self.menuBar().hide()

    def _show_menu(self) -> None:
        menu = QMenu(self)
        menu.addAction("Import CSV...", self._import_csv)
        menu.addAction("Import XLSX...", self._import_xlsx)
        menu.addAction("Export CSV...", self._export_csv)
        menu.addAction("Export XLSX...", self._export_xlsx)
        menu.addSeparator()
        menu.addAction("Settings...", self._open_settings)
        menu.addSeparator()
        menu.addAction("Exit", self.close)
        menu.exec(self._menu_btn.mapToGlobal(self._menu_btn.rect().bottomLeft()))

    def _restore_ui_state(self) -> None:
        settings = QSettings("JiraPlanManager", "JiraPlanManager")
        geometry = settings.value("geometry")
        if geometry:
            self.restoreGeometry(geometry)
        splitter_state = settings.value("splitter")
        if splitter_state:
            self._splitter.restoreState(splitter_state)
        tree_col0 = settings.value("tree_col0_width")
        if tree_col0:
            self._tree_panel._tree.setColumnWidth(0, int(tree_col0))

    def _save_ui_state(self) -> None:
        settings = QSettings("JiraPlanManager", "JiraPlanManager")
        settings.setValue("geometry", self.saveGeometry())
        settings.setValue("splitter", self._splitter.saveState())
        settings.setValue("tree_col0_width", self._tree_panel._tree.columnWidth(0))

    def closeEvent(self, event) -> None:
        self._save_ui_state()
        self._pending_storage.save(self._state.pending_changes)
        super().closeEvent(event)

    def _load_config(self) -> None:
        if not self._config_service.config_exists:
            self._run_wizard()
        else:
            self._config = self._config_service.load()
            if self._config_is_usable():
                self._detail_panel.set_base_url(self._config.server.url)
                self._jira = JiraService(self._config)
                self._jira.load_field_names()
                self._load_field_metadata()
                self._jira.load_required_fields(self._config.project_key)
                self._detail_panel.set_field_names(self._jira.field_names)
                self._detail_panel.set_field_types(self._jira.field_types)
                self._detail_panel.set_field_custom_types(self._jira.field_custom_types)
                self._detail_panel.set_required_fields(self._jira.required_fields)
                self._detail_panel.set_user_search_func(self._jira.search_users)
                self._populate_query_combo()
                self._refresh()
            else:
                self._run_wizard()

    def _config_is_usable(self) -> bool:
        if not self._config:
            return False
        return bool(self._config.server.url and self._config.project_key and self._config.queries)

    def _run_wizard(self) -> None:
        wizard = SetupWizard(self, config=self._config)
        wizard.set_config_service(self._config_service)
        if self._jira:
            wizard._order_page.set_field_names(self._jira.field_names)
        if wizard.exec():
            self._config = wizard.config
            self._config_service.save(self._config)
            self._detail_panel.set_base_url(self._config.server.url)
            self._jira = JiraService(self._config)
            self._jira.load_field_names()
            self._load_field_metadata()
            self._jira.load_required_fields(self._config.project_key)
            self._detail_panel.set_field_names(self._jira.field_names)
            self._detail_panel.set_field_types(self._jira.field_types)
            self._detail_panel.set_field_custom_types(self._jira.field_custom_types)
            self._detail_panel.set_required_fields(self._jira.required_fields)
            self._detail_panel.set_user_search_func(self._jira.search_users)
            self._populate_query_combo()
            self._refresh()

    def _populate_query_combo(self) -> None:
        self._query_combo.blockSignals(True)
        self._query_combo.clear()
        if self._config:
            for q in self._config.queries:
                self._query_combo.addItem(q.name or q.jql[:40])
            self._query_combo.setCurrentIndex(self._config.active_query_index)
        self._query_combo.blockSignals(False)

    def _on_query_changed(self, index: int) -> None:
        if not self._config or index < 0:
            return
        self._config.active_query_index = index
        self._config_service.save(self._config)
        self._refresh()

    def _load_field_metadata(self) -> None:
        if not self._jira or not self._config:
            return
        if self._config.project_key:
            self._jira.load_field_metadata(self._config.project_key, self._config.jql_query)

    def _refresh(self) -> None:
        if not self._jira or not self._config:
            return
        self._refresh_btn.setEnabled(False)
        self._upload_btn.setEnabled(False)

        self._progress = ProgressDialog("Refreshing from Jira", self)
        self._progress.set_status("Fetching issues...")

        self._refresh_worker = RefreshWorker(self._jira, self._config.jql_query)
        self._refresh_worker.progress.connect(self._progress.set_issue)
        self._refresh_worker.finished_ok.connect(self._on_refresh_done)
        self._refresh_worker.finished_err.connect(self._on_refresh_error)
        self._refresh_worker.start()
        self._progress.show()

    def _on_refresh_done(self, issues: list) -> None:
        self._progress.close()
        self._refresh_btn.setEnabled(True)
        self._upload_btn.setEnabled(True)
        self._state.load_issues(issues)
        self._restore_pending_changes()
        self._tree_panel.load_issues(self._state.get_root_issues())
        self._detail_panel.clear()

    def _restore_pending_changes(self) -> None:
        saved = self._pending_storage.load()
        if not saved:
            return
        from ..models.issue import ChangeType
        for change in saved:
            key = change.issue.key
            if change.change_type == ChangeType.CREATED:
                if key not in self._state.issues:
                    parent_key = change.issue.parent_key
                    if parent_key and parent_key in self._state.issues:
                        parent = self._state.issues[parent_key]
                        parent.children.append(change.issue)
                    self._state.issues[key] = change.issue
                    self._state._pending[key] = change
            elif change.change_type == ChangeType.EDITED:
                if key in self._state.issues:
                    issue = self._state.issues[key]
                    issue.summary = change.issue.summary
                    issue.fields.update(change.issue.fields)
                    self._state._pending[key] = change
                    change.issue = issue
            elif change.change_type == ChangeType.DELETED:
                if key in self._state.issues:
                    self._state._pending[key] = change
                    change.issue = self._state.issues[key]
        self._pending_storage.save([])

    def _on_refresh_error(self, error: str) -> None:
        self._progress.close()
        self._refresh_btn.setEnabled(True)
        self._upload_btn.setEnabled(True)
        QMessageBox.critical(self, "Error", f"Failed to fetch issues:\n{error}")

    def _on_issue_selected(self, key: str) -> None:
        if key == self._detail_panel._current_key:
            return
        issue = self._state.issues.get(key)
        if not issue or not self._config:
            return
        type_fields = set(self._config.selected_fields.get(issue.issue_type, []))
        if self._config.field_order:
            fields = [f for f in self._config.field_order if f in type_fields]
            fields += [f for f in type_fields if f not in self._config.field_order]
        else:
            fields = list(type_fields)
        avs = None
        if self._jira:
            avs = self._jira.field_allowed_values.get(issue.issue_type)
        self._detail_panel.show_issue(issue, fields, avs)

    def _on_field_changed(self, key: str, field_name: str, value: object) -> None:
        self._state.edit_field(key, field_name, value)

    def _on_summary_changed(self, key: str, summary: str) -> None:
        self._state.edit_summary(key, summary)
        issue = self._state.issues.get(key)
        if issue:
            self._tree_panel.refresh_item(issue)

    def _on_create_child(self, parent_key: str) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Create Child Issue")
        form = QFormLayout(dialog)

        issue_types = list(self._config.selected_fields.keys()) if self._config else ["Task"]
        type_combo = QComboBox()
        type_combo.addItems(issue_types)
        last = getattr(self, "_last_create_type", "")
        if last and last in issue_types:
            type_combo.setCurrentText(last)
        form.addRow("Issue Type:", type_combo)

        summary_edit = QLineEdit()
        summary_edit.setMinimumWidth(300)
        form.addRow("Summary:", summary_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)

        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        summary = summary_edit.text().strip()
        issue_type = type_combo.currentText()
        if not summary:
            return
        self._last_create_type = issue_type
        child = self._state.create_child(parent_key, issue_type, summary)
        if self._config:
            pref = None
            for lp in self._config.link_preferences:
                if lp.issue_type == issue_type:
                    pref = lp
                    break
            if pref and pref.strategy.name == "EPIC_LINK":
                child.fields[pref.link_field] = parent_key
            if self._config.default_field_values:
                type_fields = set(self._config.selected_fields.get(issue_type, []))
                for fid, val in self._config.default_field_values.items():
                    if fid in type_fields:
                        child.fields[fid] = val
        self._tree_panel.add_child_item(child, parent_key)

    def _on_delete(self, key: str) -> None:
        reply = QMessageBox.question(
            self,
            "Delete Issue",
            f"Mark {key} for deletion?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            was_new = key.startswith("NEW-")
            self._state.mark_deleted(key)
            if was_new:
                if item := self._tree_panel._key_to_item.get(key):
                    parent_item = item.parent()
                    if parent_item:
                        parent_item.removeChild(item)
                    else:
                        idx = self._tree_panel._tree.indexOfTopLevelItem(item)
                        if idx >= 0:
                            self._tree_panel._tree.takeTopLevelItem(idx)
                    del self._tree_panel._key_to_item[key]
            else:
                if item := self._tree_panel._key_to_item.get(key):
                    font = item.font(0)
                    font.setStrikeOut(True)
                    item.setFont(0, font)
                    item.setFont(1, font)
            if self._detail_panel._current_key == key:
                self._detail_panel.clear()

    def _on_refresh_single(self, key: str) -> None:
        if not self._jira or key.startswith("NEW-"):
            return
        try:
            issues = self._jira.fetch_issues_by_keys([key])
            if issues:
                issue = issues[0]
                existing = self._state.issues.get(key)
                if existing:
                    existing.summary = issue.summary
                    existing.fields = issue.fields
                    self._tree_panel.refresh_item(existing)
                    if self._detail_panel._current_key == key:
                        self._detail_panel._current_key = None
                        self._on_issue_selected(key)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to refresh {key}:\n{e}")

    def _upload(self) -> None:
        if not self._state.has_pending_changes:
            QMessageBox.information(self, "Upload", "No pending changes.")
            return
        dialog = SyncDialog(self._state.pending_changes, self._jira.field_names, self)
        if dialog.exec():
            self._do_upload()

    def _do_upload(self) -> None:
        if not self._jira:
            return
        self._refresh_btn.setEnabled(False)
        self._upload_btn.setEnabled(False)

        self._progress = ProgressDialog("Uploading Changes", self)

        self._upload_worker = UploadWorker(
            self._jira, self._state.pending_changes
        )
        self._upload_worker.progress.connect(self._progress.set_issue)
        self._upload_worker.finished_ok.connect(self._on_upload_done)
        self._upload_worker.finished_err.connect(self._on_upload_error)
        self._upload_worker.start()
        self._progress.show()

    def _on_upload_done(self, result: list) -> None:
        self._progress.close()
        self._refresh_btn.setEnabled(True)
        self._upload_btn.setEnabled(True)
        self._state.clear_pending()
        self._pending_storage.save([])
        refreshed, deleted_keys, created_key_map = result

        for old_key, new_key in created_key_map.items():
            if old_key in self._state.issues:
                issue = self._state.issues.pop(old_key)
                issue.key = new_key
                self._state.issues[new_key] = issue
                if old_key in self._tree_panel._key_to_item:
                    item = self._tree_panel._key_to_item.pop(old_key)
                    item.setText(0, new_key)
                    item.setData(0, 256, new_key)
                    self._tree_panel._key_to_item[new_key] = item
                if issue.parent_key and issue.parent_key in self._state.issues:
                    parent = self._state.issues[issue.parent_key]
                    for i, child in enumerate(parent.children):
                        if child.key == new_key or child is issue:
                            parent.children[i] = issue
                            break
        for key in deleted_keys:
            if key in self._state.issues:
                issue = self._state.issues[key]
                self._state._remove_from_tree(issue)
                del self._state.issues[key]
            if item := self._tree_panel._key_to_item.get(key):
                parent_item = item.parent()
                if parent_item:
                    parent_item.removeChild(item)
                else:
                    idx = self._tree_panel._tree.indexOfTopLevelItem(item)
                    if idx >= 0:
                        self._tree_panel._tree.takeTopLevelItem(idx)
                del self._tree_panel._key_to_item[key]
        for issue in refreshed:
            existing = self._state.issues.get(issue.key)
            if existing:
                existing.summary = issue.summary
                existing.fields = issue.fields
                self._tree_panel.refresh_item(existing)
            else:
                if issue.parent_key and issue.parent_key in self._state.issues:
                    parent = self._state.issues[issue.parent_key]
                    parent.children = [c for c in parent.children if c.key != issue.key]
                    parent.children.append(issue)
                self._state.issues[issue.key] = issue
                self._tree_panel.add_child_item(issue, issue.parent_key or "")
        current_key = self._detail_panel._current_key
        if current_key and current_key in deleted_keys:
            self._detail_panel.clear()
        elif current_key and current_key in self._state.issues:
            self._detail_panel._current_key = None
            self._on_issue_selected(current_key)
        QMessageBox.information(self, "Upload", "Changes uploaded successfully.")

    def _on_upload_error(self, error: str) -> None:
        self._progress.close()
        self._refresh_btn.setEnabled(True)
        self._upload_btn.setEnabled(True)
        QMessageBox.critical(self, "Upload Error", f"Failed to upload:\n{error}")

    def _import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import CSV", "", "CSV files (*.csv)"
        )
        if path:
            issues = self._import_export.import_csv(Path(path))
            self._import_issues(issues)

    def _import_xlsx(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import XLSX", "", "Excel files (*.xlsx)"
        )
        if path:
            issues = self._import_export.import_xlsx(Path(path))
            self._import_issues(issues)

    def _import_issues(self, issues: list) -> None:
        if self._state.issues:
            updated = self._state.merge_issues(issues)
            if updated:
                self._tree_panel.load_issues(self._state.get_root_issues())
                QMessageBox.information(
                    self, "Import", f"Updated {updated} existing issue(s)."
                )
            else:
                QMessageBox.information(
                    self, "Import", "No changes detected in imported data."
                )
        else:
            self._state.load_issues(issues)
            self._tree_panel.load_issues(self._state.get_root_issues())

    def _export_csv(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV", "", "CSV files (*.csv)"
        )
        if path and self._config:
            all_fields = set()
            for fields in self._config.selected_fields.values():
                all_fields.update(fields)
            self._import_export.export_csv(
                self._state.get_root_issues(), Path(path), sorted(all_fields)
            )

    def _export_xlsx(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self, "Export XLSX", "", "Excel files (*.xlsx)"
        )
        if path and self._config:
            all_fields = set()
            for fields in self._config.selected_fields.values():
                all_fields.update(fields)
            self._import_export.export_xlsx(
                self._state.get_root_issues(), Path(path), sorted(all_fields)
            )

    def _open_defaults(self) -> None:
        if not self._config or not self._jira:
            return
        all_fields: list[str] = []
        seen: set[str] = set()
        if self._config.field_order:
            for fid in self._config.field_order:
                if fid not in seen:
                    all_fields.append(fid)
                    seen.add(fid)
        for fields in self._config.selected_fields.values():
            for fid in fields:
                if fid not in seen:
                    all_fields.append(fid)
                    seen.add(fid)
        avs = {}
        for type_avs in self._jira.field_allowed_values.values():
            for fid, options in type_avs.items():
                if fid not in avs:
                    avs[fid] = options
        dialog = DefaultsDialog(
            field_ids=all_fields,
            field_names=self._jira.field_names,
            allowed_values=avs,
            current_defaults=self._config.default_field_values,
            parent=self,
        )
        if dialog.exec():
            self._config.default_field_values = dialog.defaults
            self._config_service.save(self._config)

    def _open_settings(self) -> None:
        self._run_wizard()
