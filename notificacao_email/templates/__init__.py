"""
Motor de templates simples baseado em str.format_map.

Uso:
    html = render_template("movichat/alerta_critico.html", veiculo="ABC-1234", local="Av. Paulista")
"""

from pathlib import Path

_TEMPLATES_DIR = Path(__file__).parent


def render_template(name: str, **context: object) -> str:
    path = _TEMPLATES_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Template não encontrado: {path}")
    raw = path.read_text(encoding="utf-8")
    return raw.format_map(_SafeDict(context))


class _SafeDict(dict):
    """Substitui variáveis ausentes por string vazia em vez de KeyError."""
    def __missing__(self, key: str) -> str:
        return ""
