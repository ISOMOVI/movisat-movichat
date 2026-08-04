import httpx

from ..config import MailerConfig
from ..models import EmailMessage
from .base import BaseProvider

_RESEND_URL = "https://api.resend.com/emails"


class ResendProvider(BaseProvider):
    def __init__(self, cfg: MailerConfig) -> None:
        self._cfg = cfg

    async def send(self, msg: EmailMessage) -> None:
        from_field = f"{msg.from_name} <{msg.from_email}>" if msg.from_name else msg.from_email
        payload: dict = {
            "from": from_field,
            "to": [msg.to] if isinstance(msg.to, str) else msg.to,
            "subject": msg.subject,
            "html": msg.html,
        }
        if msg.reply_to:
            payload["reply_to"] = msg.reply_to
        if msg.cc:
            payload["cc"] = msg.cc
        if msg.tags:
            payload["tags"] = [{"name": t} for t in msg.tags]

        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                _RESEND_URL,
                headers={"Authorization": f"Bearer {self._cfg.api_key}"},
                json=payload,
            )
        if resp.status_code not in (200, 201):
            raise RuntimeError(
                f"Resend retornou HTTP {resp.status_code}: {resp.text[:400]}"
            )
