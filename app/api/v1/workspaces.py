from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser
from app.schemas import InviteRequest, WorkspaceCreate, WorkspaceUpdate
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_workspace(payload: WorkspaceCreate, user: CurrentUser, db: Session = Depends(get_db)):
    return WorkspaceService(db).create(user, payload.name, payload.description)


@router.get("")
def list_workspaces(user: CurrentUser, db: Session = Depends(get_db)):
    return WorkspaceService(db).list_mine(user)


@router.get("/{workspace_id}")
def get_workspace(workspace_id: int, user: CurrentUser, db: Session = Depends(get_db)):
    return WorkspaceService(db).get_detail(user, workspace_id)


@router.patch("/{workspace_id}")
def update_workspace(
    workspace_id: int, payload: WorkspaceUpdate, user: CurrentUser, db: Session = Depends(get_db)
):
    return WorkspaceService(db).update(user, workspace_id, payload.name, payload.description)


@router.post("/{workspace_id}/invites")
def invite_member(workspace_id: int, payload: InviteRequest, user: CurrentUser, db: Session = Depends(get_db)):
    return WorkspaceService(db).invite(user, workspace_id, str(payload.email))


@router.delete("/{workspace_id}/members/{member_user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(
    workspace_id: int, member_user_id: int, user: CurrentUser, db: Session = Depends(get_db)
):
    WorkspaceService(db).remove_member(user, workspace_id, member_user_id)
    return None
