# CLAUDE.md

## Project Overview

Jira Plan Manager — a PyQt6 desktop app for managing Jira plans locally. Fetches issues via JQL, displays them in a navigable hierarchy, and supports local editing, child issue creation, and CSV/XLSX import/export.

## Architecture

- **Language:** Python 3.14+
- **UI Framework:** PyQt6
- **Style:** Simple classes (service classes, data classes, widgets). No heavy framework patterns.
- **Layout:** Two-pane UI — tree view (key + summary) on the left, editable field detail panel on the right for the selected issue.
- **First-run wizard:** On first launch (no config present), a setup wizard guides the user through initial configuration (server URL, auth credentials, JQL query, field selection, link-type preferences).

## Jira Integration

- **Targets:** Both Jira Cloud (REST API v3) and Jira Data Center (REST API v2) via an adapter layer.
- **Auth:** API token + config file (server URL, email, token).
- **Hierarchy:** Parent-child linking is configurable per issue type (parent/subtask vs Epic Link), stored in settings.
- **Seeding:** Root issues come from a user-defined JQL query; children are fetched as descendants.

## Local State

- Persisted as YAML/TOML config files (chosen fields, JQL queries, link-type preferences, etc.).
- All changes to issues (edits, creates, deletes) remain local until the user explicitly triggers an upload/sync flow.
- On upload, a confirmation table showing the full set of pending changes is displayed before anything is pushed to Jira.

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
