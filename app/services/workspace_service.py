from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.exceptions import BadRequestError, ConflictError, ForbiddenError, NotFoundError
from app.models.user import User
from app.models.workspace import WorkspaceMember
from app.repositories.user_repository import UserRepository
from app.repositories.workspace_repository import WorkspaceRepository
from app.services.cache_service import CacheService
from app.services.email_service import send_email


class WorkspaceService:
    def __init__(self, db: Session):
        self.db = db
        self.workspaces = WorkspaceRepository(db)
        self.users = UserRepository(db)
        self.cache = CacheService()

    def create(self, user: User, name: str, description: str | None) -> dict[str, Any]:
        ws = self.workspaces.create(name=name, description=description, owner_id=user.id)
        self.workspaces.add_member(ws.id, user.id, role="owner")
        self.db.commit()
        self.db.refresh(ws)
        self.cache.invalidate_workspace(ws.id)
        return self._serialize_summary(ws)

    def list_mine(self, user: User) -> list[dict[str, Any]]:
        rows = self.workspaces.list_for_user(user.id)
        return [self._serialize_summary(w) for w in rows]

    def get_detail(self, user: User, workspace_id: int, use_cache: bool = True) -> dict[str, Any]:
        self._require_member(workspace_id, user.id)
        if use_cache:
            cached = self.cache.get_workspace_json(workspace_id)
            if cached:
                return cached
        ws = self.workspaces.get_by_id_with_members(workspace_id)
        if ws is None:
            raise NotFoundError("Workspace not found")
        data = {
            "id": ws.id,
            "name": ws.name,
            "description": ws.description,
            "owner_id": ws.owner_id,
            "created_at": ws.created_at,
            "members": [
                {
                    "user_id": m.user_id,
                    "role": m.role,
                    "email": m.user.email,
                    "full_name": m.user.full_name,
                }
                for m in ws.members
            ],
        }
        self.cache.set_workspace_json(workspace_id, data)
        return data

    def update(self, user: User, workspace_id: int, name: str | None, description: str | None) -> dict[str, Any]:
        ws = self.workspaces.get_by_id(workspace_id)
        if ws is None:
            raise NotFoundError("Workspace not found")
        self._require_owner(ws, user.id)
        if name is not None:
            ws.name = name
        if description is not None:
            ws.description = description
        self.db.commit()
        self.db.refresh(ws)
        self.cache.invalidate_workspace(workspace_id)
        return self.get_detail(user, workspace_id, use_cache=False)

    def invite(self, user: User, workspace_id: int, email: str) -> dict[str, Any]:
        ws = self.workspaces.get_by_id(workspace_id)
        if ws is None:
            raise NotFoundError("Workspace not found")
        self._require_owner(ws, user.id)
        email_norm = email.strip().lower()
        target = self.users.get_by_email(email_norm)
        if target:
            if self.workspaces.get_membership(workspace_id, target.id):
                raise ConflictError("User is already a member")
            self.workspaces.add_member(workspace_id, target.id, role="member")
            self.db.commit()
            send_email(
                target.email,
                f"You were added to workspace {ws.name}",
                f"{user.email} added you to the TaskFlow workspace '{ws.name}'.",
            )
            self.cache.invalidate_workspace(workspace_id)
            return {"status": "added", "email": target.email}
        if self.workspaces.get_invite(workspace_id, email_norm):
            raise ConflictError("Invite already pending for this email")
        self.workspaces.create_invite(workspace_id, email_norm, user.id)
        self.db.commit()
        send_email(
            email_norm,
            f"Invitation to workspace {ws.name}",
            f"You have been invited to join '{ws.name}' on TaskFlow. "
            f"Create an account with this email address to accept.",
        )
        self.cache.invalidate_workspace(workspace_id)
        return {"status": "invited", "email": email_norm}

    def remove_member(self, user: User, workspace_id: int, member_user_id: int) -> None:
        ws = self.workspaces.get_by_id(workspace_id)
        if ws is None:
            raise NotFoundError("Workspace not found")
        self._require_owner(ws, user.id)
        if member_user_id == ws.owner_id:
            raise BadRequestError("Cannot remove the workspace owner")
        m = self.workspaces.get_membership(workspace_id, member_user_id)
        if m is None:
            raise NotFoundError("Member not found")
        self.workspaces.remove_member(m)
        self.db.commit()
        self.cache.invalidate_workspace(workspace_id)

    def _require_member(self, workspace_id: int, user_id: int) -> WorkspaceMember:
        m = self.workspaces.get_membership(workspace_id, user_id)
        if m is None:
            raise ForbiddenError("You do not have access to this workspace")
        return m

    def _require_owner(self, ws, user_id: int) -> None:
        if ws.owner_id != user_id:
            raise ForbiddenError("Owner only")

    def _serialize_summary(self, ws) -> dict[str, Any]:
        return {
            "id": ws.id,
            "name": ws.name,
            "description": ws.description,
            "owner_id": ws.owner_id,
            "created_at": ws.created_at,
        }
