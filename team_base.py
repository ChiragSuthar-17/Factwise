class TeamBase:
    """Base interface for team APIs (see task statement for request/response JSON)."""

    def create_team(self, request: str) -> str: pass
    def list_teams(self) -> str: pass
    def describe_team(self, request: str) -> str: pass
    def update_team(self, request: str) -> str: pass
    def add_users_to_team(self, request: str): pass
    def remove_users_from_team(self, request: str): pass
    def list_team_users(self, request: str): pass
