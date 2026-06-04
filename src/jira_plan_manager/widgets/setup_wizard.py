from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from ..models.config import (
    AppConfig,
    JiraServerConfig,
    LinkStrategy,
    LinkTypePreference,
    ServerType,
)
from ..services.jira_service import JiraService


class ServerPage(QWizardPage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle("Jira Server")
        self.setSubTitle("Enter your Jira server connection details.")

        layout = QFormLayout(self)
        self._url = QLineEdit()
        self._url.setPlaceholderText("https://your-instance.atlassian.net")
        self._email = QLineEdit()
        self._email.setPlaceholderText("user@example.com")
        self._token = QLineEdit()
        self._token.setEchoMode(QLineEdit.EchoMode.Password)
        self._server_type = QComboBox()
        self._server_type.addItems(["Cloud", "Data Center"])

        layout.addRow("Server URL:", self._url)
        layout.addRow("Email:", self._email)
        layout.addRow("API Token:", self._token)
        layout.addRow("Server Type:", self._server_type)

        self._test_btn = QPushButton("Test Connection")
        self._test_btn.clicked.connect(self._test_connection)
        layout.addRow("", self._test_btn)

        self.registerField("url*", self._url)
        self.registerField("email*", self._email)
        self.registerField("token*", self._token)

    @property
    def server_config(self) -> JiraServerConfig:
        return JiraServerConfig(
            url=self._url.text(),
            email=self._email.text(),
            api_token=self._token.text(),
            server_type=self.server_type,
        )

    def load_config(self, config: AppConfig) -> None:
        self._url.setText(config.server.url)
        self._email.setText(config.server.email)
        self._token.setText(config.server.api_token)
        idx = 0 if config.server.server_type == ServerType.CLOUD else 1
        self._server_type.setCurrentIndex(idx)

    def _test_connection(self) -> None:
        import urllib.error

        config = AppConfig(
            server=JiraServerConfig(
                url=self._url.text(),
                email=self._email.text(),
                api_token=self._token.text(),
                server_type=self.server_type,
            )
        )
        svc = JiraService(config)
        try:
            if svc.test_connection():
                QMessageBox.information(self, "Success", "Connection successful!")
        except urllib.error.HTTPError as e:
            body = ""
            try:
                raw = e.read().decode(errors="replace")
                import json
                data = json.loads(raw)
                messages = data.get("errorMessages", [])
                errors = data.get("errors", {})
                parts = messages + [f"{k}: {v}" for k, v in errors.items()]
                body = "\n".join(parts) if parts else data.get("message", raw[:500])
            except (json.JSONDecodeError, AttributeError):
                import re
                text = re.sub(r"<style[^>]*>.*?</style>", "", raw, flags=re.DOTALL)
                text = re.sub(r"<script[^>]*>.*?</script>", "", text, flags=re.DOTALL)
                text = re.sub(r"<[^>]+>", " ", text)
                text = re.sub(r"\s+", " ", text).strip()
                body = text[:500]
            except Exception:
                pass
            msg = f"HTTP {e.code} {e.reason}"
            if body:
                msg += f"\n\n{body}"
            QMessageBox.critical(self, "Connection Failed", msg)
        except Exception as e:
            QMessageBox.critical(self, "Connection Failed", str(e))

    @property
    def server_type(self) -> ServerType:
        return ServerType.CLOUD if self._server_type.currentIndex() == 0 else ServerType.DATA_CENTER


class JqlPage(QWizardPage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle("Project & Queries")
        self.setSubTitle("Set the project key and define named JQL queries for seeding plans.")

        layout = QVBoxLayout(self)

        from PyQt6.QtWidgets import QHBoxLayout as HBox

        proj_row = HBox()
        proj_row.addWidget(QLabel("Project Key:"))
        self._project_key = QLineEdit()
        self._project_key.setPlaceholderText("MYPROJ")
        proj_row.addWidget(self._project_key)
        layout.addLayout(proj_row)

        layout.addWidget(QLabel("Saved Queries:"))
        self._query_list = QListWidget()
        self._query_list.currentRowChanged.connect(self._on_query_selected)
        layout.addWidget(self._query_list)

        btn_row = HBox()
        self._add_btn = QPushButton("Add")
        self._add_btn.clicked.connect(self._add_query)
        self._remove_btn = QPushButton("Remove")
        self._remove_btn.clicked.connect(self._remove_query)
        btn_row.addWidget(self._add_btn)
        btn_row.addWidget(self._remove_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        name_row = HBox()
        name_row.addWidget(QLabel("Name:"))
        self._name_edit = QLineEdit()
        self._name_edit.textChanged.connect(self._on_name_changed)
        name_row.addWidget(self._name_edit)
        layout.addLayout(name_row)

        layout.addWidget(QLabel("JQL:"))
        self._jql = QTextEdit()
        self._jql.setMaximumHeight(80)
        self._jql.setPlaceholderText("type = Epic AND statusCategory != Done ORDER BY rank ASC")
        self._jql.textChanged.connect(self._on_jql_changed)
        layout.addWidget(self._jql)

        self._queries: list[dict] = []
        self._suppressing = False

    def load_config(self, config: AppConfig) -> None:
        self._project_key.setText(config.project_key)
        self._queries = [{"name": q.name, "jql": q.jql} for q in config.queries]
        self._rebuild_list()

    def _rebuild_list(self) -> None:
        self._suppressing = True
        self._query_list.clear()
        for q in self._queries:
            self._query_list.addItem(q["name"] or "(unnamed)")
        if self._queries:
            self._query_list.setCurrentRow(0)
        self._suppressing = False
        self._on_query_selected(self._query_list.currentRow())

    def _on_query_selected(self, row: int) -> None:
        if self._suppressing or row < 0 or row >= len(self._queries):
            self._name_edit.clear()
            self._jql.clear()
            return
        self._suppressing = True
        self._name_edit.setText(self._queries[row]["name"])
        self._jql.setPlainText(self._queries[row]["jql"])
        self._suppressing = False

    def _on_name_changed(self, text: str) -> None:
        if self._suppressing:
            return
        row = self._query_list.currentRow()
        if 0 <= row < len(self._queries):
            self._queries[row]["name"] = text
            item = self._query_list.item(row)
            if item:
                item.setText(text or "(unnamed)")

    def _on_jql_changed(self) -> None:
        if self._suppressing:
            return
        row = self._query_list.currentRow()
        if 0 <= row < len(self._queries):
            self._queries[row]["jql"] = self._jql.toPlainText().strip()

    def _add_query(self) -> None:
        self._queries.append({"name": "", "jql": ""})
        self._rebuild_list()
        self._query_list.setCurrentRow(len(self._queries) - 1)

    def _remove_query(self) -> None:
        row = self._query_list.currentRow()
        if 0 <= row < len(self._queries):
            self._queries.pop(row)
            self._rebuild_list()

    @property
    def project_key(self) -> str:
        return self._project_key.text().strip()

    @property
    def queries(self) -> list[dict]:
        return list(self._queries)

    @property
    def jql_query(self) -> str:
        if self._queries:
            return self._queries[0].get("jql", "")
        return ""

    def validatePage(self) -> bool:
        if not self.project_key:
            QMessageBox.warning(self, "Required", "Please enter a project key.")
            return False
        if not self._queries:
            QMessageBox.warning(self, "Required", "Please add at least one query.")
            return False
        return True


class BoardSelectionPage(QWizardPage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle("Board Selection")
        self.setSubTitle("Select the boards to use for sprint lookups. Search to find boards by name.")

        layout = QVBoxLayout(self)
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search boards by name...")
        self._search.returnPressed.connect(self._do_search)
        layout.addWidget(self._search)

        self._search_btn = QPushButton("Search")
        self._search_btn.clicked.connect(self._do_search)
        layout.addWidget(self._search_btn)

        self._board_list = QListWidget()
        layout.addWidget(self._board_list)

        self._saved_board_ids: set[int] = set()
        self._saved_board_names: dict[int, str] = {}
        self._svc: JiraService | None = None

    def load_config(self, config: AppConfig) -> None:
        self._saved_board_ids = set(config.board_ids)

    def initializePage(self) -> None:
        wizard = self.wizard()
        if not isinstance(wizard, SetupWizard):
            return
        server_page: ServerPage = wizard.page(0)
        jql_page: JqlPage = wizard.page(1)
        config = AppConfig(server=server_page.server_config)
        self._svc = JiraService(config)

        project_key = jql_page.project_key

        try:
            boards = self._svc.search_boards(project_key=project_key or "")
            self._show_boards(boards)
        except Exception:
            pass

    def _do_search(self) -> None:
        if not self._svc:
            return
        self._save_checked()
        query = self._search.text().strip()
        try:
            boards = self._svc.search_boards(query=query)
            self._show_boards(boards)
        except Exception:
            pass

    def _show_boards(self, boards: list[dict]) -> None:
        self._board_list.clear()
        for board in boards:
            display = f"{board['name']} ({board['type']})"
            item = QListWidgetItem(display)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setData(Qt.ItemDataRole.UserRole, board["id"])
            checked = board["id"] in self._saved_board_ids
            item.setCheckState(
                Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
            )
            self._board_list.addItem(item)
            if board["id"] in self._saved_board_ids:
                self._saved_board_names[board["id"]] = display

    def _save_checked(self) -> None:
        for i in range(self._board_list.count()):
            item = self._board_list.item(i)
            if not item:
                continue
            bid = item.data(Qt.ItemDataRole.UserRole)
            if item.checkState() == Qt.CheckState.Checked:
                self._saved_board_ids.add(bid)
                self._saved_board_names[bid] = item.text()
            else:
                self._saved_board_ids.discard(bid)
                self._saved_board_names.pop(bid, None)

    @property
    def board_ids(self) -> list[int]:
        self._save_checked()
        return list(self._saved_board_ids)


class FieldSelectionPage(QWizardPage):
    DEFAULT_TYPES = ["Epic", "Story", "Task", "Sub-task", "Bug"]
    BUILTIN_FIELDS = [
        "Summary", "Issue Type", "Status", "Priority", "Assignee",
        "Reporter", "Created", "Updated", "Due Date", "Labels",
        "Components", "Fix Version/s", "Affects Version/s", "Description",
        "Resolution", "Sprint", "Story Points", "Epic Link", "Epic Name",
    ]

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle("Field Selection")
        self.setSubTitle(
            "Check issue types on the left, then select fields on the right for the highlighted type."
        )

        layout = QVBoxLayout(self)
        splitter = QSplitter()

        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)
        self._type_search = QLineEdit()
        self._type_search.setPlaceholderText("Search types...")
        self._type_search.textChanged.connect(self._filter_types)
        left_layout.addWidget(self._type_search)
        self._type_list = QListWidget()
        self._type_list.currentItemChanged.connect(self._on_type_selection_changed)
        left_layout.addWidget(self._type_list)
        splitter.addWidget(left_panel)

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        self._field_search = QLineEdit()
        self._field_search.setPlaceholderText("Search fields...")
        self._field_search.textChanged.connect(self._filter_fields)
        right_layout.addWidget(self._field_search)
        self._field_list = QListWidget()
        right_layout.addWidget(self._field_list)
        splitter.addWidget(right_panel)

        splitter.setSizes([250, 450])
        layout.addWidget(splitter)

        self._available_fields: list[dict] = []
        self._fields_by_type: dict[str, list[dict]] = {}
        self._issue_types: list[str] = []
        self._field_selections: dict[str, list[str]] = {}
        self._checked_types_from_config: set[str] = set()

    def load_config(self, config: AppConfig) -> None:
        self._field_selections = dict(config.selected_fields)
        self._checked_types_from_config = set(config.selected_fields.keys())

    def initializePage(self) -> None:
        wizard = self.wizard()
        if not isinstance(wizard, SetupWizard):
            return
        server_page: ServerPage = wizard.page(0)
        jql_page: JqlPage = wizard.page(1)
        config = AppConfig(server=server_page.server_config)
        svc = JiraService(config)

        project_key = jql_page.project_key

        try:
            if project_key:
                meta = svc.get_create_meta(project_key)
                self._fields_by_type = meta
                self._issue_types = list(meta.keys())
                all_fields: dict[str, dict] = {}
                for fields in meta.values():
                    for f in fields:
                        all_fields[f["id"]] = f
                self._available_fields = list(all_fields.values())
            else:
                self._available_fields = svc.get_fields()
                self._fields_by_type = {}
                types = svc.get_issue_types()
                self._issue_types = [t["name"] for t in types]
        except Exception:
            try:
                self._available_fields = svc.get_fields()
                self._fields_by_type = {}
                types = svc.get_issue_types()
                self._issue_types = [t["name"] for t in types]
            except Exception:
                return

        self._populate_type_list()

        if self._type_list.count() > 0:
            self._type_list.setCurrentRow(0)



    def _populate_type_list(self, filter_text: str = "") -> None:
        self._type_list.clear()
        sorted_types = self._sorted_types(self._issue_types)
        cache = self._get_checked_types_cache()
        for name in sorted_types:
            if filter_text and filter_text.lower() not in name.lower():
                continue
            item = QListWidgetItem(name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            checked = (
                name in cache
                or name in self._checked_types_from_config
                or (not cache and not self._checked_types_from_config and name in self.DEFAULT_TYPES)
            )
            item.setCheckState(
                Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
            )
            self._type_list.addItem(item)

    HIDDEN_FIELDS = {"summary", "issuetype"}

    def _populate_field_list(self, type_name: str, filter_text: str = "") -> None:
        self._field_list.clear()
        source_fields = self._fields_by_type.get(type_name, self._available_fields)
        sorted_fields = self._sorted_fields(source_fields)
        for f in sorted_fields:
            name = f.get("name", f.get("id", ""))
            field_id = f.get("id", name)
            if field_id in self.HIDDEN_FIELDS:
                continue
            is_custom = field_id.startswith("customfield_")
            display = f"{name} ({field_id})" if is_custom else name
            if filter_text and filter_text.lower() not in display.lower():
                continue
            item = QListWidgetItem(display)
            item.setData(Qt.ItemDataRole.UserRole, field_id)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            checked = field_id in self._field_selections.get(type_name, [])
            item.setCheckState(
                Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
            )
            self._field_list.addItem(item)

    def _sorted_types(self, types: list[str]) -> list[str]:
        defaults = [t for t in self.DEFAULT_TYPES if t in types]
        others = sorted(t for t in types if t not in self.DEFAULT_TYPES)
        return defaults + others

    def _sorted_fields(self, fields: list[dict]) -> list[dict]:
        builtin_set = {n.lower() for n in self.BUILTIN_FIELDS}
        builtin = [f for f in fields if f.get("name", "").lower() in builtin_set]
        custom = [f for f in fields if f.get("name", "").lower() not in builtin_set]
        builtin.sort(key=lambda f: f.get("name", "").lower())
        custom.sort(key=lambda f: f.get("name", "").lower())
        return builtin + custom

    def _filter_types(self, text: str) -> None:
        self._save_checked_types()
        self._populate_type_list(text)

    def _filter_fields(self, text: str) -> None:
        current = self._type_list.currentItem()
        if not current:
            return
        self._save_field_selection(current.text())
        self._populate_field_list(current.text(), text)

    def _on_type_selection_changed(self, current, previous) -> None:
        if previous:
            self._save_field_selection(previous.text())
        self._field_list.clear()
        self._field_search.clear()
        if not current:
            return
        self._populate_field_list(current.text())

    def _save_field_selection(self, type_name: str) -> None:
        visible_checked = set()
        visible_unchecked = set()
        for i in range(self._field_list.count()):
            item = self._field_list.item(i)
            if not item:
                continue
            fid = item.data(Qt.ItemDataRole.UserRole) or item.text()
            if item.checkState() == Qt.CheckState.Checked:
                visible_checked.add(fid)
            else:
                visible_unchecked.add(fid)
        existing = set(self._field_selections.get(type_name, []))
        existing.update(visible_checked)
        existing -= visible_unchecked
        if existing:
            self._field_selections[type_name] = list(existing)
        elif type_name in self._field_selections:
            del self._field_selections[type_name]

    def _get_checked_types_cache(self) -> set[str]:
        checked = set()
        for i in range(self._type_list.count()):
            item = self._type_list.item(i)
            if item and item.checkState() == Qt.CheckState.Checked:
                checked.add(item.text())
        return checked

    def _save_checked_types(self) -> None:
        self._checked_types_cache = self._get_checked_types_cache()

    @property
    def selected_types(self) -> list[str]:
        types = set()
        for i in range(self._type_list.count()):
            item = self._type_list.item(i)
            if item and item.checkState() == Qt.CheckState.Checked:
                types.add(item.text())
        if hasattr(self, "_checked_types_cache"):
            types.update(self._checked_types_cache)
        return list(types)

    @property
    def selected_fields(self) -> dict[str, list[str]]:
        current = self._type_list.currentItem()
        if current:
            self._save_field_selection(current.text())
        return {
            t: self._field_selections.get(t, [])
            for t in self.selected_types
        }


class FieldOrderPage(QWizardPage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle("Field Order")
        self.setSubTitle("Drag or use buttons to set the display order for fields across all issue types.")

        layout = QHBoxLayout(self)

        self._list = QListWidget()
        layout.addWidget(self._list)

        btn_layout = QVBoxLayout()
        btn_layout.addStretch()
        self._up_btn = QPushButton("Move Up")
        self._up_btn.clicked.connect(self._move_up)
        btn_layout.addWidget(self._up_btn)
        self._down_btn = QPushButton("Move Down")
        self._down_btn.clicked.connect(self._move_down)
        btn_layout.addWidget(self._down_btn)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self._saved_order: list[str] = []

    def load_config(self, config: AppConfig) -> None:
        self._saved_order = list(config.field_order)

    def set_field_names(self, names: dict[str, str]) -> None:
        self._field_names = names

    def initializePage(self) -> None:
        wizard = self.wizard()
        if not isinstance(wizard, SetupWizard):
            return
        field_page: FieldSelectionPage = wizard.page(3)
        all_fields: set[str] = set()
        for fields in field_page.selected_fields.values():
            all_fields.update(fields)

        names = getattr(self, '_field_names', {})
        if not names:
            server_page: ServerPage = wizard.page(0)
            config = AppConfig(server=server_page.server_config)
            try:
                svc = JiraService(config)
                for f in svc.get_fields():
                    names[f.get("id", "")] = f.get("name", f.get("id", ""))
                self._field_names = names
            except Exception:
                pass

        ordered = []
        for fid in self._saved_order:
            if fid in all_fields:
                ordered.append(fid)
                all_fields.discard(fid)
        ordered.extend(sorted(all_fields))

        self._list.clear()
        for fid in ordered:
            display = names.get(fid, fid)
            if fid != display:
                display = f"{display} ({fid})"
            item = QListWidgetItem(display)
            item.setData(Qt.ItemDataRole.UserRole, fid)
            self._list.addItem(item)

        if self._list.count() > 0:
            self._list.setCurrentRow(0)

    def _move_up(self) -> None:
        row = self._list.currentRow()
        if row <= 0:
            return
        item = self._list.takeItem(row)
        self._list.insertItem(row - 1, item)
        self._list.setCurrentRow(row - 1)

    def _move_down(self) -> None:
        row = self._list.currentRow()
        if row < 0 or row >= self._list.count() - 1:
            return
        item = self._list.takeItem(row)
        self._list.insertItem(row + 1, item)
        self._list.setCurrentRow(row + 1)

    @property
    def field_order(self) -> list[str]:
        order = []
        for i in range(self._list.count()):
            item = self._list.item(i)
            if item:
                order.append(item.data(Qt.ItemDataRole.UserRole) or item.text())
        return order


class LinkPreferencePage(QWizardPage):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setTitle("Link Type Preferences")
        self.setSubTitle("Choose how parent-child relationships are represented per issue type.")

        layout = QVBoxLayout(self)
        self._form = QFormLayout()
        layout.addLayout(self._form)
        self._combos: dict[str, QComboBox] = {}
        self._saved_preferences: dict[str, LinkStrategy] = {}
        self._epic_link_field: str = "customfield_10006"

    def load_config(self, config: AppConfig) -> None:
        self._saved_preferences = {
            lp.issue_type: lp.strategy for lp in config.link_preferences
        }
        for lp in config.link_preferences:
            if lp.strategy == LinkStrategy.EPIC_LINK and lp.link_field:
                self._epic_link_field = lp.link_field
                break

    def initializePage(self) -> None:
        while self._form.count():
            item = self._form.takeAt(0)
            if w := item.widget():
                w.deleteLater()
        self._combos.clear()

        wizard = self.wizard()
        if not isinstance(wizard, SetupWizard):
            return

        server_page: ServerPage = wizard.page(0)
        config = AppConfig(server=server_page.server_config)
        try:
            svc = JiraService(config)
            fields = svc.get_fields()
            for f in fields:
                if f.get("schema", {}).get("custom") == "com.pyxis.greenhopper.jira:gh-epic-link":
                    self._epic_link_field = f["id"]
                    break
        except Exception:
            pass

        field_page: FieldSelectionPage = wizard.page(3)
        for issue_type in field_page.selected_fields:
            combo = QComboBox()
            combo.addItems(["Parent/Subtask", "Epic Link"])
            if self._saved_preferences.get(issue_type) == LinkStrategy.EPIC_LINK:
                combo.setCurrentIndex(1)
            self._form.addRow(f"{issue_type}:", combo)
            self._combos[issue_type] = combo

    @property
    def link_preferences(self) -> list[LinkTypePreference]:
        prefs = []
        for issue_type, combo in self._combos.items():
            strategy = (
                LinkStrategy.EPIC_LINK
                if combo.currentIndex() == 1
                else LinkStrategy.PARENT_SUBTASK
            )
            field = self._epic_link_field if strategy == LinkStrategy.EPIC_LINK else "parent"
            prefs.append(
                LinkTypePreference(
                    issue_type=issue_type, strategy=strategy, link_field=field
                )
            )
        return prefs


class SetupWizard(QWizard):
    def __init__(
        self, parent: QWidget | None = None, config: AppConfig | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Jira Plan Manager — Setup")
        self.setMinimumSize(600, 450)
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)
        self.setButtonLayout([
            QWizard.WizardButton.Stretch,
            QWizard.WizardButton.BackButton,
            QWizard.WizardButton.NextButton,
            QWizard.WizardButton.FinishButton,
            QWizard.WizardButton.CancelButton,
        ])

        self._server_page = ServerPage()
        self._jql_page = JqlPage()
        self._board_page = BoardSelectionPage()
        self._field_page = FieldSelectionPage()
        self._order_page = FieldOrderPage()
        self._link_page = LinkPreferencePage()

        self.addPage(self._server_page)
        self.addPage(self._jql_page)
        self.addPage(self._board_page)
        self.addPage(self._field_page)
        self.addPage(self._order_page)
        self.addPage(self._link_page)

        if config:
            self._server_page.load_config(config)
            self._jql_page.load_config(config)
            self._board_page.load_config(config)
            self._field_page.load_config(config)
            self._order_page.load_config(config)
            self._link_page.load_config(config)

        self._config_service = None
        self._initial_config = config or AppConfig()
        self._last_saved_config: AppConfig | None = None
        self._prev_page_id = 0

        self.currentIdChanged.connect(self._on_page_changed)

    def set_config_service(self, svc) -> None:
        self._config_service = svc

    def _on_page_changed(self, page_id: int) -> None:
        if page_id < 0:
            return
        self._snapshot_and_save()
        self._prev_page_id = page_id

    def _snapshot_and_save(self) -> None:
        self._last_saved_config = self._read_current_config()
        if self._config_service:
            self._config_service.save(self._last_saved_config)

    def reject(self) -> None:
        if self._config_service and self._last_saved_config:
            self._config_service.save(self._last_saved_config)
        super().reject()

    def _read_current_config(self) -> AppConfig:
        server = self._server_page.server_config
        project_key = self._jql_page.project_key or self._initial_config.project_key
        queries_data = self._jql_page.queries
        from ..models.config import SavedQuery
        queries = [SavedQuery(name=q["name"], jql=q["jql"]) for q in queries_data] if queries_data else list(self._initial_config.queries)
        board_ids = self._board_page.board_ids or list(self._initial_config.board_ids)
        fields = self._field_page.selected_fields or dict(self._initial_config.selected_fields)
        order = self._order_page.field_order or list(self._initial_config.field_order)
        link_prefs = self._link_page.link_preferences or list(self._initial_config.link_preferences)

        if not server.url:
            server = self._initial_config.server

        return AppConfig(
            server=server,
            project_key=project_key,
            queries=queries,
            active_query_index=self._initial_config.active_query_index,
            selected_fields=fields,
            field_order=order,
            board_ids=board_ids,
            link_preferences=link_prefs,
        )

    @property
    def config(self) -> AppConfig:
        return self._read_current_config()
