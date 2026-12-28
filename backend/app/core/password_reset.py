"""Enlace de restablecimiento de contraseña, compartido por el endpoint y el uso desde el servidor.

Con los flujos de correo apagados (Fase 51), el dueño recupera el acceso generando el enlace a mano;
el comando está en `docs/agents/entorno-y-tests.md`.
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core import security
from app.models import models


def create_password_reset_link(db: Session, user: models.User) -> str:
    raw_token = security.generate_refresh_token()
    db.add(
        models.PasswordResetToken(
            token_hash=security.hash_token(raw_token),
            user_id=user.id,
            expires_at=datetime.now(UTC) + timedelta(minutes=security.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES),
        )
    )
    db.commit()
    return f"{security.FRONTEND_URL}/reset-password?token={raw_token}"


def create_password_reset_link_by_email(db: Session, email: str) -> str | None:
    """`None` si no existe una cuenta con ese correo."""
    user = db.query(models.User).filter(models.User.email == email.lower().strip()).first()
    return create_password_reset_link(db, user) if user else None
