# Team Project Planner (Django, file-persisted)

APIs for users, teams, and project boards/tasks. Each base class from the task
(`UserBase`, `TeamBase`, `ProjectBoardBase`) has a concrete implementation in
the `planner/` package. All methods take and return JSON strings and raise
`ApiError` subclasses (`ValidationError`, `NotFoundError`, `ConflictError`) on
invalid input.

## Layout
```
planner/users.py, teams.py, boards.py   concrete services (one per base class)
planner/storage.py                      JSON-file tables + in-memory indexes
planner/validation.py, errors.py        shared parsing/validation, exceptions
planner/export.py                       text rendering for export_board
planner/views.py, urls.py               thin Django HTTP layer
planner/tests.py                        unit + HTTP tests
db/   persisted data (users/teams/boards/tasks .json)      out/  board exports
```

## Run
```
pip install -r requirements.txt
python manage.py test planner
python manage.py runserver
```
HTTP: `POST /api/<service>/<action>/` with the JSON string as body (`GET`, no
body, for `list` of users/teams). Services/actions: `users` (create, list,
describe, update, teams), `teams` (create, list, describe, update, add_users,
remove_users, users), `boards` (create, close, add_task, update_task_status,
list, export). Errors return `{"error", "message"}` with 400/404/409.
The services can also be used directly: `planner.container.get_services()`.

## Design choices
* **Services are independent of HTTP.** Django is the delivery layer; the
  business logic lives in plain classes, so it is easy to test and reuse.
* **Persistence:** one JSON file per entity type, fully cached in memory with
  indexes. Uniqueness checks and lookups (tasks of a board, boards of a team,
  teams of a user) are O(1). Writes are atomic (temp file + `os.replace`) and
  each API call performs at most one write, so no cross-file inconsistency.
  Trade-off: a write rewrites its file; fine at this scale, and a DB would be
  the next step. Assumes a single server process.
* **Validation first:** a request is fully validated before anything is
  written (e.g. adding users to a team is all-or-nothing).

## Assumptions
* IDs are UUID hex strings. Timestamps are ISO-8601 (UTC); `creation_time` on
  boards/tasks is used if supplied (validated), else the current time.
* Uniqueness (user name, team name, board name per team, task title per
  board) is case-insensitive and ignores surrounding whitespace.
* `add_task` needs a `board_id` (the spec's JSON omits it, and its field
  comments for title/user_id are copy-paste typos). The assignee must be a
  member of the board's team.
* The team admin is automatically a member and cannot be removed; changing the
  admin adds the new admin to the team. Admin must be an existing user.
* Team max 50 users (adds beyond that are rejected; re-adding a member is a
  no-op). The same 50 cap is applied to the size of a remove request.
* `update_user`: `name` may be sent only if unchanged; display name max is 64
  everywhere (the spec says 64 in create and 128 in update).
* `describe_user` returns `display_name` (the spec's `description` field does
  not exist on a user). List/describe responses include `id` as an extra field.
* Closed boards are read-only (no new tasks, no status changes) and cannot be
  closed twice; a board with no tasks can be closed.
* Methods with no specified return value return `{}`.
* Removing a user from a team does not touch tasks already assigned to them.
* `export_board` writes `out/board_<name>_<id8>.txt` (overwritten on
  re-export) with a header, progress bar, OPEN/IN_PROGRESS/COMPLETE sections,
  and a per-assignee workload summary.
