import logging
import smtplib
from email.message import EmailMessage

from app.config import settings

logger = logging.getLogger("jobpilot.email")


def send_action_email(recipient: str, subject: str, action_url: str) -> None:
    body = (
        f"Hello,\n\nUse the following one-time link to continue:\n{action_url}\n\n"
        "If you did not request this, you can ignore this message.\n"
    )
    if not settings.smtp_host:
        if settings.environment != "development":
            raise RuntimeError("SMTP_HOST must be configured outside development")
        logger.warning("Development email to %s | %s | %s", recipient, subject, body)
        return

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = settings.smtp_from_email
    message["To"] = recipient
    message.set_content(body)
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
        if settings.smtp_use_tls:
            smtp.starttls()
        if settings.smtp_username and settings.smtp_password:
            smtp.login(settings.smtp_username, settings.smtp_password)
        smtp.send_message(message)
