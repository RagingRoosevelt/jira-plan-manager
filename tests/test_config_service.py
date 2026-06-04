import tempfile
from pathlib import Path

from jira_plan_manager.models.config import (
    AppConfig,
    JiraServerConfig,
    LinkStrategy,
    LinkTypePreference,
    SavedQuery,
    ServerType,
)
from jira_plan_manager.services.config_service import ConfigService


def test_save_and_load_roundtrip():
    with tempfile.NamedTemporaryFile(suffix=".toml", delete=False) as f:
        path = Path(f.name)

    config = AppConfig(
        server=JiraServerConfig(
            url="https://test.atlassian.net",
            email="user@test.com",
            api_token="secret123",
            server_type=ServerType.CLOUD,
        ),
        project_key="TEST",
        queries=[SavedQuery(name="Default", jql='type = Epic ORDER BY rank')],
        selected_fields={"Epic": ["summary", "priority"], "Task": ["summary"]},
        link_preferences=[
            LinkTypePreference(
                issue_type="Epic",
                strategy=LinkStrategy.EPIC_LINK,
                link_field="customfield_10014",
            )
        ],
    )

    svc = ConfigService(config_path=path)
    svc.save(config)
    loaded = svc.load()
    path.unlink()

    assert loaded.server.url == "https://test.atlassian.net"
    assert loaded.server.server_type == ServerType.CLOUD
    assert loaded.project_key == "TEST"
    assert loaded.jql_query == 'type = Epic ORDER BY rank'
    assert loaded.queries[0].name == "Default"
    assert "Epic" in loaded.selected_fields
    assert loaded.link_preferences[0].strategy == LinkStrategy.EPIC_LINK
