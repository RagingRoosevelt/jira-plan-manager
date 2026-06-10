# Changelog

## [Unreleased]

### Added
- **Pending changes persistence** — unsaved edits, creates, and deletes are saved to `~/.jira-plan-manager/pending_changes.yaml` on exit and restored after the next refresh
- **Import merge mode** — importing CSV/XLSX into a populated tree merges changes into existing issues (marking edits as pending) instead of replacing the tree
- **Change detail dialog** — double-click a row in the upload confirmation table to see a field-by-field diff (old vs new values, changed fields highlighted in bold green)
- **Utility scripts** — `format_ac.py` and `move_ac.py` for one-off Jira wiki markup conversion in exported CSVs

### Changed
- **Field value formatting on upload** — option and multi-option fields are converted to proper Jira API structures (`{"value": "x"}`, `[{"value": "x"}]`) before PUT
- **Smarter change detection** — field comparison handles Jira's structured values (dicts/lists) vs display strings, avoiding false-positive edits
- **Upload error messages** — now include which issue key failed and show field display names alongside IDs
- **Query dropdown width** — combo box uses a minimum content length to prevent truncation

### Dependencies
- Added `pyyaml >=6.0.3`

## [0.2.0] — 2026-06-04

### Added
- **Project key setting** — project key is now entered directly in settings rather than parsed from JQL
- **Named JQL queries** — define multiple named queries and switch between them via a dropdown in the toolbar
- **Board selection** — configure which Jira boards to use for sprint lookups, with server-side search to find boards by name
- **Sprint dropdown** — sprint fields render as dropdowns populated from active/future sprints of configured boards
- **Program Increment dropdown** — custom select fields (type: option) are auto-detected and rendered as dropdowns with full option lists
- **Priority dropdown** — filtered by the project's priority scheme
- **Status dropdown** — filtered per issue type using project-specific statuses
- **User picker with search** — assignee/reporter fields show display names and support type-ahead search against Jira's user directory
- **Required field indicators** — fields required for issue creation are shown in bold with an asterisk, fetched from createmeta endpoint
- **Field order configuration** — new wizard page to set display order of fields, shared across all issue types
- **Default field values** — configurable defaults applied to newly created issues
- **Custom field ID tooltips** — hovering over a field label shows its Jira field ID
- **Open in Browser button** — detail panel includes a button to open the selected issue in a browser
- **Single-issue refresh** — right-click context menu option to refresh just one issue from Jira
- **Loading spinners** — progress dialogs showing current issue during refresh and upload operations
- **Keyboard interrupt handling** — app responds correctly to Ctrl+C
- **UI state persistence** — window size, splitter positions, and column widths are saved and restored between sessions
- **Unassigned display** — user fields with no value show "Unassigned" in grey italic
- **Create child dialog** — single dialog with issue type dropdown and summary field; remembers last-used issue type; populates parent/epic link field
- **Deletion strikethrough** — issues marked for deletion show with strikethrough text in the tree
- **Issue deletion support** — marked issues are deleted from Jira on upload via DELETE endpoint
- **Compact toolbar** — menu button, query selector, and action buttons all on a single row

### Changed
- **Upload no longer triggers full refresh** — after uploading, only affected issues are re-fetched from Jira
- **Created issues get real keys** — after upload, temp keys (NEW-1) are replaced with actual Jira keys in the tree and state
- **Tree preserves expand state** — creating or deleting child issues no longer collapses the tree
- **Epic Link field auto-detected** — uses the `gh-epic-link` custom type to find the correct field ID for the instance
- **Child issue discovery** — always tries both `parent` and `Epic Link` JQL to find descendants
- **TOML escaping** — config values containing quotes are properly escaped
- **Detail panel rebuilt cleanly** — form is recreated on each selection to avoid Qt layout corruption
- **Field values from Jira** — requests all configured fields when searching issues
- **Config saves field IDs** — field selections store Jira field IDs (not display names) for correct matching
- **Create issues unassigned** — new issues explicitly set assignee to null to avoid auto-assignment
- **Multiline fields** — description and acceptance criteria fields show a minimum of 5 lines
- **Deferred startup** — window appears immediately; Jira metadata loads after UI is visible

### Fixed
- **PyQt6 import crash** — resolved by downgrading from Python 3.14 alpha to 3.13 stable
- **TOML parsing errors** — top-level keys are now written before table sections to avoid scoping issues
- **Wizard saves on cancel** — partial config is preserved when abandoning the wizard mid-way
- **Field search preserves selections** — filtering the field list no longer resets checked items
- **Empty response handling** — PUT/DELETE requests returning no body no longer crash the JSON parser
- **Connection error details** — test connection and upload errors now show full Jira error messages
- **URL scheme auto-prepend** — bare hostnames get `https://` prepended automatically
- **Bearer auth for Data Center** — uses personal access token with Bearer header instead of Basic auth
- **Re-selecting same issue** — clicking the already-selected issue no longer reloads the detail panel

## [0.1.0] — 2026-06-04

### Added
- Initial project scaffold with PyQt6 desktop application
- Two-pane UI: tree view (key + summary) on left, editable detail panel on right
- First-run setup wizard: server connection, JQL query, field selection, link type preferences
- Jira integration: Cloud (REST v3) and Data Center (REST v2) support
- Issue hierarchy: fetch root issues via JQL, discover children recursively
- Local state management: edit fields, create children, mark deletions — all local until explicit upload
- Upload confirmation dialog showing all pending changes before push
- CSV and XLSX import/export with parent-child ordering
- Field selection with searchable lists, built-in fields sorted to top, custom field IDs shown
- Context menu on tree: create child issue, delete issue
- pytest test suite covering config, import/export, and state management
