from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto


class ServerType(Enum):
    CLOUD = auto()
    DATA_CENTER = auto()


class LinkStrategy(Enum):
    PARENT_SUBTASK = auto()
    EPIC_LINK = auto()


@dataclass
class JiraServerConfig:
    url: str = ""
    email: str = ""
    api_token: str = ""
    server_type: ServerType = ServerType.CLOUD


@dataclass
class LinkTypePreference:
    issue_type: str = ""
    strategy: LinkStrategy = LinkStrategy.PARENT_SUBTASK
    link_field: str = "parent"


@dataclass
class SavedQuery:
    name: str = ""
    jql: str = ""


@dataclass
class AppConfig:
    server: JiraServerConfig = field(default_factory=JiraServerConfig)
    project_key: str = ""
    queries: list[SavedQuery] = field(default_factory=list)
    active_query_index: int = 0
    selected_fields: dict[str, list[str]] = field(default_factory=dict)
    field_order: list[str] = field(default_factory=list)
    board_ids: list[int] = field(default_factory=list)
    default_field_values: dict[str, object] = field(default_factory=dict)
    link_preferences: list[LinkTypePreference] = field(default_factory=list)

    @property
    def active_query(self) -> SavedQuery | None:
        if 0 <= self.active_query_index < len(self.queries):
            return self.queries[self.active_query_index]
        return None

    @property
    def jql_query(self) -> str:
        q = self.active_query
        return q.jql if q else ""
