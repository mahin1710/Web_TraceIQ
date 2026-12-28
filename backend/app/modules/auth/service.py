import uuid
from datetime import datetime, timedelta, timezone

from fastapi import status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.email import email_service
from app.core.exceptions import AppException
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.modules.auth.models import (
    EmailVerificationToken,
    PasswordResetToken,
    RefreshToken,
    User,
)
from app.modules.auth.schemas import (
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    SessionResponse,
    TokenResponse,
    UpdateProfileRequest,
    UserResponse,
)

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15
EMAIL_VERIFY_EXPIRE_HOURS = 24
PASSWORD_RESET_EXPIRE_MINUTES = 30


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _issue_token_pair(
    db: Session,
    user: User,
    user_agent: str | None,
    ip_address: str | None,
    family_id: uuid.UUID | None = None,
) -> TokenResponse:
    settings = get_settings()
    raw_refresh = generate_opaque_token()
    session_family = family_id or uuid.uuid4()
    refresh_record = RefreshToken(
        user_id=user.id,
        family_id=session_family,
        token_hash=hash_token(raw_refresh),
        user_agent=(user_agent[:255] if user_agent else None),
        ip_address=(ip_address[:64] if ip_address else None),
        expires_at=_utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(refresh_record)
    db.flush()

    access_token, expires_in = create_access_token(
        user_id=user.id,
        email=user.email,
        is_superadmin=user.is_superadmin,
        session_id=refresh_record.id,
    )
    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=expires_in,
    )


