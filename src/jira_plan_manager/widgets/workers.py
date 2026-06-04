from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal

from ..models.config import AppConfig
from ..models.issue import ChangeType, Issue, PendingChange
from ..services.jira_service import JiraService


class RefreshWorker(QThread):
    progress = pyqtSignal(str, str)
    finished_ok = pyqtSignal(list)
    finished_err = pyqtSignal(str)

    def __init__(self, jira: JiraService, jql: str) -> None:
        super().__init__()
        self._jira = jira
        self._jql = jql

    def run(self) -> None:
        try:
            self.progress.emit("Fetching issues...", "")
            issues = self._jira.search_issues(self._jql)
            self.progress.emit(f"Found {len(issues)} root issues", "Fetching children...")
            for issue in issues:
                self.progress.emit(issue.key, issue.summary)
                try:
                    self._jira.fetch_descendants(issue, on_progress=self._on_progress)
                except Exception as e:
                    self.progress.emit(f"Warning: {issue.key}", str(e))
            self.finished_ok.emit(issues)
        except Exception as e:
            self.finished_err.emit(str(e))

    def _on_progress(self, key: str, summary: str) -> None:
        self.progress.emit(key, summary)


class UploadWorker(QThread):
    progress = pyqtSignal(str, str)
    finished_ok = pyqtSignal()
    finished_err = pyqtSignal(str)

    def __init__(self, jira: JiraService, changes: list[PendingChange]) -> None:
        super().__init__()
        self._jira = jira
        self._changes = changes

    def run(self) -> None:
        try:
            for change in self._changes:
                self.progress.emit(change.issue.key, change.issue.summary)
                if change.change_type == ChangeType.CREATED:
                    new_key = self._jira.create_issue(change.issue)
                    change.issue.key = new_key
                elif change.change_type == ChangeType.EDITED:
                    changed = change.changed_fields
                    if changed:
                        self._jira.update_issue(change.issue.key, changed)
            self.finished_ok.emit()
        except Exception as e:
            self.finished_err.emit(str(e))
