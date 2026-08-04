import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# Tenta carregar o .env do diretório do pacote (fallback quando não há .env no projeto)
load_dotenv(Path(__file__).parent.parent / ".env", override=False)


@dataclass
class MailerConfig:
    provider: str = "resend"
    api_key: str = ""
    from_email: str = "noreply@movisat.com.br"
    from_name: str = "MoviSat"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_pass: str = ""

    @classmethod
    def from_env(cls) -> "MailerConfig":
        return cls(
            provider=os.getenv("MAILER_PROVIDER", "resend"),
            api_key=os.getenv("MAILER_API_KEY", ""),
            from_email=os.getenv("MAILER_FROM_EMAIL", "noreply@movisat.com.br"),
            from_name=os.getenv("MAILER_FROM_NAME", "MoviSat"),
            smtp_host=os.getenv("MAILER_SMTP_HOST", ""),
            smtp_port=int(os.getenv("MAILER_SMTP_PORT", "587")),
            smtp_user=os.getenv("MAILER_SMTP_USER", ""),
            smtp_pass=os.getenv("MAILER_SMTP_PASS", ""),
        )

    def validate(self) -> None:
        if self.provider == "resend" and not self.api_key:
            raise RuntimeError("MAILER_API_KEY não definido (necessário para provider=resend)")
        if self.provider == "smtp" and not self.smtp_host:
            raise RuntimeError("MAILER_SMTP_HOST não definido (necessário para provider=smtp)")


_config: MailerConfig | None = None


def get_config() -> MailerConfig:
    global _config
    if _config is None:
        _config = MailerConfig.from_env()
    return _config
