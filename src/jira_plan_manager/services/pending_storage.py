from __future__ import annotations

from pathlib import Path

import yaml

from ..models.issue import ChangeType, Issue, PendingChange

PENDING_DIR = Path.home() / ".jira-plan-manager"
PENDING_FILE = PENDING_DIR / "pending_changes.yaml"


class PendingStorage:
    def __init__(self, path: Path | None = None) -> None:
        self._path = path or PENDING_FILE

    def save(self, changes: list[PendingChange]) -> None:
        if not changes:
            if self._path.exists():
                self._path.unlink()
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        data = [self._serialize_change(c) for c in changes]
        with open(self._path, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=False, allow_unicode=True)

    def load(self) -> list[PendingChange]:
        if not self._path.exists():
            return []
        with open(self._path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        if not data or not isinstance(data, list):
            return []
        return [self._deserialize_change(d) for d in data]

    def _serialize_change(self, change: PendingChange) -> dict:
        return {
            "change_type": change.change_type.name,
            "original_summary": change.original_summary,
            "original_fields": change.original_fields,
            "issue": {
                "key": change.issue.key,
                "issue_type": change.issue.issue_type,
                "summary": change.issue.summary,
                "parent_key": change.issue.parent_key,
                "fields": change.issue.fields,
            },
        }

    def _deserialize_change(self, data: dict) -> PendingChange:
        issue_data = data.get("issue", {})
        issue = Issue(
            key=issue_data.get("key", ""),
            issue_type=issue_data.get("issue_type", ""),
            summary=issue_data.get("summary", ""),
            parent_key=issue_data.get("parent_key"),
            fields=issue_data.get("fields", {}),
        )
        return PendingChange(
            issue=issue,
            change_type=ChangeType[data.get("change_type", "EDITED")],
            original_fields=data.get("original_fields", {}),
            original_summary=data.get("original_summary", ""),
        )
