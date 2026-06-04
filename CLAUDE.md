# CLAUDE.md

## Project Overview

Jira Plan Manager — a PyQt6 desktop app for managing Jira plans locally. Fetches issues via JQL, displays them in a navigable hierarchy, and supports local editing, child issue creation, and CSV/XLSX import/export.

## Architecture

- **Language:** Python 3.13+
- **UI Framework:** PyQt6
- **Style:** Simple classes (service classes, data classes, widgets). No heavy framework patterns.
- **Layout:** Single toolbar row (menu button, query selector, action buttons) above a two-pane splitter — tree view (key + summary) on the left, editable field detail panel on the right.
- **Background threads:** QThread workers for Jira refresh and upload operations, with progress dialogs showing current issue.
- **First-run wizard:** On first launch (no config present), a setup wizard guides the user through: server URL + auth, project key + named JQL queries, board selection, field selection (two-pane with search), field display order, and link-type preferences.

## Jira Integration

- **Targets:** Both Jira Cloud (REST API v3) and Jira Data Center (REST API v2) via an adapter layer.
- **Auth:** API token for Cloud (Basic), personal access token for Data Center (Bearer).
- **Project key:** Set directly in config, used for board lookups, field metadata, priority schemes, and issue creation.
- **Hierarchy:** Parent-child linking is configurable per issue type (parent/subtask vs Epic Link). The Epic Link custom field is auto-detected from the instance's field metadata. Descendant discovery tries both `parent` and `"Epic Link"` JQL.
- **Seeding:** Root issues come from user-defined named JQL queries (switchable via toolbar dropdown); children are fetched as descendants.
- **Field metadata:** Fetched from `/field` endpoint (names, types, custom types), `/project/KEY/statuses` (per-type statuses), `/project/KEY/priorityscheme` (priority filtering), `/jql/autocompletedata/suggestions` (select field options), and agile board API (sprints).
- **Required fields:** Detected via `/issue/createmeta/PROJECT/issuetypes/{id}` endpoint.
- **User search:** `/user/search` endpoint with type-ahead in the UI.

## Local State

- Persisted as TOML config file (`~/.jira-plan-manager/config.toml`) containing: server settings, project key, named queries, selected fields per issue type, field display order, board IDs, default field values, and link-type preferences.
- UI state (window geometry, splitter sizes, column widths) saved via QSettings.
- All changes to issues (edits, creates, deletes) remain local until the user explicitly triggers an upload flow.
- On upload, a confirmation table showing the full set of pending changes is displayed before anything is pushed to Jira. After upload, only affected issues are re-fetched (not a full refresh).
- Default field values can be configured and are applied to newly created issues.

## Import/Export (CSV/XLSX)

- Flat format: one row per issue, columns for all chosen fields across issue types (unfilled where not applicable).
- Parent-child relationship indicated by the relevant link field column (issue link or epic link).
- Export convention: parent row immediately precedes its child rows. Not guaranteed on import.

## Tooling

- **Package/dependency management:** uv (venv, deps, scripts, build — all via uv).
- **Testing:** pytest with mocked Jira API responses.
- **Run:** `uv run python main.py`
- **Test:** `uv run pytest`

## Commits

Use conventional commits: `feat:`, `fix:`, `refactor:`, `test:`, `docs:`, `chore:`.
