"""Tiny JSON-file table with in-memory indexes.

* Each table lives in one file under ``db/`` and is fully cached in memory, so
  reads and uniqueness checks are O(1) dictionary lookups.
* Every mutation is written atomically (temp file + ``os.replace``), so a crash
  can never leave a half written file.
* Unique indexes are case-insensitive and may be composite (e.g. board name
  per team). Group indexes give O(1) "all rows where field == value" and also
  index list fields element by element (e.g. team ``members``).
"""
import json
import os
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path

from .errors import ConflictError, NotFoundError


@dataclass(frozen=True)
class Unique:
    fields: tuple
    label: str


def _norm(value):
    return value.casefold() if isinstance(value, str) else value


class Table:
    def __init__(self, path, unique=(), groups=()):
        self._path = Path(path)
        self._lock = threading.RLock()
        self._rows = {}
        self._unique = [(spec, {}) for spec in unique]
        self._groups = {field: {} for field in groups}
        self._load()

    # ---- reads -------------------------------------------------------
    def get(self, row_id):
        with self._lock:
            row = self._rows.get(row_id)
            return dict(row) if row else None

    def require(self, row_id, label):
        row = self.get(row_id)
        if row is None:
            raise NotFoundError(f"{label} '{row_id}' not found")
        return row

    def all(self):
        with self._lock:
            return [dict(r) for r in self._rows.values()]

    def where(self, field, value):
        with self._lock:
            ids = self._groups[field].get(value, ())
            return [dict(self._rows[i]) for i in ids]

    # ---- writes ------------------------------------------------------
    def insert(self, row):
        with self._lock:
            self._check_unique(row, ignore_id=None)
            self._index(row)
            self._rows[row["id"]] = row
            self._flush()

    def update(self, row_id, changes):
        with self._lock:
            old = self._rows[row_id]
            new = {**old, **changes}
            self._check_unique(new, ignore_id=row_id)
            self._unindex(old)
            self._index(new)
            self._rows[row_id] = new
            self._flush()

    # ---- internals ---------------------------------------------------
    @staticmethod
    def _key(spec, row):
        return tuple(_norm(row[f]) for f in spec.fields)

    def _check_unique(self, row, ignore_id):
        for spec, index in self._unique:
            owner = index.get(self._key(spec, row))
            if owner is not None and owner != ignore_id:
                raise ConflictError(f"{spec.label} already exists")

    def _index(self, row):
        for spec, index in self._unique:
            index[self._key(spec, row)] = row["id"]
        for field, groups in self._groups.items():
            for value in self._values(row, field):
                groups.setdefault(value, {})[row["id"]] = None

    def _unindex(self, row):
        for spec, index in self._unique:
            index.pop(self._key(spec, row), None)
        for field, groups in self._groups.items():
            for value in self._values(row, field):
                groups.get(value, {}).pop(row["id"], None)

    @staticmethod
    def _values(row, field):
        value = row.get(field)
        return value if isinstance(value, list) else [value]

    def _load(self):
        if not self._path.exists():
            return
        try:
            rows = json.loads(self._path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"corrupt data file {self._path}: {exc}") from exc
        for row in rows.values():
            self._index(row)
            self._rows[row["id"]] = row

    def _flush(self):
        self._path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self._path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(self._rows, handle)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, self._path)
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise


class Storage:
    """All tables of the application plus the export folder."""

    def __init__(self, db_dir, out_dir):
        db = Path(db_dir)
        self.out_dir = Path(out_dir)
        self.users = Table(db / "users.json", unique=[Unique(("name",), "User name")])
        self.teams = Table(
            db / "teams.json",
            unique=[Unique(("name",), "Team name")],
            groups=["members"],
        )
        self.boards = Table(
            db / "boards.json",
            unique=[Unique(("team_id", "name"), "Board name for this team")],
            groups=["team_id"],
        )
        self.tasks = Table(
            db / "tasks.json",
            unique=[Unique(("board_id", "title"), "Task title for this board")],
            groups=["board_id"],
        )
