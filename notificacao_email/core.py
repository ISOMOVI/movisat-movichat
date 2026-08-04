import logging

from .config import get_config
from .models import EmailMessage

log = logging.getLogger("notificacao_email")


def _resolve(msg: EmailMessage) -> EmailMessage:
    cfg = get_config()
    if not msg.from_email:
        msg.from_email = cfg.from_email
    if not msg.from_name:
        msg.from_name = cfg.from_name
    return msg


def send_email(
    to: str | list[str],
    subject: str,
    html: str,
    *,
    from_email: str = "",
    from_name: str = "",
    reply_to: str = "",
    tags: list[str] | None = None,
) -> bool:
    """Versão síncrona — use em workers/scripts fora de corrotinas."""
    import asyncio
    return asyncio.get_event_loop().run_until_complete(
        send_email_async(to, subject, html,
                         from_email=from_email, from_name=from_name,
                         reply_to=reply_to, tags=tags or [])
    )


async def send_email_async(
    to: str | list[str],
    subject: str,
    html: str,
    *,
    from_email: str = "",
    from_name: str = "",
    reply_to: str = "",
    tags: list[str] | None = None,
) -> bool:
    """Versão assíncrona — use em endpoints FastAPI / tarefas APScheduler."""
    msg = _resolve(EmailMessage(
        to=to,
        subject=subject,
        html=html,
        from_email=from_email,
        from_name=from_name,
        reply_to=reply_to,
        tags=tags or [],
    ))
    cfg = get_config()
    try:
        cfg.validate()
        from .providers import get_provider
        provider = get_provider(cfg)
        await provider.send(msg)
        recipients = [to] if isinstance(to, str) else to
        log.info(f"E-mail enviado para {recipients} | assunto: {subject!r}")
        return True
    except Exception as e:
        log.error(f"Falha ao enviar e-mail para {to!r}: {type(e).__name__}: {e}")
        return False
