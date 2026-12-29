from fastapi import APIRouter, Depends, Request, status
from pymongo.database import Database

from app.core import rate_limit
from app.core.config import get_settings
from app.core.deps import client_ip, db_dep, get_current_user
from app.schemas.auth import ChangePasswordRequest, ForgotPasswordRequest, LoginRequest, RegisterRequest, ResetPasswordRequest
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _limit(request: Request, bucket: str) -> None:
    rate_limit.check(f"{bucket}:{client_ip(request)}", get_settings().auth_rate_limit_per_minute)


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, request: Request, db: Database = Depends(db_dep)):
    _limit(request, "register")
    return auth_service.register_customer(db, body, ip=client_ip(request))


@router.post("/login")
def login(body: LoginRequest, request: Request, db: Database = Depends(db_dep)):
    _limit(request, "login")
    return auth_service.login(db, body.email, body.password, client_ip(request), request.headers.get("user-agent"))


@router.post("/logout")
def logout(user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    auth_service.logout(db, user)
    return {"message": "Signed out."}


@router.get("/me")
def me(user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    return auth_service.public_user(user, db)


@router.post("/forgot-password")
def forgot_password(body: ForgotPasswordRequest, request: Request, db: Database = Depends(db_dep)):
    _limit(request, "forgot")
    return auth_service.forgot_password(db, body.email, client_ip(request))


@router.post("/reset-password")
def reset_password(body: ResetPasswordRequest, request: Request, db: Database = Depends(db_dep)):
    _limit(request, "reset")
    auth_service.reset_password(db, body.token, body.new_password)
    return {"message": "Password updated. You can now sign in."}


@router.post("/change-password")
def change_password(body: ChangePasswordRequest, user: dict = Depends(get_current_user), db: Database = Depends(db_dep)):
    auth_service.change_password(db, user, body.current_password, body.new_password)
    return {"message": "Password changed. Please sign in again."}
