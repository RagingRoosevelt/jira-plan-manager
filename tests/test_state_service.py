from jira_plan_manager.models.issue import ChangeType, Issue
from jira_plan_manager.services.state_service import StateService


def _make_tree() -> list[Issue]:
    child = Issue(key="PROJ-2", issue_type="Task", summary="Child task", parent_key="PROJ-1")
    root = Issue(key="PROJ-1", issue_type="Epic", summary="Root epic", children=[child])
    return [root]


def test_load_and_get_roots():
    svc = StateService()
    svc.load_issues(_make_tree())
    roots = svc.get_root_issues()
    assert len(roots) == 1
    assert roots[0].key == "PROJ-1"


def test_edit_field_creates_pending_change():
    svc = StateService()
    svc.load_issues(_make_tree())
    svc.edit_field("PROJ-2", "priority", "High")
    assert svc.has_pending_changes
    changes = svc.pending_changes
    assert len(changes) == 1
    assert changes[0].change_type == ChangeType.EDITED
    assert changes[0].issue.fields["priority"] == "High"


def test_create_child():
    svc = StateService()
    svc.load_issues(_make_tree())
    child = svc.create_child("PROJ-1", "Story", "New story")
    assert child.key.startswith("NEW-")
    assert child.parent_key == "PROJ-1"
    assert svc.has_pending_changes
    parent = svc.issues["PROJ-1"]
    assert child in parent.children


def test_mark_deleted_existing_issue():
    svc = StateService()
    svc.load_issues(_make_tree())
    svc.mark_deleted("PROJ-2")
    changes = svc.pending_changes
    assert len(changes) == 1
    assert changes[0].change_type == ChangeType.DELETED


def test_mark_deleted_new_issue_removes_it():
    svc = StateService()
    svc.load_issues(_make_tree())
    child = svc.create_child("PROJ-1", "Story", "Temp")
    svc.mark_deleted(child.key)
    assert not svc.has_pending_changes
    assert child.key not in svc.issues


def test_discard_change_reverts_edit():
    svc = StateService()
    svc.load_issues(_make_tree())
    svc.edit_field("PROJ-2", "priority", "High")
    svc.discard_change("PROJ-2")
    assert not svc.has_pending_changes
    assert "priority" not in svc.issues["PROJ-2"].fields
