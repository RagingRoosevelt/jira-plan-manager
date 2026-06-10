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
        result = {}
        for k, v in self.issue.fields.items():
            original = self.original_fields.get(k)
            if original == v:
                continue
            if not self._values_equivalent(original, v):
                result[k] = v
        if self.issue.summary != self.original_summary:
            result["summary"] = self.issue.summary
        return result

    @staticmethod
    def _values_equivalent(original: object, current: object) -> bool:
        if isinstance(current, str):
            if isinstance(original, dict):
                display = original.get("name", original.get("value", original.get("key", "")))
                return display == current or str(original) == current
            if isinstance(original, list):
                names = [
                    item.get("name", item.get("value", item.get("key", ""))) if isinstance(item, dict) else str(item)
                    for item in original
                ]
                return ", ".join(names) == current or str(original) == current
            if original is None or original == [] or original == {}:
                return current in ("", "None", "[]", "{}")
            return str(original) == current
        return False
