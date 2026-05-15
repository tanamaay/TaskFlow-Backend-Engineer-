from typing import Optional, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.workspace import Workspace, WorkspaceInvite, WorkspaceMember


class WorkspaceRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, workspace_id: int) -> Optional[Workspace]:
        return self.db.get(Workspace, workspace_id)

    def get_by_id_with_members(self, workspace_id: int) -> Optional[Workspace]:
        stmt = (
            select(Workspace)
            .options(joinedload(Workspace.members).joinedload(WorkspaceMember.user))
            .where(Workspace.id == workspace_id)
        )
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def list_for_user(self, user_id: int) -> Sequence[Workspace]:
        stmt = (
            select(Workspace)
            .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
            .where(WorkspaceMember.user_id == user_id)
            .order_by(Workspace.created_at.desc())
        )
        return self.db.execute(stmt).scalars().all()

    def create(self, name: str, description: str | None, owner_id: int) -> Workspace:
        ws = Workspace(name=name, description=description, owner_id=owner_id)
        self.db.add(ws)
        self.db.flush()
        return ws

    def add_member(self, workspace_id: int, user_id: int, role: str) -> WorkspaceMember:
        m = WorkspaceMember(workspace_id=workspace_id, user_id=user_id, role=role)
        self.db.add(m)
        self.db.flush()
        return m

    def get_membership(self, workspace_id: int, user_id: int) -> Optional[WorkspaceMember]:
        stmt = select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def remove_member(self, membership: WorkspaceMember) -> None:
        self.db.delete(membership)

    def list_invites_by_email(self, email: str) -> Sequence[WorkspaceInvite]:
        stmt = select(WorkspaceInvite).where(
            WorkspaceInvite.email == email, WorkspaceInvite.pending.is_(True)
        )
        return self.db.execute(stmt).scalars().all()

    def get_invite(self, workspace_id: int, email: str) -> Optional[WorkspaceInvite]:
        stmt = select(WorkspaceInvite).where(
            WorkspaceInvite.workspace_id == workspace_id,
            WorkspaceInvite.email == email,
            WorkspaceInvite.pending.is_(True),
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create_invite(
        self, workspace_id: int, email: str, invited_by_id: int
    ) -> WorkspaceInvite:
        inv = WorkspaceInvite(
            workspace_id=workspace_id, email=email, invited_by_id=invited_by_id, pending=True
        )
        self.db.add(inv)
        self.db.flush()
        return inv

    def fulfill_invite(self, invite: WorkspaceInvite) -> None:
        invite.pending = False
