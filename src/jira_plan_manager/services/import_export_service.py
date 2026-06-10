from __future__ import annotations

import csv
from pathlib import Path

from ..models.issue import Issue


class ImportExportService:
    def export_csv(self, issues: list[Issue], path: Path, fields: list[str]) -> None:
        rows = self._flatten(issues, fields)
        with open(path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=self._columns(fields))
            writer.writeheader()
            writer.writerows(rows)

    def export_xlsx(self, issues: list[Issue], path: Path, fields: list[str]) -> None:
        from openpyxl import Workbook

        rows = self._flatten(issues, fields)
        columns = self._columns(fields)
        wb = Workbook()
        ws = wb.active
        ws.append(columns)
        for row in rows:
            ws.append([row.get(col, "") for col in columns])
        wb.save(path)

    def import_csv(self, path: Path) -> list[Issue]:
        with open(path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            return [self._row_to_issue(row) for row in reader]

    def import_xlsx(self, path: Path) -> list[Issue]:
        from openpyxl import load_workbook

        wb = load_workbook(path, read_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        wb.close()
        if not rows:
            return []
        headers = [str(h) for h in rows[0]]
        issues = []
        for row in rows[1:]:
            data = dict(zip(headers, row))
            issues.append(self._row_to_issue(data))
        return issues

    def _columns(self, fields: list[str]) -> list[str]:
        return ["key", "issue_type", "summary", "parent_key"] + fields

    def _flatten(self, issues: list[Issue], fields: list[str]) -> list[dict]:
        rows: list[dict] = []
        for issue in issues:
            self._flatten_issue(issue, fields, rows)
        return rows

    def _flatten_issue(
        self, issue: Issue, fields: list[str], rows: list[dict]
    ) -> None:
        row: dict[str, object] = {
            "key": issue.key,
            "issue_type": issue.issue_type,
            "summary": issue.summary,
            "parent_key": issue.parent_key or "",
        }
        for f in fields:
            value = issue.fields.get(f, "")
            if isinstance(value, dict):
                value = value.get("name", value.get("value", value.get("key", str(value))))
            row[f] = value
        rows.append(row)
        for child in issue.children:
            self._flatten_issue(child, fields, rows)

    def _row_to_issue(self, row: dict) -> Issue:
        key = str(row.get("key", ""))
        issue_type = str(row.get("issue_type", ""))
        summary = str(row.get("summary", ""))
        parent_key = str(row.get("parent_key", "")) or None
        reserved = {"key", "issue_type", "summary", "parent_key"}
        fields = {k: v for k, v in row.items() if k not in reserved and v}
        return Issue(
            key=key,
            issue_type=issue_type,
            summary=summary,
            parent_key=parent_key,
            fields=fields,
        )
