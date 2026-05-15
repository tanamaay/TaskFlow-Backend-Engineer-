from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser
from app.services.task_service import TaskService

router = APIRouter(prefix="/attachments", tags=["attachments"])


@router.get("/{attachment_id}")
def download_attachment(
    attachment_id: int,
    user: CurrentUser,
    db: Session = Depends(get_db),
):
    att = TaskService(db).get_attachment_for_download(user, attachment_id)
    return FileResponse(
        att.stored_path,
        filename=att.original_filename,
        media_type=att.content_type or "application/octet-stream",
    )