def register_user(
    db: Session,
    payload: RegisterRequest,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResponse:
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise AppException(
            code="EMAIL_ALREADY_EXISTS",
            message="An account with this email already exists.",
            status_code=status.HTTP_409_CONFLICT,
        )

    user = User(
        email=normalized_email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        is_active=True,
        is_verified=False,
        last_login_at=_utcnow(),
    )
    db.add(user)
    db.flush()

    raw_verify_token = generate_opaque_token(32)
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw_verify_token),
            expires_at=_utcnow() + timedelta(hours=EMAIL_VERIFY_EXPIRE_HOURS),
        )
    )

    tokens = _issue_token_pair(db, user, user_agent=user_agent, ip_address=ip_address)
    db.commit()
    db.refresh(user)

    email_service.send_verification_email(user.email, raw_verify_token)
    return AuthResponse(user=UserResponse.model_validate(user), tokens=tokens)


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> AuthResponse:
    normalized_email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email))
    now = _utcnow()

    if user is None:
        raise AppException(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    locked_until = _as_utc(user.locked_until)
    if locked_until and locked_until > now:
        raise AppException(
            code="ACCOUNT_LOCKED",
            message="Too many failed login attempts. Please try again later.",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
        db.commit()
        raise AppException(
            code="INVALID_CREDENTIALS",
            message="Invalid email or password.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    if not user.is_active:
        raise AppException(
            code="ACCOUNT_DISABLED",
            message="This account has been disabled.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    tokens = _issue_token_pair(db, user, user_agent=user_agent, ip_address=ip_address)
    db.commit()
    db.refresh(user)

    return AuthResponse(user=UserResponse.model_validate(user), tokens=tokens)


def refresh_access_token(
    db: Session,
    raw_refresh_token: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> TokenResponse:
    token_digest = hash_token(raw_refresh_token)
    record = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_digest))
    now = _utcnow()

    if record is None:
        raise AppException(
            code="INVALID_REFRESH_TOKEN",
            message="Invalid or expired refresh token.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    # Reuse detection: if a rotated/revoked token is replayed, revoke the entire session family.
    if record.revoked_at is not None:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.family_id == record.family_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.commit()
        raise AppException(
            code="TOKEN_REUSE_DETECTED",
            message="Refresh token reuse detected. Session has been revoked.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    expires_at = _as_utc(record.expires_at)
    if expires_at is None or expires_at <= now:
        record.revoked_at = now
        db.commit()
        raise AppException(
            code="REFRESH_TOKEN_EXPIRED",
            message="Refresh token has expired.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        record.revoked_at = now
        db.commit()
        raise AppException(
            code="ACCOUNT_DISABLED",
            message="Account is inactive or unavailable.",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    record.revoked_at = now
    record.last_used_at = now
    new_tokens = _issue_token_pair(
        db,
        user,
        user_agent=user_agent,
        ip_address=ip_address,
        family_id=record.family_id,
    )
    db.commit()
    return new_tokens


def logout_session(db: Session, user: User, raw_refresh_token: str) -> None:
    token_digest = hash_token(raw_refresh_token)
    record = db.scalar(
        select(RefreshToken).where(
            RefreshToken.token_hash == token_digest,
            RefreshToken.user_id == user.id,
        )
    )
    if record is not None and record.revoked_at is None:
        record.revoked_at = _utcnow()
        db.commit()


def logout_all_sessions(db: Session, user: User) -> int:
    now = _utcnow()
    result = db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    return int(result.rowcount or 0)


def list_active_sessions(
    db: Session, user: User, current_session_id: uuid.UUID | None = None
) -> list[SessionResponse]:
    now = _utcnow()
    rows = db.scalars(
        select(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now,
        )
        .order_by(RefreshToken.created_at.desc())
    ).all()

    return [
        SessionResponse(
            id=row.id,
            user_agent=row.user_agent,
            ip_address=row.ip_address,
            created_at=row.created_at,
            last_used_at=row.last_used_at,
            expires_at=row.expires_at,
            is_current=(current_session_id is not None and row.id == current_session_id),
        )
        for row in rows
    ]


def revoke_session_by_id(db: Session, user: User, session_id: uuid.UUID) -> None:
    record = db.scalar(
        select(RefreshToken).where(
            RefreshToken.id == session_id,
            RefreshToken.user_id == user.id,
        )
    )
    if record is None:
        raise AppException(
            code="SESSION_NOT_FOUND",
            message="Session not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if record.revoked_at is None:
        record.revoked_at = _utcnow()
        db.commit()


def request_email_verification(db: Session, user: User) -> None:
    if user.is_verified:
        return
    raw_token = generate_opaque_token(32)
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=_utcnow() + timedelta(hours=EMAIL_VERIFY_EXPIRE_HOURS),
        )
    )
    db.commit()
    email_service.send_verification_email(user.email, raw_token)


def confirm_email_verification(db: Session, raw_token: str) -> UserResponse:
    now = _utcnow()
    record = db.scalar(
        select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == hash_token(raw_token)
        )
    )
    expires_at = _as_utc(record.expires_at) if record else None
    if record is None or record.used_at is not None or expires_at is None or expires_at <= now:
        raise AppException(
            code="INVALID_VERIFICATION_TOKEN",
            message="Verification token is invalid or has expired.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user = db.get(User, record.user_id)
    if user is None:
        raise AppException(
            code="USER_NOT_FOUND",
            message="User not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    record.used_at = now
    user.is_verified = True
    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)


def request_password_reset(db: Session, email: str) -> None:
    normalized_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == normalized_email, User.is_active.is_(True)))
    if user is None:
        return

    raw_token = generate_opaque_token(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=_utcnow() + timedelta(minutes=PASSWORD_RESET_EXPIRE_MINUTES),
        )
    )
    db.commit()
    email_service.send_password_reset_email(user.email, raw_token)


def confirm_password_reset(db: Session, raw_token: str, new_password: str) -> None:
    now = _utcnow()
    record = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_token(raw_token)
        )
    )
    expires_at = _as_utc(record.expires_at) if record else None
    if record is None or record.used_at is not None or expires_at is None or expires_at <= now:
        raise AppException(
            code="INVALID_RESET_TOKEN",
            message="Password reset token is invalid or has expired.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise AppException(
            code="USER_NOT_FOUND",
            message="User not found.",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    record.used_at = now
    user.password_hash = hash_password(new_password)
    user.failed_login_attempts = 0
    user.locked_until = None

    # Revoke all active refresh tokens after password reset
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()


def update_profile(db: Session, user: User, payload: UpdateProfileRequest) -> UserResponse:
    if payload.full_name is not None:
        user.full_name = payload.full_name
    if payload.job_title is not None:
        user.job_title = payload.job_title.strip() or None
    db.commit()
    db.refresh(user)
    return UserResponse.model_validate(user)


def change_password(
    db: Session,
    user: User,
    payload: ChangePasswordRequest,
    current_session_id: uuid.UUID | None = None,
) -> None:
    if not verify_password(payload.current_password, user.password_hash):
        raise AppException(
            code="INVALID_CURRENT_PASSWORD",
            message="Current password is incorrect.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user.password_hash = hash_password(payload.new_password)
    now = _utcnow()
    stmt = update(RefreshToken).where(
        RefreshToken.user_id == user.id,
        RefreshToken.revoked_at.is_(None),
    )
    if current_session_id is not None:
        stmt = stmt.where(RefreshToken.id != current_session_id)
    db.execute(stmt.values(revoked_at=now))
    db.commit()
