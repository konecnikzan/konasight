"""Outgoing email over SMTP (Mailpit locally).

Sent synchronously in Phase 0; moves to the background worker in Phase 2.
"""

import logging
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path
from string import Template

from app.core.config import get_settings
from app.models.enums import Locale

logger = logging.getLogger(__name__)
_TEMPLATES = Path(__file__).resolve().parent.parent / "emails"


def render(template: str, locale: Locale, **values: str) -> tuple[str, str]:
    """Return ``(subject, body)``. The template's first line is the subject."""
    text = (_TEMPLATES / f"{template}.{locale.value}.txt").read_text(encoding="utf-8")
    subject, _, body = Template(text).substitute(values).partition("\n")
    return subject.strip(), body.lstrip("\n")


def send_email(*, to: str, subject: str, body: str) -> bool:
    settings = get_settings()
    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as smtp:
            if settings.smtp_starttls:
                smtp.starttls(context=ssl.create_default_context())
            if settings.smtp_username and settings.smtp_password:
                smtp.login(settings.smtp_username, settings.smtp_password.get_secret_value())
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        logger.warning("email_send_failed", extra={"error": type(exc).__name__})
        return False
    return True
