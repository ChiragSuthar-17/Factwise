import json

from team_base import TeamBase

from .constants import MAX_DESCRIPTION, MAX_NAME, MAX_TEAM_USERS
from .errors import ConflictError, ValidationError
from .validation import (
    id_list, new_id, now_iso, optional_str, parse_json, required_id, required_str,
)

_PUBLIC = ("id", "name", "description", "creation_time", "admin")


class TeamService(TeamBase):
    """The team admin is always a member of the team (and cannot be removed)."""

    def __init__(self, storage):
        self._users = storage.users
        self._teams = storage.teams

    def create_team(self, request: str) -> str:
        data = parse_json(request)
        admin = required_id(data, "admin")
        self._users.require(admin, "User")
        team = {
            "id": new_id(),
            "name": required_str(data, "name", MAX_NAME),
            "description": optional_str(data, "description", MAX_DESCRIPTION),
            "admin": admin,
            "members": [admin],
            "creation_time": now_iso(),
        }
        self._teams.insert(team)
        return json.dumps({"id": team["id"]})

    def list_teams(self) -> str:
        return json.dumps([{k: t[k] for k in _PUBLIC} for t in self._teams.all()])

    def describe_team(self, request: str) -> str:
        team = self._teams.require(required_id(parse_json(request)), "Team")
        return json.dumps({k: team[k] for k in _PUBLIC})

    def update_team(self, request: str) -> str:
        data = parse_json(request)
        team = self._teams.require(required_id(data), "Team")
        fields = data.get("team")
        if not isinstance(fields, dict) or not fields:
            raise ValidationError("'team' must be a non-empty object")
        changes = {}
        if "name" in fields:
            changes["name"] = required_str(fields, "name", MAX_NAME)
        if "description" in fields:
            changes["description"] = optional_str(fields, "description", MAX_DESCRIPTION)
        if "admin" in fields:
            admin = required_id(fields, "admin")
            self._users.require(admin, "User")
            changes["admin"] = admin
            if admin not in team["members"]:
                if len(team["members"]) >= MAX_TEAM_USERS:
                    raise ConflictError(f"a team can have at most {MAX_TEAM_USERS} users")
                changes["members"] = team["members"] + [admin]
        self._teams.update(team["id"], changes)
        return json.dumps({})

    def add_users_to_team(self, request: str):
        data = parse_json(request)
        team = self._teams.require(required_id(data), "Team")
        users = id_list(data)
        missing = [u for u in users if self._users.get(u) is None]
        if missing:
            raise ValidationError(f"unknown user ids: {missing}")
        new = [u for u in users if u not in team["members"]]  # idempotent
        if len(team["members"]) + len(new) > MAX_TEAM_USERS:
            raise ConflictError(f"a team can have at most {MAX_TEAM_USERS} users")
        if new:
            self._teams.update(team["id"], {"members": team["members"] + new})
        return json.dumps({})

    def remove_users_from_team(self, request: str):
        data = parse_json(request)
        team = self._teams.require(required_id(data), "Team")
        users = id_list(data)
        not_members = [u for u in users if u not in team["members"]]
        if not_members:
            raise ValidationError(f"users not in team: {not_members}")
        if team["admin"] in users:
            raise ConflictError("the team admin cannot be removed; change the admin first")
        self._teams.update(
            team["id"], {"members": [m for m in team["members"] if m not in users]}
        )
        return json.dumps({})

    def list_team_users(self, request: str):
        team = self._teams.require(required_id(parse_json(request)), "Team")
        out = []
        for uid in team["members"]:
            user = self._users.get(uid)
            out.append({"id": uid, "name": user["name"], "display_name": user["display_name"]})
        return json.dumps(out)
