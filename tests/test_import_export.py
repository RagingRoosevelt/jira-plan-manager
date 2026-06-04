import tempfile
from pathlib import Path

from jira_plan_manager.models.issue import Issue
from jira_plan_manager.services.import_export_service import ImportExportService


def _sample_issues() -> list[Issue]:
    child = Issue(
        key="PROJ-2",
        issue_type="Task",
        summary="Implement feature",
        parent_key="PROJ-1",
        fields={"priority": "High", "status": "To Do"},
    )
    root = Issue(
        key="PROJ-1",
        issue_type="Epic",
        summary="Epic one",
        fields={"priority": "Medium"},
        children=[child],
    )
    return [root]


def test_csv_roundtrip():
    svc = ImportExportService()
    issues = _sample_issues()
    fields = ["priority", "status"]

    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
        path = Path(f.name)

    svc.export_csv(issues, path, fields)
    imported = svc.import_csv(path)
    path.unlink()

    assert len(imported) == 2
    assert imported[0].key == "PROJ-1"
    assert imported[0].summary == "Epic one"
    assert imported[1].parent_key == "PROJ-1"


def test_xlsx_roundtrip():
    svc = ImportExportService()
    issues = _sample_issues()
    fields = ["priority", "status"]

    with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
        path = Path(f.name)

    svc.export_xlsx(issues, path, fields)
    imported = svc.import_xlsx(path)
    path.unlink()

    assert len(imported) == 2
    assert imported[0].key == "PROJ-1"
    assert imported[1].fields.get("priority") == "High"
