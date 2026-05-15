from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1 import attachments, auth, tasks, users, workspaces
from app.core.database import get_db
from app.core.dependencies import CurrentUser
from app.schemas import UserOut
from app.services.auth_service import AuthService

api_router = APIRouter()
api_router.include_router(auth.router)


@api_router.get("/me", response_model=UserOut, tags=["users"])
def me_alias(user: CurrentUser, db: Session = Depends(get_db)):
    return AuthService(db).me(user)


api_router.include_router(users.router)
api_router.include_router(workspaces.router)
api_router.include_router(tasks.router)
api_router.include_router(attachments.router)
