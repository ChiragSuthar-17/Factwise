import json
import re

from project_board_base import ProjectBoardBase

from .constants import (
    BOARD_CLOSED, BOARD_OPEN, MAX_DESCRIPTION, MAX_NAME, TASK_COMPLETE, TASK_STATUSES,
)
from .errors import ConflictError, ValidationError
from .export import render_board
from .validation import (
    new_id, now_iso, optional_str, parse_json, required_id, required_str, timestamp,
)


class BoardService(ProjectBoardBase):
    def __init__(self, storage):
        self._s = storage

    def create_board(self, request: str):
        data = parse_json(request)
        team = self._s.teams.require(required_id(data, "team_id"), "Team")
        board = {
            "id": new_id(),
            "name": required_str(data, "name", MAX_NAME),
            "description": optional_str(data, "description", MAX_DESCRIPTION),
            "team_id": team["id"],
            "status": BOARD_OPEN,
            "creation_time": timestamp(data),
            "end_time": None,
        }
        self._s.boards.insert(board)
        return json.dumps({"id": board["id"]})

    def close_board(self, request: str) -> str:
        board = self._open_board(required_id(parse_json(request)))
        pending = [t for t in self._s.tasks.where("board_id", board["id"])
                   if t["status"] != TASK_COMPLETE]
        if pending:
            raise ConflictError(f"{len(pending)} task(s) are not COMPLETE yet")
        self._s.boards.update(board["id"], {"status": BOARD_CLOSED, "end_time": now_iso()})
        return json.dumps({})

    def add_task(self, request: str) -> str:
        data = parse_json(request)
        board = self._open_board(required_id(data, "board_id"))
        user_id = required_id(data, "user_id")
        self._s.users.require(user_id, "User")
        team = self._s.teams.require(board["team_id"], "Team")
        if user_id not in team["members"]:
            raise ValidationError("task can only be assigned to a member of the board's team")
        task = {
            "id": new_id(),
            "board_id": board["id"],
            "title": required_str(data, "title", MAX_NAME),
            "description": optional_str(data, "description", MAX_DESCRIPTION),
            "user_id": user_id,
            "status": TASK_STATUSES[0],
            "creation_time": timestamp(data),
        }
        self._s.tasks.insert(task)
        return json.dumps({"id": task["id"]})

    def update_task_status(self, request: str):
        data = parse_json(request)
        task = self._s.tasks.require(required_id(data), "Task")
        status = data.get("status")
        if status not in TASK_STATUSES:
            raise ValidationError(f"'status' must be one of {list(TASK_STATUSES)}")
        self._open_board(task["board_id"])  # closed boards are read-only
        self._s.tasks.update(task["id"], {"status": status})
        return json.dumps({})

    def list_boards(self, request: str) -> str:
        team = self._s.teams.require(required_id(parse_json(request)), "Team")
        return json.dumps([
            {"id": b["id"], "name": b["name"]}
            for b in self._s.boards.where("team_id", team["id"])
            if b["status"] == BOARD_OPEN
        ])

    def export_board(self, request: str) -> str:
        board = self._s.boards.require(required_id(parse_json(request)), "Board")
        team = self._s.teams.require(board["team_id"], "Team")
        tasks = self._s.tasks.where("board_id", board["id"])
        users = {t["user_id"]: self._s.users.get(t["user_id"]) for t in tasks}
        slug = re.sub(r"[^a-z0-9]+", "-", board["name"].lower()).strip("-")[:40] or "board"
        file_name = f"board_{slug}_{board['id'][:8]}.txt"
        self._s.out_dir.mkdir(parents=True, exist_ok=True)
        (self._s.out_dir / file_name).write_text(
            render_board(board, team, tasks, users), encoding="utf-8"
        )
        return json.dumps({"out_file": file_name})

    def _open_board(self, board_id):
        board = self._s.boards.require(board_id, "Board")
        if board["status"] != BOARD_OPEN:
            raise ConflictError("board is CLOSED")
        return board
