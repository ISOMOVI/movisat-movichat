"""
Serviço compartilhado de e-mail — VPS MoviSat.

Uso básico:
    from notificacao_email import send_email_async

    await send_email_async(
        to="usuario@empresa.com.br",
        subject="Alerta crítico",
        html=render_template("movichat/alerta_critico.html", veiculo="ABC-1234"),
    )

Instalação em cada projeto:
    pip install -e /home/claude/NOTIFICACAO_EMAIL
"""

from .models import EmailMessage
from .core import send_email, send_email_async
from .templates import render_template

__all__ = ["send_email", "send_email_async", "EmailMessage", "render_template"]
