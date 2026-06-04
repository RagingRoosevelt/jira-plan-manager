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
class AppConfig:
    server: JiraServerConfig = field(default_factory=JiraServerConfig)
    jql_query: str = ""
    selected_fields: dict[str, list[str]] = field(default_factory=dict)
    field_order: list[str] = field(default_factory=list)
    board_ids: list[int] = field(default_factory=list)
    link_preferences: list[LinkTypePreference] = field(default_factory=list)
