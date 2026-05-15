import hashlib
import os
import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.models.task import Attachment, Task
from app.models.user import User
from app.repositories.task_repository import AttachmentRepository, CommentRepository, TaskRepository
from app.repositories.workspace_repository import WorkspaceRepository
from app.services.cache_service import CacheService
from app.services.email_service import send_email

VALID_PRIORITIES = {"low", "medium", "high", "critical"}
VALID_STATUSES = {"todo", "in_progress", "review", "done"}

STATUS_TRANSITIONS: dict[str, set[str]] = {
    "todo": {"in_progress"},
    "in_progress": {"review"},
    "review": {"done"},
    "done": set(),
}


class TaskService:
    def __init__(self, db: Session):
        self.db = db
        self.tasks = TaskRepository(db)
        self.comments = CommentRepository(db)
        self.attachments = AttachmentRepository(db)
        self.workspaces = WorkspaceRepository(db)
        self.cache = CacheService()

    def _require_member(self, workspace_id: int, user_id: int) -> None:
        if self.workspaces.get_membership(workspace_id, user_id) is None:
            raise ForbiddenError("You do not have access to this workspace")

    def _get_task_or_404(self, workspace_id: int, task_id: int) -> Task:
        t = self.tasks.get_in_workspace(task_id, workspace_id)
        if t is None:
            raise NotFoundError("Task not found")
        return t

    def create(
        self,
        user: User,
        workspace_id: int,
        title: str,
        description: str | None,
        assignee_id: int | None,
        priority: str,
        deadline: datetime | None,
    ) -> dict[str, Any]:
        self._require_member(workspace_id, user.id)
        if priority not in VALID_PRIORITIES:
            raise BadRequestError("Invalid priority")
        if assignee_id is not None:
            if self.workspaces.get_membership(workspace_id, assignee_id) is None:
                raise BadRequestError("Assignee must be a workspace member")
        task = self.tasks.create(
            workspace_id=workspace_id,
            title=title,
            description=description,
            assignee_id=assignee_id,
            priority=priority,
            deadline=deadline,
            created_by_id=user.id,
        )
        self.db.commit()
        self.db.refresh(task)
        self.cache.invalidate_workspace(workspace_id)
        return self._serialize_summary(task)

    def list_tasks(
        self,
        user: User,
        workspace_id: int,
        *,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        assignee_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 20,
        use_cache: bool = True,
    ) -> dict[str, Any]:
        self._require_member(workspace_id, user.id)
        if page < 1 or page_size < 1 or page_size > 100:
            raise BadRequestError("Invalid pagination")
        fp_raw = f"{status or ''}|{priority or ''}|{assignee_id}|{page}|{page_size}"
        fp = hashlib.sha256(fp_raw.encode()).hexdigest()[:16]
        if use_cache:
            cached = self.cache.get_task_list_json(workspace_id, fp)
            if cached:
                return cached
        offset = (page - 1) * page_size
        rows, total = self.tasks.list_filtered(
            workspace_id,
            status=status,
            priority=priority,
            assignee_id=assignee_id,
            offset=offset,
            limit=page_size,
        )
        data = {
            "items": [self._serialize_summary(t) for t in rows],
            "total": total,
            "page": page,
            "page_size": page_size,
        }
        self.cache.set_task_list_json(workspace_id, fp, data)
        return data

    def get_detail(self, user: User, workspace_id: int, task_id: int) -> dict[str, Any]:
        self._require_member(workspace_id, user.id)
        t = self.tasks.get_detail(task_id, workspace_id)
        if t is None or t.deleted_at is not None:
            raise NotFoundError("Task not found")
        return self._serialize_detail(t)

    def apply_task_update(self, user: User, workspace_id: int, task_id: int, patch: dict[str, Any]) -> dict[str, Any]:
        self._require_member(workspace_id, user.id)
        t = self._get_task_or_404(workspace_id, task_id)
        if t.deleted_at is not None:
            raise NotFoundError("Task not found")
        prev_assignee = t.assignee_id
        if "title" in patch and patch["title"] is not None:
            t.title = patch["title"]
        if "description" in patch:
            t.description = patch["description"]
        if "priority" in patch and patch["priority"] is not None:
            pr = patch["priority"]
            if pr not in VALID_PRIORITIES:
                raise BadRequestError("Invalid priority")
            t.priority = pr
        if "deadline" in patch:
            t.deadline = patch["deadline"]
        if "assignee_id" in patch:
            assignee_id = patch["assignee_id"]
            if assignee_id is not None and self.workspaces.get_membership(workspace_id, assignee_id) is None:
                raise BadRequestError("Assignee must be a workspace member")
            t.assignee_id = assignee_id
            if assignee_id is not None and assignee_id != prev_assignee:
                assignee = self.db.get(User, assignee_id)
                if assignee:
                    send_email(
                        assignee.email,
                        f"You were assigned: {t.title}",
                        f"You have been assigned to task '{t.title}' in workspace id {workspace_id}.",
                    )
        self.db.commit()
        self.db.refresh(t)
        self.cache.invalidate_workspace(workspace_id)
        detail = self.tasks.get_detail(task_id, workspace_id)
        if detail is None:
            raise NotFoundError("Task not found")
        return self._serialize_detail(detail)

    def transition_status(self, user: User, workspace_id: int, task_id: int, new_status: str) -> dict[str, Any]:
        self._require_member(workspace_id, user.id)
        t = self._get_task_or_404(workspace_id, task_id)
        if t.deleted_at is not None:
            raise NotFoundError("Task not found")
        if new_status not in VALID_STATUSES:
            raise BadRequestError("Invalid status")
        allowed = STATUS_TRANSITIONS.get(t.status, set())
        if new_status not in allowed:
            raise BadRequestError(f"Cannot transition from {t.status} to {new_status}")
        t.status = new_status
        self.db.commit()
        self.db.refresh(t)
        self.cache.invalidate_workspace(workspace_id)
        return self._serialize_detail(self.tasks.get_detail(task_id, workspace_id))

    def soft_delete(self, user: User, workspace_id: int, task_id: int) -> None:
        self._require_member(workspace_id, user.id)
        t = self._get_task_or_404(workspace_id, task_id)
        if t.deleted_at is not None:
            return
        self.tasks.soft_delete(t)
        self.db.commit()
        self.cache.invalidate_workspace(workspace_id)

    def add_comment(self, user: User, workspace_id: int, task_id: int, body: str) -> dict[str, Any]:
        self._require_member(workspace_id, user.id)
        t = self._get_task_or_404(workspace_id, task_id)
        if t.deleted_at is not None:
            raise NotFoundError("Task not found")
        c = self.comments.create(task_id, user.id, body)
        self.db.commit()
        self.db.refresh(c)
        self.cache.invalidate_workspace(workspace_id)
        return {
            "id": c.id,
            "body": c.body,
            "created_at": c.created_at,
            "user_id": c.user_id,
        }

    def list_comments(
        self, user: User, workspace_id: int, task_id: int, page: int = 1, page_size: int = 20
    ) -> dict[str, Any]:
        self._require_member(workspace_id, user.id)
        t = self._get_task_or_404(workspace_id, task_id)
        if t.deleted_at is not None:
            raise NotFoundError("Task not found")
        if page < 1 or page_size < 1 or page_size > 100:
            raise BadRequestError("Invalid pagination")
        offset = (page - 1) * page_size
        rows, total = self.comments.list_for_task(task_id, offset=offset, limit=page_size)
        items = []
        for c in rows:
            items.append(
                {
                    "id": c.id,
                    "body": c.body,
                    "created_at": c.created_at,
                    "user_id": c.user_id,
                    "author_email": c.author.email if c.author else None,
                }
            )
        return {"items": items, "total": total, "page": page, "page_size": page_size}

    def save_attachment(
        self,
        user: User,
        workspace_id: int,
        task_id: int,
        filename: str,
        content_type: str | None,
        data: bytes,
    ) -> dict[str, Any]:
        self._require_member(workspace_id, user.id)
        t = self._get_task_or_404(workspace_id, task_id)
        if t.deleted_at is not None:
            raise NotFoundError("Task not found")
        if len(data) > settings.max_upload_bytes:
            raise BadRequestError("File too large")
        safe_name = os.path.basename(filename) or "upload.bin"
        subdir = os.path.join(settings.upload_dir, str(workspace_id), str(task_id))
        os.makedirs(subdir, exist_ok=True)
        stored = f"{uuid.uuid4().hex}_{safe_name}"
        path = os.path.join(subdir, stored)
        with open(path, "wb") as f:
            f.write(data)
        att = self.attachments.create(
            task_id=task_id,
            uploaded_by_id=user.id,
            original_filename=safe_name,
            stored_path=path,
            content_type=content_type,
            size_bytes=len(data),
        )
        self.db.commit()
        self.db.refresh(att)
        self.cache.invalidate_workspace(workspace_id)
        return {
            "id": att.id,
            "original_filename": att.original_filename,
            "content_type": att.content_type,
            "size_bytes": att.size_bytes,
            "created_at": att.created_at,
        }

    def get_attachment_for_download(self, user: User, attachment_id: int) -> Attachment:
        att = self.attachments.get(attachment_id)
        if att is None:
            raise NotFoundError("Attachment not found")
        t = self.db.get(Task, att.task_id)
        if t is None:
            raise NotFoundError("Attachment not found")
        self._require_member(t.workspace_id, user.id)
        if not os.path.isfile(att.stored_path):
            raise NotFoundError("File missing on server")
        return att

    def _serialize_summary(self, t: Task) -> dict[str, Any]:
        return {
            "id": t.id,
            "workspace_id": t.workspace_id,
            "title": t.title,
            "description": t.description,
            "assignee_id": t.assignee_id,
            "priority": t.priority,
            "status": t.status,
            "deadline": t.deadline,
            "deleted_at": t.deleted_at,
            "created_by_id": t.created_by_id,
            "created_at": t.created_at,
            "updated_at": t.updated_at,
        }

    def _serialize_detail(self, t: Task) -> dict[str, Any]:
        base = self._serialize_summary(t)
        base["comments"] = [
            {
                "id": c.id,
                "body": c.body,
                "user_id": c.user_id,
                "created_at": c.created_at,
                "author_email": c.author.email if c.author else None,
            }
            for c in sorted(t.comments, key=lambda x: x.created_at)
        ]
        base["attachments"] = [
            {
                "id": a.id,
                "original_filename": a.original_filename,
                "content_type": a.content_type,
                "size_bytes": a.size_bytes,
                "created_at": a.created_at,
                "uploaded_by_id": a.uploaded_by_id,
            }
            for a in t.attachments
        ]
        return base
