from __future__ import annotations

import tomllib
from pathlib import Path

from ..models.config import (
    AppConfig,
    JiraServerConfig,
    LinkStrategy,
    LinkTypePreference,
    SavedQuery,
    ServerType,
)

CONFIG_DIR = Path.home() / ".jira-plan-manager"
CONFIG_FILE = CONFIG_DIR / "config.toml"


class ConfigService:
    def __init__(self, config_path: Path | None = None) -> None:
        self._path = config_path or CONFIG_FILE

    @property
    def config_exists(self) -> bool:
        return self._path.exists()

    def load(self) -> AppConfig:
        if not self._path.exists():
            return AppConfig()
        with open(self._path, "rb") as f:
            data = tomllib.load(f)
        return self._from_dict(data)

    def save(self, config: AppConfig) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with open(self._path, "w") as f:
            f.write(self._to_toml(config))

    def _from_dict(self, data: dict) -> AppConfig:
        server_data = data.get("server", {})
        server = JiraServerConfig(
            url=server_data.get("url", ""),
            email=server_data.get("email", ""),
            api_token=server_data.get("api_token", ""),
            server_type=ServerType[server_data.get("server_type", "CLOUD").upper()],
        )
        link_prefs = []
        for lp in data.get("link_preferences", []):
            link_prefs.append(
                LinkTypePreference(
                    issue_type=lp.get("issue_type", ""),
                    strategy=LinkStrategy[lp.get("strategy", "PARENT_SUBTASK").upper()],
                    link_field=lp.get("link_field", "parent"),
                )
            )
        queries = []
        for q in data.get("queries", []):
            queries.append(SavedQuery(name=q.get("name", ""), jql=q.get("jql", "")))
        # Migrate old jql_query field
        if not queries and data.get("jql_query"):
            queries.append(SavedQuery(name="Default", jql=data["jql_query"]))
        return AppConfig(
            server=server,
            project_key=data.get("project_key", ""),
            queries=queries,
            active_query_index=data.get("active_query_index", 0),
            selected_fields=data.get("selected_fields", {}),
            field_order=data.get("field_order", []),
            board_ids=[int(b) for b in data.get("board_ids", [])],
            default_field_values=data.get("default_field_values", {}),
            link_preferences=link_prefs,
        )

    def _to_toml(self, config: AppConfig) -> str:
        lines: list[str] = []
        lines.append(f"project_key = {self._toml_str(config.project_key)}")
        lines.append(f"active_query_index = {config.active_query_index}")
        if config.field_order:
            order_list = ", ".join(self._toml_str(f) for f in config.field_order)
            lines.append(f"field_order = [{order_list}]")
        if config.board_ids:
            board_list = ", ".join(str(b) for b in config.board_ids)
            lines.append(f"board_ids = [{board_list}]")
        lines.append("")
        lines.append("[server]")
        lines.append(f"url = {self._toml_str(config.server.url)}")
        lines.append(f"email = {self._toml_str(config.server.email)}")
        lines.append(f"api_token = {self._toml_str(config.server.api_token)}")
        lines.append(f"server_type = {self._toml_str(config.server.server_type.name)}")
        lines.append("")
        for q in config.queries:
            lines.append("[[queries]]")
            lines.append(f"name = {self._toml_str(q.name)}")
            lines.append(f"jql = {self._toml_str(q.jql)}")
            lines.append("")
        if config.default_field_values:
            lines.append("[default_field_values]")
            for fid, val in config.default_field_values.items():
                lines.append(f"{self._toml_key(fid)} = {self._toml_value(val)}")
            lines.append("")
        lines.append("[selected_fields]")
        for issue_type, fields in config.selected_fields.items():
            field_list = ", ".join(self._toml_str(f) for f in fields)
            lines.append(f"{self._toml_key(issue_type)} = [{field_list}]")
        lines.append("")
        for lp in config.link_preferences:
            lines.append("[[link_preferences]]")
            lines.append(f"issue_type = {self._toml_str(lp.issue_type)}")
            lines.append(f"strategy = {self._toml_str(lp.strategy.name)}")
            lines.append(f"link_field = {self._toml_str(lp.link_field)}")
            lines.append("")
        return "\n".join(lines) + "\n"

    def _toml_str(self, value: str) -> str:
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'

    def _toml_key(self, key: str) -> str:
        if all(c.isalnum() or c in "-_" for c in key):
            return key
        return self._toml_str(key)

    def _toml_value(self, value: object) -> str:
        if value is None:
            return '""'
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, int):
            return str(value)
        if isinstance(value, str):
            return self._toml_str(value)
        return self._toml_str(str(value))
