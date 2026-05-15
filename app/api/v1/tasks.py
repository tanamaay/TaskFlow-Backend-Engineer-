from typing import Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser
from app.schemas import CommentCreate, TaskCreate, TaskPatch, TaskStatusUpdate
from app.services.task_service import TaskService

router = APIRouter(prefix="/workspaces/{workspace_id}/tasks", tags=["tasks"])


@router.post("", status_code=status.HTTP_201_CREATED)
def create_task(
    workspace_id: int,
    payload: TaskCreate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    return TaskService(db).create(
        user,
        workspace_id,
        payload.title,
        payload.description,
        payload.assignee_id,
        payload.priority,
        payload.deadline,
    )


@router.get("")
def list_tasks(
    workspace_id: int,
    user: CurrentUser,
    db: Session = Depends(get_db),
    task_status: Optional[str] = Query(None, alias="status"),
    priority: Optional[str] = None,
    assignee_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 20,
):
    return TaskService(db).list_tasks(
        user,
        workspace_id,
        status=task_status,
        priority=priority,
        assignee_id=assignee_id,
        page=page,
        page_size=page_size,
    )


@router.get("/{task_id}")
def get_task(workspace_id: int, task_id: int, user: CurrentUser, db: Session = Depends(get_db)):
    return TaskService(db).get_detail(user, workspace_id, task_id)


@router.patch("/{task_id}")
def patch_task(
    workspace_id: int,
    task_id: int,
    payload: TaskPatch,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    patch = payload.model_dump(exclude_unset=True)
    return TaskService(db).apply_task_update(user, workspace_id, task_id, patch)


@router.post("/{task_id}/status")
def change_status(
    workspace_id: int,
    task_id: int,
    payload: TaskStatusUpdate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    return TaskService(db).transition_status(user, workspace_id, task_id, payload.status)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(workspace_id: int, task_id: int, user: CurrentUser, db: Session = Depends(get_db)):
    TaskService(db).soft_delete(user, workspace_id, task_id)
    return None


@router.post("/{task_id}/comments", status_code=status.HTTP_201_CREATED)
def add_comment(
    workspace_id: int,
    task_id: int,
    payload: CommentCreate,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    return TaskService(db).add_comment(user, workspace_id, task_id, payload.body)


@router.get("/{task_id}/comments")
def list_comments(
    workspace_id: int,
    task_id: int,
    user: CurrentUser,
    db: Session = Depends(get_db),
    page: int = 1,
    page_size: int = 20,
):
    return TaskService(db).list_comments(user, workspace_id, task_id, page=page, page_size=page_size)


@router.post("/{task_id}/attachments", status_code=status.HTTP_201_CREATED)
async def upload_attachment(
    workspace_id: int,
    task_id: int,
    user: CurrentUser,
    db: Session = Depends(get_db),
    file: UploadFile = File(...),
):
    data = await file.read()
    return TaskService(db).save_attachment(
        user,
        workspace_id,
        task_id,
        file.filename or "upload.bin",
        file.content_type,
        data,
    )
