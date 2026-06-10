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
    finished_ok = pyqtSignal(list)
    finished_err = pyqtSignal(str)

    def __init__(self, jira: JiraService, changes: list[PendingChange]) -> None:
        super().__init__()
        self._jira = jira
        self._changes = changes

    def run(self) -> None:
        import urllib.error
        import json

        current_key = ""
        try:
            affected_keys: list[str] = []
            deleted_keys: list[str] = []
            created_key_map: dict[str, str] = {}
            for change in self._changes:
                old_key = change.issue.key
                current_key = old_key
                self.progress.emit(old_key, change.issue.summary)
                if change.change_type == ChangeType.CREATED:
                    new_key = self._jira.create_issue(change.issue)
                    created_key_map[old_key] = new_key
                    change.issue.key = new_key
                    affected_keys.append(new_key)
                elif change.change_type == ChangeType.EDITED:
                    changed = change.changed_fields
                    if changed:
                        self._jira.update_issue(change.issue.key, changed)
                    affected_keys.append(change.issue.key)
                elif change.change_type == ChangeType.DELETED:
                    self._jira.delete_issue(change.issue.key)
                    deleted_keys.append(change.issue.key)
            self.progress.emit("Refreshing updated issues...", "")
            refreshed = self._jira.fetch_issues_by_keys(affected_keys)
            self.finished_ok.emit([refreshed, deleted_keys, created_key_map])
        except urllib.error.HTTPError as e:
            body = ""
            try:
                raw = e.read().decode(errors="replace")
                data = json.loads(raw)
                messages = data.get("errorMessages", [])
                errors = data.get("errors", {})
                field_names = self._jira.field_names
                parts = messages + [
                    f"{field_names.get(k, k)} ({k}): {v}" if k in field_names and field_names[k] != k
                    else f"{k}: {v}"
                    for k, v in errors.items()
                ]
                body = "\n".join(parts) if parts else raw[:500]
            except (json.JSONDecodeError, AttributeError):
                body = raw[:500] if raw else ""
            except Exception:
                pass
            msg = f"HTTP {e.code}"
            if current_key:
                msg += f" while uploading {current_key}"
            if body:
                msg += f"\n\n{body}"
            self.finished_err.emit(msg)
        except Exception as e:
            msg = str(e)
            if current_key:
                msg = f"Error uploading {current_key}: {msg}"
            self.finished_err.emit(msg)
