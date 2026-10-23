import json
import tempfile
from pathlib import Path

from django.test import Client, SimpleTestCase

from . import container
from .errors import ConflictError, NotFoundError, ValidationError


def j(**kw):
    return json.dumps(kw)


class Base(SimpleTestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.reload()
        self.alice = self.user("alice")
        self.bob = self.user("bob")

    def reload(self):
        """(Re)build services from the same folder - simulates an app restart."""
        self.svc = container.build_services(Path(self.tmp.name) / "db", Path(self.tmp.name) / "out")

    def user(self, name):
        return json.loads(self.svc.users.create_user(j(name=name, display_name=name.title())))["id"]

    def team(self, name="core", admin=None):
        return json.loads(self.svc.teams.create_team(
            j(name=name, description="d", admin=admin or self.alice)))["id"]

    def board(self, team, name="sprint"):
        return json.loads(self.svc.boards.create_board(j(name=name, team_id=team)))["id"]

    def task(self, board, title="t1", user=None):
        return json.loads(self.svc.boards.add_task(
            j(board_id=board, title=title, description="x", user_id=user or self.alice)))["id"]


class UserTests(Base):
    def test_unique_case_insensitive_and_limits(self):
        with self.assertRaises(ConflictError):
            self.user("ALICE")
        with self.assertRaises(ValidationError):
            self.svc.users.create_user(j(name="x" * 65, display_name="d"))
        with self.assertRaises(ValidationError):
            self.svc.users.create_user("not json")
        with self.assertRaises(ValidationError):
            self.svc.users.create_user(j(name="  ", display_name="d"))

    def test_update_rules(self):
        self.svc.users.update_user(j(id=self.alice, user={"name": "alice", "display_name": "A"}))
        self.assertEqual(json.loads(self.svc.users.describe_user(j(id=self.alice)))["display_name"], "A")
        with self.assertRaises(ValidationError):
            self.svc.users.update_user(j(id=self.alice, user={"name": "new"}))
        with self.assertRaises(NotFoundError):
            self.svc.users.describe_user(j(id="nope"))

    def test_persistence_survives_restart(self):
        self.reload()
        names = [u["name"] for u in json.loads(self.svc.users.list_users())]
        self.assertEqual(names, ["alice", "bob"])
        with self.assertRaises(ConflictError):  # indexes rebuilt from disk
            self.user("bob")


class TeamTests(Base):
    def test_create_and_unique(self):
        t = self.team()
        self.assertEqual(json.loads(self.svc.teams.list_team_users(j(id=t)))[0]["name"], "alice")
        with self.assertRaises(ConflictError):
            self.team("CORE")
        with self.assertRaises(NotFoundError):
            self.team("other", admin="ghost")

    def test_members_cap_and_atomicity(self):
        t = self.team()
        ids = [self.user(f"u{i}") for i in range(50)]
        with self.assertRaises(ConflictError):  # 1 admin + 50 > 50
            self.svc.teams.add_users_to_team(j(id=t, users=ids))
        self.assertEqual(len(json.loads(self.svc.teams.list_team_users(j(id=t)))), 1)
        self.svc.teams.add_users_to_team(j(id=t, users=ids[:49] + [self.alice]))  # idempotent
        self.assertEqual(len(json.loads(self.svc.teams.list_team_users(j(id=t)))), 50)
        with self.assertRaises(ValidationError):
            self.svc.teams.add_users_to_team(j(id=t, users=["ghost"]))

    def test_remove_and_admin_rules(self):
        t = self.team()
        self.svc.teams.add_users_to_team(j(id=t, users=[self.bob]))
        with self.assertRaises(ConflictError):
            self.svc.teams.remove_users_from_team(j(id=t, users=[self.alice]))
        self.svc.teams.remove_users_from_team(j(id=t, users=[self.bob]))
        with self.assertRaises(ValidationError):
            self.svc.teams.remove_users_from_team(j(id=t, users=[self.bob]))

    def test_update_team_and_user_teams(self):
        t = self.team()
        t2 = self.team("other")
        with self.assertRaises(ConflictError):
            self.svc.teams.update_team(j(id=t2, team={"name": "core"}))
        self.svc.teams.update_team(j(id=t, team={"name": "core", "admin": self.bob}))
        self.assertEqual(json.loads(self.svc.teams.describe_team(j(id=t)))["admin"], self.bob)
        self.assertEqual(len(json.loads(self.svc.users.get_user_teams(j(id=self.bob)))), 1)
        self.assertEqual(len(json.loads(self.svc.users.get_user_teams(j(id=self.alice)))), 2)


class BoardTests(Base):
    def test_board_rules(self):
        t = self.team()
        b = self.board(t)
        with self.assertRaises(ConflictError):
            self.board(t, "SPRINT")
        self.board(self.team("t2"), "sprint")  # same name, different team is fine
        with self.assertRaises(ValidationError):
            self.svc.boards.create_board(j(name="n", description="d" * 129, team_id=t))
        self.assertEqual(len(json.loads(self.svc.boards.list_boards(j(id=t)))), 1)
        self.assertTrue(b)

    def test_task_rules_and_close(self):
        t = self.team()
        b = self.board(t)
        with self.assertRaises(ValidationError):  # bob is not in the team
            self.task(b, user=self.bob)
        task = self.task(b)
        with self.assertRaises(ConflictError):
            self.task(b, "T1")
        with self.assertRaises(ValidationError):
            self.svc.boards.update_task_status(j(id=task, status="DONE"))
        with self.assertRaises(ConflictError):  # task not complete
            self.svc.boards.close_board(j(id=b))
        self.svc.boards.update_task_status(j(id=task, status="COMPLETE"))
        self.svc.boards.close_board(j(id=b))
        self.assertEqual(json.loads(self.svc.boards.list_boards(j(id=t))), [])
        with self.assertRaises(ConflictError):
            self.task(b, "t2")
        with self.assertRaises(ConflictError):
            self.svc.boards.update_task_status(j(id=task, status="OPEN"))
        with self.assertRaises(ConflictError):
            self.svc.boards.close_board(j(id=b))

    def test_export(self):
        t = self.team()
        b = self.board(t)
        t1 = self.task(b, "Design API")
        self.task(b, "Write docs")
        self.svc.boards.update_task_status(j(id=t1, status="IN_PROGRESS"))
        name = json.loads(self.svc.boards.export_board(j(id=b)))["out_file"]
        text = (Path(self.tmp.name) / "out" / name).read_text(encoding="utf-8")
        for needle in ("PROJECT BOARD", "Design API", "IN_PROGRESS (1)", "0/2", "Alice (alice)"):
            self.assertIn(needle, text)


class HttpTests(Base):
    def setUp(self):
        super().setUp()
        original = container.get_services
        self.addCleanup(setattr, container, "get_services", original)
        container.get_services = lambda: self.svc  # route views to temp storage
        self.client = Client()

    def test_roundtrip_and_errors(self):
        r = self.client.post("/api/users/create/", j(name="carl", display_name="Carl"),
                             content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertIn("id", r.json())
        dup = self.client.post("/api/users/create/", j(name="carl", display_name="C"),
                               content_type="application/json")
        self.assertEqual(dup.status_code, 409)
        bad = self.client.post("/api/users/describe/", "{", content_type="application/json")
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(self.client.get("/api/users/list/").status_code, 200)
        self.assertEqual(self.client.get("/api/users/create/").status_code, 405)
        self.assertEqual(self.client.get("/api/nope/x/").status_code, 404)
