"""Plain-text rendering of a board (kanban style) for export_board."""
import textwrap

WIDTH = 72
SECTIONS = (("OPEN", "○"), ("IN_PROGRESS", "◐"), ("COMPLETE", "●"))


def _box(lines):
    inner = WIDTH - 4
    out = ["╔" + "═" * (WIDTH - 2) + "╗"]
    for line in lines:
        for part in textwrap.wrap(line, inner) or [""]:
            out.append("║ " + part.ljust(inner) + " ║")
    out.append("╚" + "═" * (WIDTH - 2) + "╝")
    return out


def _bar(done, total, size=30):
    filled = round(size * done / total) if total else 0
    pct = round(100 * done / total) if total else 0
    return f"[{'█' * filled}{'░' * (size - filled)}] {pct}%  ({done}/{total} tasks complete)"


def render_board(board, team, tasks, users) -> str:
    done = sum(t["status"] == "COMPLETE" for t in tasks)
    closed = board["end_time"] or "—"
    lines = _box([
        f"PROJECT BOARD  ·  {board['name']}",
        f"Team: {team['name']}    Status: {board['status']}",
        f"Created: {board['creation_time']}    Closed: {closed}",
    ])
    if board["description"]:
        lines += [""] + textwrap.wrap(board["description"], WIDTH)
    lines += ["", "PROGRESS  " + _bar(done, len(tasks)), ""]

    def who(task):
        user = users.get(task["user_id"])
        return f"{user['display_name']} ({user['name']})" if user else task["user_id"]

    for status, icon in SECTIONS:
        group = [t for t in tasks if t["status"] == status]
        lines += [f"{icon} {status} ({len(group)})", "─" * WIDTH]
        if not group:
            lines.append("  (none)")
        for i, task in enumerate(group, 1):
            lines.append(f"  {i}. {task['title']}")
            lines.append(f"     assignee: {who(task)}  ·  created: {task['creation_time']}")
            lines += ["     " + p for p in textwrap.wrap(task["description"], WIDTH - 5)]
        lines.append("")

    lines += ["WORKLOAD", "─" * WIDTH]
    by_user = {}
    for task in tasks:
        total, finished = by_user.get(who(task), (0, 0))
        by_user[who(task)] = (total + 1, finished + (task["status"] == "COMPLETE"))
    if not by_user:
        lines.append("  (no tasks yet)")
    for name, (total, finished) in sorted(by_user.items()):
        lines.append(f"  {name:<32} {'■' * total} {total} task(s), {finished} done")
    return "\n".join(lines) + "\n"
