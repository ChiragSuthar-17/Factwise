"""Builds the services once per process (tables are cached in memory)."""
from functools import lru_cache
from types import SimpleNamespace

from django.conf import settings

from .boards import BoardService
from .storage import Storage
from .teams import TeamService
from .users import UserService


def build_services(db_dir, out_dir):
    storage = Storage(db_dir, out_dir)
    return SimpleNamespace(
        users=UserService(storage), teams=TeamService(storage), boards=BoardService(storage)
    )


@lru_cache(maxsize=1)
def get_services():
    return build_services(settings.DB_DIR, settings.OUT_DIR)
