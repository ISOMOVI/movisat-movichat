"""
Provider SMTP (fallback).
Requer: pip install 'notificacao-email[smtp]'  (instala aiosmtplib)
"""

import email.mime.multipart
import email.mime.text

from ..config import MailerConfig
from ..models import EmailMessage
from .base import BaseProvider


class SmtpProvider(BaseProvider):
    def __init__(self, cfg: MailerConfig) -> None:
        self._cfg = cfg

    async def send(self, msg: EmailMessage) -> None:
        try:
            import aiosmtplib
        except ImportError as exc:
            raise RuntimeError(
                "aiosmtplib não instalado. Execute: pip install 'notificacao-email[smtp]'"
            ) from exc

        mime = email.mime.multipart.MIMEMultipart("alternative")
        from_field = f"{msg.from_name} <{msg.from_email}>" if msg.from_name else msg.from_email
        mime["From"] = from_field
        mime["To"] = ", ".join([msg.to] if isinstance(msg.to, str) else msg.to)
        mime["Subject"] = msg.subject
        if msg.reply_to:
            mime["Reply-To"] = msg.reply_to
        mime.attach(email.mime.text.MIMEText(msg.html, "html", "utf-8"))

        await aiosmtplib.send(
            mime,
            hostname=self._cfg.smtp_host,
            port=self._cfg.smtp_port,
            username=self._cfg.smtp_user or None,
            password=self._cfg.smtp_pass or None,
            start_tls=self._cfg.smtp_port == 587,
        )
