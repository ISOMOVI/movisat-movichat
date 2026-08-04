"""
Protocolo base para todos os providers de LLM.
Novos providers devem herdar LLMProvider e implementar complete() e is_configured.
"""
from abc import ABC, abstractmethod
from services.llm.params import LLMParams


class LLMProvider(ABC):
    name: str = ""
    model: str = ""

    @abstractmethod
    async def complete(
        self,
        messages: list[dict],
        params: LLMParams,
    ) -> tuple[str, int]:
        """Executa a completion e retorna (resposta, tokens_usados)."""
        ...

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """True se a API key está presente e o provider pode ser usado."""
        ...
