"""Just-in-time provisioning of application users from verified JWT claims."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.models import User
from app.models.enums import Locale
from app.security.jwt import AuthClaims

_LAST_SEEN_RESOLUTION = timedelta(minutes=5)


def get_or_provision(db: Session, claims: AuthClaims) -> User:
    user = db.scalar(select(User).where(User.auth_user_id == claims.subject))
    now = datetime.now(UTC)

    if user is None:
        _ensure_email_free(db, claims.email)
        user = User(
            auth_user_id=claims.subject,
            email=claims.email,
            display_name=claims.name,
            last_seen_at=now,
        )
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            # Concurrent first requests for the same identity: use the winner's row.
            db.rollback()
            user = db.scalar(select(User).where(User.auth_user_id == claims.subject))
            if user is None:
                raise ConflictError(code="user_email_conflict") from None
        return user

    changed = False
    if user.email != claims.email:
        _ensure_email_free(db, claims.email, exclude_auth_id=claims.subject)
        user.email = claims.email
        changed = True
    if claims.name and user.display_name is None:
        user.display_name = claims.name
        changed = True
    if user.last_seen_at is None or now - user.last_seen_at > _LAST_SEEN_RESOLUTION:
        user.last_seen_at = now
        changed = True
    if changed:
        db.commit()
    return user


def _ensure_email_free(db: Session, email: str, exclude_auth_id: str | None = None) -> None:
    query = select(User.id).where(func.lower(User.email) == email.lower())
    if exclude_auth_id is not None:
        query = query.where(User.auth_user_id != exclude_auth_id)
    if db.scalar(query) is not None:
        # A different identity already owns this email (e.g. a re-created auth account).
        raise ConflictError(code="user_email_conflict")


def update_profile(
    db: Session, user: User, *, display_name: str | None, locale: Locale | None, fields: set[str]
) -> User:
    if "display_name" in fields:
        user.display_name = display_name
    if "locale" in fields:
        user.locale = locale.value if locale else None
    db.commit()
    return user
