from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto


class ChangeType(Enum):
    CREATED = auto()
    EDITED = auto()
    DELETED = auto()


@dataclass
class Issue:
    key: str
    issue_type: str
    summary: str
    parent_key: str | None = None
    fields: dict[str, object] = field(default_factory=dict)
    children: list[Issue] = field(default_factory=list)

    @property
    def display_label(self) -> str:
        return f"{self.key} — {self.summary}"


@dataclass
class PendingChange:
    issue: Issue
    change_type: ChangeType
    original_fields: dict[str, object] = field(default_factory=dict)
    original_summary: str = ""

    @property
    def changed_fields(self) -> dict[str, object]:
        if self.change_type != ChangeType.EDITED:
            return {}
        result = {
            k: v
            for k, v in self.issue.fields.items()
            if self.original_fields.get(k) != v
        }
        if self.issue.summary != self.original_summary:
            result["summary"] = self.issue.summary
        return result
