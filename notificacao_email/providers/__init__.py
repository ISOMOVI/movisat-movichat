from ..config import MailerConfig
from .base import BaseProvider


def get_provider(cfg: MailerConfig) -> BaseProvider:
    if cfg.provider == "resend":
        from .resend_provider import ResendProvider
        return ResendProvider(cfg)
    if cfg.provider == "smtp":
        from .smtp_provider import SmtpProvider
        return SmtpProvider(cfg)
    raise ValueError(f"Provider desconhecido: {cfg.provider!r} (use 'resend' ou 'smtp')")
