class UserBase:
    """Base interface for user APIs (see task statement for request/response JSON)."""

    def create_user(self, request: str) -> str: pass
    def list_users(self) -> str: pass
    def describe_user(self, request: str) -> str: pass
    def update_user(self, request: str) -> str: pass
    def get_user_teams(self, request: str) -> str: pass
