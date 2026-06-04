from __future__ import annotations

import re
from pathlib import Path

from PyQt6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QMainWindow,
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
from ..services.state_service import StateService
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
        self._jira: JiraService | None = None
        self._config: AppConfig | None = None

        self._setup_ui()
        self._setup_menu()
        self._load_config()

    def _setup_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(4, 4, 4, 4)

        toolbar = QHBoxLayout()
        self._refresh_btn = QPushButton("Refresh from Jira")
        self._refresh_btn.clicked.connect(self._refresh)
        self._upload_btn = QPushButton("Upload Changes")
        self._upload_btn.clicked.connect(self._upload)
        toolbar.addWidget(self._refresh_btn)
        toolbar.addWidget(self._upload_btn)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        splitter = QSplitter()
        self._tree_panel = TreePanel()
        self._detail_panel = DetailPanel()
        splitter.addWidget(self._tree_panel)
        splitter.addWidget(self._detail_panel)
        splitter.setSizes([350, 850])
        layout.addWidget(splitter)

        self._tree_panel.issue_selected.connect(self._on_issue_selected)
        self._tree_panel.create_child_requested.connect(self._on_create_child)
        self._tree_panel.delete_requested.connect(self._on_delete)
        self._detail_panel.field_changed.connect(self._on_field_changed)
        self._detail_panel.summary_changed.connect(self._on_summary_changed)

    def _setup_menu(self) -> None:
        menu_bar = self.menuBar()

        file_menu = menu_bar.addMenu("&File")
        file_menu.addAction("Import &CSV...", self._import_csv)
        file_menu.addAction("Import &XLSX...", self._import_xlsx)
        file_menu.addAction("Export CS&V...", self._export_csv)
        file_menu.addAction("Export XLS&X...", self._export_xlsx)
        file_menu.addSeparator()
        file_menu.addAction("&Settings...", self._open_settings)
        file_menu.addSeparator()
        file_menu.addAction("E&xit", self.close)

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
                self._detail_panel.set_field_names(self._jira.field_names)
                self._detail_panel.set_field_types(self._jira.field_types)
                self._detail_panel.set_field_custom_types(self._jira.field_custom_types)
                self._detail_panel.set_user_search_func(self._jira.search_users)
                self._refresh()
            else:
                self._run_wizard()

    def _config_is_usable(self) -> bool:
        if not self._config:
            return False
        return bool(self._config.server.url and self._config.jql_query)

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
            self._detail_panel.set_field_names(self._jira.field_names)
            self._detail_panel.set_field_types(self._jira.field_types)
            self._detail_panel.set_user_search_func(self._jira.search_users)
            self._refresh()

    def _load_field_metadata(self) -> None:
        if not self._jira or not self._config:
            return
        match = re.search(r'project\s*=\s*(\w+)', self._config.jql_query, re.IGNORECASE)
        if match:
            self._jira.load_field_metadata(match.group(1), self._config.jql_query)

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
        self._tree_panel.load_issues(self._state.get_root_issues())
        self._detail_panel.clear()

    def _on_refresh_error(self, error: str) -> None:
        self._progress.close()
        self._refresh_btn.setEnabled(True)
        self._upload_btn.setEnabled(True)
        QMessageBox.critical(self, "Error", f"Failed to fetch issues:\n{error}")

    def _on_issue_selected(self, key: str) -> None:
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
        summary, ok = QInputDialog.getText(
            self, "Create Child Issue", "Summary:"
        )
        if not ok or not summary:
            return
        issue_types = list(self._config.selected_fields.keys()) if self._config else ["Task"]
        issue_type, ok = QInputDialog.getItem(
            self, "Create Child Issue", "Issue Type:", issue_types, 0, False
        )
        if not ok or not issue_type:
            return
        self._state.create_child(parent_key, issue_type, summary)
        self._tree_panel.load_issues(self._state.get_root_issues())

    def _on_delete(self, key: str) -> None:
        reply = QMessageBox.question(
            self,
            "Delete Issue",
            f"Mark {key} for deletion?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._state.mark_deleted(key)
            self._tree_panel.load_issues(self._state.get_root_issues())
            self._detail_panel.clear()

    def _upload(self) -> None:
        if not self._state.has_pending_changes:
            QMessageBox.information(self, "Upload", "No pending changes.")
            return
        dialog = SyncDialog(self._state.pending_changes, self)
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

    def _on_upload_done(self) -> None:
        self._progress.close()
        self._refresh_btn.setEnabled(True)
        self._upload_btn.setEnabled(True)
        self._state.clear_pending()
        QMessageBox.information(self, "Upload", "Changes uploaded successfully.")
        self._refresh()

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
            self._state.load_issues(issues)
            self._tree_panel.load_issues(self._state.get_root_issues())

    def _import_xlsx(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Import XLSX", "", "Excel files (*.xlsx)"
        )
        if path:
            issues = self._import_export.import_xlsx(Path(path))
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

    def _open_settings(self) -> None:
        self._run_wizard()
