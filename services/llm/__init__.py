"""
services.llm — LLM Gateway do MoviChat.

Uso padrão:
    from services.llm import get_gateway, LLMParams, classificar_tema

    resposta, tokens = await get_gateway().chat_completion(contexto, pergunta, historico)
"""
from services.llm.gateway import LLMGateway, get_gateway, reset_gateway, classificar_tema
from services.llm.params import LLMParams

__all__ = [
    "LLMGateway",
    "LLMParams",
    "get_gateway",
    "reset_gateway",
    "classificar_tema",
]
