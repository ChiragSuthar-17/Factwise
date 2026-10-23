"""Request parsing and field validation shared by all services."""
import json
import uuid
from datetime import datetime, timezone

from .constants import MAX_TEAM_USERS
from .errors import ValidationError


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id() -> str:
    return uuid.uuid4().hex


def parse_json(request) -> dict:
    if not isinstance(request, str):
        raise ValidationError("request must be a JSON string")
    try:
        data = json.loads(request)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"invalid JSON: {exc.msg}") from None
    if not isinstance(data, dict):
        raise ValidationError("request must be a JSON object")
    return data


def required_str(data: dict, key: str, max_len: int) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"'{key}' is required and must be a non-empty string")
    value = value.strip()
    if len(value) > max_len:
        raise ValidationError(f"'{key}' can be at most {max_len} characters")
    return value


def optional_str(data: dict, key: str, max_len: int, default: str = "") -> str:
    if data.get(key) is None:
        return default
    value = data[key]
    if not isinstance(value, str):
        raise ValidationError(f"'{key}' must be a string")
    value = value.strip()
    if len(value) > max_len:
        raise ValidationError(f"'{key}' can be at most {max_len} characters")
    return value


def required_id(data: dict, key: str = "id") -> str:
    return required_str(data, key, 64)


def id_list(data: dict, key: str = "users") -> list:
    """Non-empty list of ids, de-duplicated (order kept), at most MAX_TEAM_USERS."""
    value = data.get(key)
    if not isinstance(value, list) or not value:
        raise ValidationError(f"'{key}' must be a non-empty list of ids")
    out = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValidationError(f"'{key}' must contain only non-empty strings")
        if item not in out:
            out.append(item)
    if len(out) > MAX_TEAM_USERS:
        raise ValidationError(f"at most {MAX_TEAM_USERS} users per request")
    return out


def timestamp(data: dict, key: str = "creation_time") -> str:
    """Caller supplied ISO-8601 time if given (validated), otherwise 'now'."""
    value = data.get(key)
    if value is None:
        return now_iso()
    if not isinstance(value, str):
        raise ValidationError(f"'{key}' must be an ISO-8601 date:time string")
    try:
        datetime.fromisoformat(value)
    except ValueError:
        raise ValidationError(f"'{key}' must be an ISO-8601 date:time string") from None
    return value
