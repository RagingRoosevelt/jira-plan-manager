from __future__ import annotations

import copy

from ..models.issue import ChangeType, Issue, PendingChange


class StateService:
    def __init__(self) -> None:
        self._issues: dict[str, Issue] = {}
        self._pending: dict[str, PendingChange] = {}
        self._next_temp_id = 1

    @property
    def issues(self) -> dict[str, Issue]:
        return self._issues

    @property
    def pending_changes(self) -> list[PendingChange]:
        return list(self._pending.values())

    @property
    def has_pending_changes(self) -> bool:
        return len(self._pending) > 0

    def load_issues(self, issues: list[Issue]) -> None:
        self._issues.clear()
        self._pending.clear()
        for issue in issues:
            self._register(issue)

    def _register(self, issue: Issue) -> None:
        self._issues[issue.key] = issue
        for child in issue.children:
            self._register(child)

    def get_root_issues(self) -> list[Issue]:
        return [i for i in self._issues.values() if i.parent_key is None]

    def edit_field(self, key: str, field_name: str, value: object) -> None:
        issue = self._issues[key]
        if key not in self._pending:
            self._pending[key] = PendingChange(
                issue=issue,
                change_type=ChangeType.EDITED,
                original_fields=copy.deepcopy(issue.fields),
                original_summary=issue.summary,
            )
        issue.fields[field_name] = value

    def edit_summary(self, key: str, summary: str) -> None:
        issue = self._issues[key]
        if key not in self._pending:
            self._pending[key] = PendingChange(
                issue=issue,
                change_type=ChangeType.EDITED,
                original_fields=copy.deepcopy(issue.fields),
                original_summary=issue.summary,
            )
        issue.summary = summary

    def create_child(self, parent_key: str, issue_type: str, summary: str) -> Issue:
        temp_key = f"NEW-{self._next_temp_id}"
        self._next_temp_id += 1
        child = Issue(
            key=temp_key,
            issue_type=issue_type,
            summary=summary,
            parent_key=parent_key,
        )
        parent = self._issues[parent_key]
        parent.children.append(child)
        self._issues[temp_key] = child
        self._pending[temp_key] = PendingChange(
            issue=child, change_type=ChangeType.CREATED
        )
        return child

    def mark_deleted(self, key: str) -> None:
        issue = self._issues[key]
        if key in self._pending and self._pending[key].change_type == ChangeType.CREATED:
            del self._pending[key]
            self._remove_from_tree(issue)
            del self._issues[key]
        else:
            self._pending[key] = PendingChange(
                issue=issue, change_type=ChangeType.DELETED
            )

    def clear_pending(self) -> None:
        self._pending.clear()

    def discard_change(self, key: str) -> None:
        if key in self._pending:
            change = self._pending[key]
            if change.change_type == ChangeType.EDITED:
                change.issue.fields = copy.deepcopy(change.original_fields)
                change.issue.summary = change.original_summary
            elif change.change_type == ChangeType.CREATED:
                self._remove_from_tree(change.issue)
                del self._issues[key]
            del self._pending[key]

    def _remove_from_tree(self, issue: Issue) -> None:
        if issue.parent_key and issue.parent_key in self._issues:
            parent = self._issues[issue.parent_key]
            parent.children = [c for c in parent.children if c.key != issue.key]
