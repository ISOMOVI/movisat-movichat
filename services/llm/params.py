"""
Parâmetros canônicos de LLM — middlepoint entre todos os providers.

Apenas campos suportados por Groq (Llama) e DeepSeek simultaneamente.
Extras específicos de cada provider vão em `extras` e são filtrados
pelo adapter antes do envio.
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class LLMParams:
    # Temperatura conservadora: dados estruturados de frota pedem
    # respostas factuais, não criativas
    temperature: float = 0.3
    # 512 cortava respostas tabulares (ex: lista de veículos por local/data,
    # ver buscar_veiculos_avancado) no meio — achado no teste de regressão
    # de 2026-07-15. DeepSeek agora formata a resposta final ele mesmo (sem
    # Groq), então precisa do mesmo respiro que o antigo formatador tinha.
    max_tokens: int = 900
    top_p: float = 0.9
    stream: bool = False
    stop: Optional[list] = None
    # Parâmetros extras opcionais — ignorados se o provider não suportar
    extras: dict = field(default_factory=dict)
