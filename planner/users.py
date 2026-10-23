import json

from user_base import UserBase

from .constants import MAX_NAME
from .errors import ValidationError
from .validation import new_id, now_iso, parse_json, required_id, required_str


class UserService(UserBase):
    def __init__(self, storage):
        self._users = storage.users
        self._teams = storage.teams

    def create_user(self, request: str) -> str:
        data = parse_json(request)
        user = {
            "id": new_id(),
            "name": required_str(data, "name", MAX_NAME),
            "display_name": required_str(data, "display_name", MAX_NAME),
            "creation_time": now_iso(),
        }
        self._users.insert(user)
        return json.dumps({"id": user["id"]})

    def list_users(self) -> str:
        return json.dumps([
            {k: u[k] for k in ("id", "name", "display_name", "creation_time")}
            for u in self._users.all()
        ])

    def describe_user(self, request: str) -> str:
        user = self._users.require(required_id(parse_json(request)), "User")
        return json.dumps({k: user[k] for k in ("id", "name", "display_name", "creation_time")})

    def update_user(self, request: str) -> str:
        data = parse_json(request)
        user = self._users.require(required_id(data), "User")
        changes = data.get("user")
        if not isinstance(changes, dict) or not changes:
            raise ValidationError("'user' must be a non-empty object")
        if "name" in changes and changes["name"] != user["name"]:
            raise ValidationError("user name cannot be updated")
        if "display_name" in changes:
            self._users.update(
                user["id"], {"display_name": required_str(changes, "display_name", MAX_NAME)}
            )
        return json.dumps({})

    def get_user_teams(self, request: str) -> str:
        user = self._users.require(required_id(parse_json(request)), "User")
        return json.dumps([
            {k: t[k] for k in ("id", "name", "description", "creation_time")}
            for t in self._teams.where("members", user["id"])
        ])
