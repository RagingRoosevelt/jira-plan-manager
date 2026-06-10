from __future__ import annotations

import json
import re
import urllib.request
import urllib.error
import urllib.parse
from base64 import b64encode

from ..models.config import AppConfig, ServerType, LinkStrategy
from ..models.issue import Issue


class JiraService:
    def __init__(self, config: AppConfig) -> None:
        self._config = config
        url = config.server.url.rstrip("/")
        if url and not url.startswith(("http://", "https://")):
            url = "https://" + url
        self._base_url = url
        all_fields: set[str] = set()
        for fields in config.selected_fields.values():
            all_fields.update(fields)
        all_fields.add("summary")
        all_fields.add("issuetype")
        all_fields.add("parent")
        self._request_fields = sorted(all_fields)
        self._field_names: dict[str, str] = {}
        self._field_types: dict[str, str] = {}
        self._field_custom_types: dict[str, str] = {}
        self._field_allowed_values: dict[str, dict[str, list[dict]]] = {}
        self._required_fields: dict[str, set[str]] = {}

    @property
    def field_names(self) -> dict[str, str]:
        return self._field_names

    @property
    def field_types(self) -> dict[str, str]:
        return self._field_types

    @property
    def field_custom_types(self) -> dict[str, str]:
        return self._field_custom_types

    @property
    def field_allowed_values(self) -> dict[str, dict[str, list[dict]]]:
        return self._field_allowed_values

    @property
    def required_fields(self) -> dict[str, set[str]]:
        return self._required_fields

    def load_field_names(self) -> None:
        try:
            fields = self.get_fields()
            self._field_names = {
                f.get("id", ""): f.get("name", f.get("id", ""))
                for f in fields
            }
            self._field_types = {
                f.get("id", ""): f.get("schema", {}).get("type", "")
                for f in fields
            }
            self._field_custom_types = {
                f.get("id", ""): f.get("schema", {}).get("custom", "")
                for f in fields
            }
        except Exception:
            pass

    def load_required_fields(self, project_key: str) -> None:
        project_key = project_key.upper()
        try:
            data = self._get(f"/issue/createmeta/{project_key}/issuetypes")
            for it in data.get("values", []):
                type_name = it.get("name", "")
                type_id = it.get("id", "")
                if type_name not in self._config.selected_fields:
                    continue
                try:
                    fields_data = self._get(
                        f"/issue/createmeta/{project_key}/issuetypes/{type_id}"
                    )
                    required = set()
                    for f in fields_data.get("values", []):
                        if f.get("required"):
                            required.add(f.get("fieldId", ""))
                    self._required_fields[type_name] = required
                except Exception:
                    pass
        except Exception:
            pass

    def load_field_metadata(self, project_key: str, jql: str = "") -> None:
        project_key = project_key.upper()
        selected = set()
        for fields in self._config.selected_fields.values():
            selected.update(fields)

        global_avs: dict[str, list[dict]] = {}
        if "priority" in selected:
            try:
                priorities = self._get("/priority")
                allowed_ids = None
                try:
                    scheme = self._get(f"/project/{project_key}/priorityscheme")
                    allowed_ids = set(str(oid) for oid in scheme.get("optionIds", []))
                except Exception:
                    pass
                global_avs["priority"] = [
                    {"name": p.get("name", ""), "id": p.get("id", "")}
                    for p in priorities
                    if allowed_ids is None or str(p.get("id", "")) in allowed_ids
                ]
            except Exception:
                pass
        if "resolution" in selected:
            try:
                resolutions = self._get("/resolution")
                global_avs["resolution"] = [
                    {"name": r.get("name", ""), "id": r.get("id", "")}
                    for r in resolutions
                ]
            except Exception:
                pass

        statuses_by_type: dict[str, list[dict]] = {}
        if "status" in selected:
            try:
                data = self._get(f"/project/{project_key}/statuses")
                for it in data:
                    type_name = it.get("name", "")
                    statuses_by_type[type_name] = [
                        {"name": s.get("name", ""), "id": s.get("id", "")}
                        for s in it.get("statuses", [])
                    ]
            except Exception:
                pass

        sprint_fields = [
            fid for fid in selected
            if "sprint" in self._field_custom_types.get(fid, "").lower()
        ]
        if sprint_fields and self._config.board_ids:
            all_sprints: list[dict] = []
            seen_ids: set[str] = set()
            for board_id in self._config.board_ids:
                try:
                    sprints = self.get_board_sprints(board_id)
                    for s in sprints:
                        if s["id"] not in seen_ids:
                            seen_ids.add(s["id"])
                            all_sprints.append(s)
                except Exception:
                    pass
            if all_sprints:
                for fid in sprint_fields:
                    global_avs[fid] = all_sprints

        option_fields = [
            fid for fid in selected
            if self._field_types.get(fid) == "option" and fid not in global_avs
        ]
        for fid in option_fields:
            try:
                cf_id = fid.replace("customfield_", "")
                seen: dict[str, dict] = {}
                self._fetch_field_suggestions(cf_id, "", seen)
                if seen:
                    global_avs[fid] = sorted(seen.values(), key=lambda v: v["name"])
            except Exception:
                pass

        for type_name in self._config.selected_fields:
            type_avs = dict(global_avs)
            if type_name in statuses_by_type:
                type_avs["status"] = statuses_by_type[type_name]
            if type_avs:
                self._field_allowed_values[type_name] = type_avs

    @property
    def _api_path(self) -> str:
        if self._config.server.server_type == ServerType.CLOUD:
            return "/rest/api/3"
        return "/rest/api/2"

    def _auth_header(self) -> str:
        if self._config.server.server_type == ServerType.DATA_CENTER:
            return "Bearer " + self._config.server.api_token
        creds = f"{self._config.server.email}:{self._config.server.api_token}"
        return "Basic " + b64encode(creds.encode()).decode()

    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        url = self._base_url + self._api_path + path
        data = json.dumps(body).encode() if body else None
        req = urllib.request.Request(url, data=data, method=method)
        req.add_header("Authorization", self._auth_header())
        req.add_header("Content-Type", "application/json")
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req) as resp:
            content = resp.read().decode()
            if not content:
                return {}
            return json.loads(content)

    def _get(self, path: str) -> dict:
        return self._request("GET", path)

    def _post(self, path: str, body: dict) -> dict:
        return self._request("POST", path, body)

    def _put(self, path: str, body: dict) -> dict:
        return self._request("PUT", path, body)

    def search_issues(self, jql: str, fields: list[str] | None = None) -> list[Issue]:
        params = {"jql": jql, "maxResults": 100}
        request_fields = fields or self._request_fields
        params["fields"] = ",".join(request_fields)
        query = urllib.parse.urlencode(params)
        data = self._get(f"/search?{query}")
        return [self._parse_issue(raw) for raw in data.get("issues", [])]

    def fetch_children(self, parent_key: str) -> list[Issue]:
        jql = f"parent = {parent_key} ORDER BY rank ASC"
        try:
            return self.search_issues(jql)
        except Exception:
            return []

    def fetch_epic_children(self, epic_key: str) -> list[Issue]:
        jql = f"\"Epic Link\" = {epic_key} ORDER BY rank ASC"
        try:
            return self.search_issues(jql)
        except Exception:
            jql = f"parentEpic = {epic_key} ORDER BY rank ASC"
            try:
                return self.search_issues(jql)
            except Exception:
                return []

    def fetch_descendants(
        self, root: Issue, on_progress: callable = None
    ) -> None:
        children = self.fetch_children(root.key)
        epic_children = self.fetch_epic_children(root.key)
        seen_keys = {c.key for c in children}
        for ec in epic_children:
            if ec.key not in seen_keys:
                children.append(ec)
        root.children = children
        for child in children:
            child.parent_key = root.key
            if on_progress:
                on_progress(child.key, child.summary)
            self.fetch_descendants(child, on_progress)

    def create_issue(self, issue: Issue) -> str:
        project_key = self._config.project_key or (
            issue.parent_key.split("-")[0] if issue.parent_key else issue.key.split("-")[0]
        )
        body: dict = {
            "fields": {
                "project": {"key": project_key.upper()},
                "summary": issue.summary,
                "issuetype": {"name": issue.issue_type},
                "assignee": None,
            }
        }
        if issue.fields:
            for fid, val in issue.fields.items():
                if fid not in ("issuetype", "project", "assignee") and val is not None:
                    body["fields"][fid] = val
        if issue.parent_key:
            pref = self._find_link_preference(issue.issue_type)
            if pref and pref.strategy == LinkStrategy.EPIC_LINK:
                link_field = pref.link_field if pref.link_field else "customfield_10006"
                body["fields"][link_field] = issue.parent_key
            else:
                body["fields"]["parent"] = {"key": issue.parent_key}
        result = self._post("/issue", body)
        return result["key"]

    def update_issue(self, key: str, fields: dict[str, object]) -> None:
        formatted = {k: self._format_field_value(k, v) for k, v in fields.items()}
        self._put(f"/issue/{key}", {"fields": formatted})

    def _format_field_value(self, field_id: str, value: object) -> object:
        if not isinstance(value, str):
            return value
        field_type = self._field_types.get(field_id, "")
        if field_type == "option":
            if not value or value in ("None", "null"):
                return None
            return {"value": value}
        if field_type == "array":
            custom = self._field_custom_types.get(field_id, "")
            if "option" in custom.lower():
                items = [v.strip() for v in value.split(",") if v.strip() and v.strip() not in ("None", "null")]
                return [{"value": v} for v in items]
        return value

    def delete_issue(self, key: str) -> None:
        self._request("DELETE", f"/issue/{key}")

    def fetch_issues_by_keys(self, keys: list[str]) -> list[Issue]:
        if not keys:
            return []
        jql = f"key in ({','.join(keys)})"
        return self.search_issues(jql)

    def get_fields(self) -> list[dict]:
        return self._get("/field")

    def get_issue_types(self) -> list[dict]:
        return self._get("/issuetype")

    def get_create_meta(self, project_key: str) -> dict[str, list[dict]]:
        params = urllib.parse.urlencode({
            "projectKeys": project_key,
            "expand": "projects.issuetypes.fields",
        })
        data = self._get(f"/issue/createmeta?{params}")
        result: dict[str, list[dict]] = {}
        for project in data.get("projects", []):
            for issue_type in project.get("issuetypes", []):
                type_name = issue_type.get("name", "")
                fields = []
                for field_id, field_info in issue_type.get("fields", {}).items():
                    allowed = field_info.get("allowedValues", [])
                    fields.append({
                        "id": field_id,
                        "name": field_info.get("name", field_id),
                        "required": field_info.get("required", False),
                        "custom": field_id.startswith("customfield_"),
                        "allowed_values": [
                            {"name": v.get("name", v.get("value", "")), "id": v.get("id", "")}
                            for v in allowed
                        ] if allowed else [],
                    })
                result[type_name] = fields
        return result

    def search_users(self, query: str) -> list[dict]:
        params = urllib.parse.urlencode({"username": query, "maxResults": 10})
        results = self._get(f"/user/search?{params}")
        return [
            {
                "name": u.get("name", ""),
                "displayName": u.get("displayName", ""),
                "key": u.get("key", ""),
            }
            for u in results
        ]

    def get_board_sprints(self, board_id: int) -> list[dict]:
        url = self._base_url + f"/rest/agile/1.0/board/{board_id}/sprint?state=active,future&maxResults=50"
        req = urllib.request.Request(url)
        req.add_header("Authorization", self._auth_header())
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode())
        return [
            {"name": s.get("name", ""), "id": str(s.get("id", ""))}
            for s in data.get("values", [])
        ]

    def search_boards(self, query: str = "", project_key: str = "") -> list[dict]:
        params = {"maxResults": 50}
        if query:
            params["name"] = query
        if project_key:
            params["projectKeyOrId"] = project_key.upper()
        url = self._base_url + f"/rest/agile/1.0/board?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url)
        req.add_header("Authorization", self._auth_header())
        req.add_header("Accept", "application/json")
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode())
        return [
            {"id": b.get("id", 0), "name": b.get("name", ""), "type": b.get("type", "")}
            for b in data.get("values", [])
        ]

    def _fetch_field_suggestions(self, cf_id: str, prefix: str, seen: dict[str, dict]) -> None:
        params = {"fieldName": f"cf[{cf_id}]"}
        if prefix:
            params["fieldValue"] = prefix
        data = self._get(
            f"/jql/autocompletedata/suggestions?{urllib.parse.urlencode(params)}"
        )
        results = data.get("results", [])
        for r in results:
            val = r.get("value", "").strip('"')
            if val and val not in seen:
                seen[val] = {
                    "name": re.sub(r"<[^>]+>", "", r.get("displayName", "")),
                    "id": val,
                }
        if len(results) < 15:
            return
        # Find common prefix of all results, then query each possible next char
        values = [r.get("value", "").strip('"') for r in results]
        common = values[0]
        for v in values[1:]:
            while not v.startswith(common):
                common = common[:-1]
            if not common:
                break
        if not common:
            return
        for c in "0123456789abcdefghijklmnopqrstuvwxyz":
            sub_prefix = common + c
            sub_params = {"fieldName": f"cf[{cf_id}]", "fieldValue": sub_prefix}
            try:
                data2 = self._get(
                    f"/jql/autocompletedata/suggestions?{urllib.parse.urlencode(sub_params)}"
                )
                for r in data2.get("results", []):
                    val = r.get("value", "").strip('"')
                    if val and val not in seen:
                        seen[val] = {
                            "name": re.sub(r"<[^>]+>", "", r.get("displayName", "")),
                            "id": val,
                        }
            except Exception:
                pass

    @staticmethod
    def parse_sprint_string(sprint_str: str) -> dict:
        match = re.search(r'\[(.+)\]', sprint_str)
        if not match:
            return {}
        pairs = match.group(1)
        result = {}
        for part in re.findall(r'(\w+)=([^,\]]*)', pairs):
            result[part[0]] = part[1] if part[1] != "<null>" else None
        return result

    def test_connection(self) -> bool:
        self._get("/myself")
        return True

    def _find_link_preference(self, issue_type: str):
        for pref in self._config.link_preferences:
            if pref.issue_type == issue_type:
                return pref
        return None

    def _parse_issue(self, raw: dict) -> Issue:
        fields = raw.get("fields", {})
        summary = fields.pop("summary", "")
        issue_type = fields.get("issuetype", {}).get("name", "")
        parent_key = None
        if parent := fields.get("parent"):
            parent_key = parent.get("key")
        return Issue(
            key=raw["key"],
            issue_type=issue_type,
            summary=summary,
            parent_key=parent_key,
            fields=fields,
        )
