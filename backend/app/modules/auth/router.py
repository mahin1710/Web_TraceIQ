import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import auth_rate_limit, get_client_ip
from app.modules.auth import service
from app.modules.auth.dependencies import get_current_session_id, get_current_user
from app.modules.auth.models import User
from app.modules.auth.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    EmailVerifyConfirmRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LogoutRequest,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionResponse,
    TokenResponse,
    UpdateProfileRequest,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_rate_limit("register", limit=10, window_seconds=60))],
)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthResponse:
    return service.register_user(
        db,
        payload,
        user_agent=request.headers.get("User-Agent"),
        ip_address=get_client_ip(request),
    )


@router.post(
    "/login",
    response_model=AuthResponse,
    dependencies=[Depends(auth_rate_limit("login", limit=15, window_seconds=60))],
)
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthResponse:
    return service.authenticate_user(
        db,
        payload,
        user_agent=request.headers.get("User-Agent"),
        ip_address=get_client_ip(request),
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    dependencies=[Depends(auth_rate_limit("refresh", limit=30, window_seconds=60))],
)
def refresh(
    payload: RefreshRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> TokenResponse:
    return service.refresh_access_token(
        db,
        payload.refresh_token,
        user_agent=request.headers.get("User-Agent"),
        ip_address=get_client_ip(request),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    payload: LogoutRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.logout_session(db, current_user, payload.refresh_token)
    return MessageResponse(message="Logged out successfully.")


@router.post("/logout-all", response_model=MessageResponse)
def logout_all(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    revoked = service.logout_all_sessions(db, current_user)
    return MessageResponse(message=f"Revoked {revoked} active session(s).")


@router.get("/me", response_model=UserResponse)
def get_me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse.model_validate(current_user)


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    return service.update_profile(db, current_user, payload)


@router.post("/change-password", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    current_session_id: uuid.UUID | None = Depends(get_current_session_id),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.change_password(db, current_user, payload, current_session_id=current_session_id)
    return MessageResponse(message="Password updated successfully.")


@router.post(
    "/verify-email/request",
    response_model=MessageResponse,
    dependencies=[Depends(auth_rate_limit("verify_email", limit=5, window_seconds=60))],
)
def request_email_verification(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.request_email_verification(db, current_user)
    return MessageResponse(message="If your email is unverified, a verification link has been sent.")


@router.post(
    "/verify-email/confirm",
    response_model=UserResponse,
    dependencies=[Depends(auth_rate_limit("verify_confirm", limit=15, window_seconds=60))],
)
def confirm_email_verification(
    payload: EmailVerifyConfirmRequest,
    db: Session = Depends(get_db),
) -> UserResponse:
    return service.confirm_email_verification(db, payload.token)


@router.post(
    "/forgot-password",
    response_model=MessageResponse,
    dependencies=[Depends(auth_rate_limit("forgot_password", limit=5, window_seconds=60))],
)
def forgot_password(
    payload: ForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.request_password_reset(db, payload.email)
    return MessageResponse(
        message="If an account with that email exists, password reset instructions have been sent."
    )


@router.post(
    "/reset-password",
    response_model=MessageResponse,
    dependencies=[Depends(auth_rate_limit("reset_password", limit=10, window_seconds=60))],
)
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.confirm_password_reset(db, payload.token, payload.new_password)
    return MessageResponse(message="Password has been reset successfully. Please sign in.")


@router.get("/sessions", response_model=list[SessionResponse])
def list_sessions(
    current_user: User = Depends(get_current_user),
    current_session_id: uuid.UUID | None = Depends(get_current_session_id),
    db: Session = Depends(get_db),
) -> list[SessionResponse]:
    return service.list_active_sessions(db, current_user, current_session_id=current_session_id)


@router.delete("/sessions/{session_id}", response_model=MessageResponse)
def revoke_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MessageResponse:
    service.revoke_session_by_id(db, current_user, session_id)
    return MessageResponse(message="Session revoked.")
