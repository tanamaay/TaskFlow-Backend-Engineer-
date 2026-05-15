from datetime import datetime, timezone
from typing import Optional, Sequence

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.task import Attachment, Comment, Task


class TaskRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_in_workspace(self, task_id: int, workspace_id: int) -> Optional[Task]:
        stmt = select(Task).where(
            Task.id == task_id,
            Task.workspace_id == workspace_id,
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def get_detail(self, task_id: int, workspace_id: int) -> Optional[Task]:
        stmt = (
            select(Task)
            .options(
                joinedload(Task.assignee),
                joinedload(Task.created_by),
                joinedload(Task.comments).joinedload(Comment.author),
                joinedload(Task.attachments),
            )
            .where(
                Task.id == task_id,
                Task.workspace_id == workspace_id,
            )
        )
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def create(
        self,
        workspace_id: int,
        title: str,
        description: str | None,
        assignee_id: int | None,
        priority: str,
        deadline: datetime | None,
        created_by_id: int,
        status: str = "todo",
    ) -> Task:
        t = Task(
            workspace_id=workspace_id,
            title=title,
            description=description,
            assignee_id=assignee_id,
            priority=priority,
            status=status,
            deadline=deadline,
            created_by_id=created_by_id,
        )
        self.db.add(t)
        self.db.flush()
        return t

    def list_filtered(
        self,
        workspace_id: int,
        *,
        status: Optional[str] = None,
        priority: Optional[str] = None,
        assignee_id: Optional[int] = None,
        include_deleted: bool = False,
        offset: int = 0,
        limit: int = 20,
    ) -> tuple[Sequence[Task], int]:
        conditions = [Task.workspace_id == workspace_id]
        if not include_deleted:
            conditions.append(Task.deleted_at.is_(None))
        if status:
            conditions.append(Task.status == status)
        if priority:
            conditions.append(Task.priority == priority)
        if assignee_id is not None:
            conditions.append(Task.assignee_id == assignee_id)

        count_stmt = select(func.count()).select_from(Task).where(and_(*conditions))
        total = self.db.execute(count_stmt).scalar_one()

        stmt = (
            select(Task)
            .where(and_(*conditions))
            .order_by(Task.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = self.db.execute(stmt).scalars().all()
        return rows, int(total)

    def soft_delete(self, task: Task) -> None:
        task.deleted_at = datetime.now(timezone.utc)


class CommentRepository:
    def __init__(self, db: Session):
        self.db = db

    def create(self, task_id: int, user_id: int, body: str) -> Comment:
        c = Comment(task_id=task_id, user_id=user_id, body=body)
        self.db.add(c)
        self.db.flush()
        return c

    def list_for_task(
        self, task_id: int, offset: int = 0, limit: int = 20
    ) -> tuple[Sequence[Comment], int]:
        count_stmt = select(func.count()).select_from(Comment).where(Comment.task_id == task_id)
        total = self.db.execute(count_stmt).scalar_one()
        stmt = (
            select(Comment)
            .options(joinedload(Comment.author))
            .where(Comment.task_id == task_id)
            .order_by(Comment.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        rows = self.db.execute(stmt).unique().scalars().all()
        return rows, int(total)


class AttachmentRepository:
    def __init__(self, db: Session):
        self.db = db

    def get(self, attachment_id: int) -> Optional[Attachment]:
        return self.db.get(Attachment, attachment_id)

    def create(
        self,
        task_id: int,
        uploaded_by_id: int,
        original_filename: str,
        stored_path: str,
        content_type: str | None,
        size_bytes: int,
    ) -> Attachment:
        a = Attachment(
            task_id=task_id,
            uploaded_by_id=uploaded_by_id,
            original_filename=original_filename,
            stored_path=stored_path,
            content_type=content_type,
            size_bytes=size_bytes,
        )
        self.db.add(a)
        self.db.flush()
        return a
