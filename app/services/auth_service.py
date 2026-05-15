from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token_safe,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.repositories.workspace_repository import WorkspaceRepository
from app.services.email_service import send_email


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)
        self.workspaces = WorkspaceRepository(db)

    def register(self, email: str, password: str, full_name: str | None) -> dict[str, Any]:
        email = email.strip().lower()
        if self.users.get_by_email(email):
            raise ConflictError("Email already registered")
        user = self.users.create(email=email, hashed_password=hash_password(password), full_name=full_name)
        self._accept_pending_invites(user)
        self.db.commit()
        self.db.refresh(user)
        return self._tokens_for_user(user)

    def login(self, email: str, password: str) -> dict[str, Any]:
        email = email.strip().lower()
        user = self.users.get_by_email(email)
        if user is None or not verify_password(password, user.hashed_password):
            raise BadRequestError("Invalid email or password")
        return self._tokens_for_user(user)

    def refresh(self, refresh_token: str) -> dict[str, Any]:
        payload = decode_token_safe(refresh_token)
        if not payload or payload.get("type") != "refresh":
            raise BadRequestError("Invalid refresh token")
        sub = payload.get("sub")
        if not sub:
            raise BadRequestError("Invalid refresh token")
        user = self.users.get_by_id(int(sub))
        if user is None:
            raise NotFoundError("User not found")
        return self._tokens_for_user(user)

    def me(self, user: User) -> dict[str, Any]:
        return {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "created_at": user.created_at,
        }

    def _tokens_for_user(self, user: User) -> dict[str, Any]:
        return {
            "access_token": create_access_token(str(user.id)),
            "refresh_token": create_refresh_token(str(user.id)),
            "token_type": "bearer",
        }

    def _accept_pending_invites(self, user: User) -> None:
        invites = self.workspaces.list_invites_by_email(user.email)
        for inv in invites:
            if self.workspaces.get_membership(inv.workspace_id, user.id) is None:
                self.workspaces.add_member(inv.workspace_id, user.id, role="member")
            self.workspaces.fulfill_invite(inv)
            send_email(
                user.email,
                "You joined a workspace on TaskFlow",
                f"You have been added to workspace id {inv.workspace_id} from a pending invite.",
            )
