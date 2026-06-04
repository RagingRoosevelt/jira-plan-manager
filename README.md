# Jira Plan Manager

Desktop app for managing Jira plans locally. Fetches issues via JQL, displays them in a navigable hierarchy, and supports local editing, child issue creation, and CSV/XLSX import/export.

## Features

- **Two-pane UI** — tree view (key + summary) on left, editable field detail panel on right
- **Multiple named JQL queries** — switch between saved queries via toolbar dropdown
- **Hierarchical issue view** — fetches descendants via parent and Epic Link relationships
- **Local editing** — edit fields, create children, mark deletions — all local until explicit upload
- **Smart field rendering** — dropdowns for select fields (priority, status, sprint, PI), user picker with search, multiline text areas for descriptions
- **Default field values** — configure defaults applied to all new issues
- **Required field indicators** — bold labels with asterisks for fields required by the project
- **Import/Export** — CSV and XLSX with parent-child ordering
- **Jira Data Center support** — Bearer token auth, REST API v2

## Requirements

- Python 3.13+
- PyQt6

## Usage

```
uv run python main.py
```

On first launch, a setup wizard guides you through server connection, project key, JQL queries, board selection, field selection, field ordering, and link type preferences.

## Development

```
uv sync
uv run pytest
```
