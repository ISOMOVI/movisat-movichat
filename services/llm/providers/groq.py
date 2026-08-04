"""
Adapter Groq / openai/gpt-oss-20b.
Usa o mesmo OpenAI SDK com base_url do Groq.

Parâmetros não suportados pelo Groq são filtrados antes do envio
para evitar erros 422 silenciosos.
"""
from openai import AsyncOpenAI
from config import settings
from services.llm.params import LLMParams
from services.llm.providers.base import LLMProvider

# Parâmetros da spec OpenAI que o Groq não aceita
_UNSUPPORTED = frozenset({"presence_penalty", "frequency_penalty", "logit_bias"})


class GroqProvider(LLMProvider):
    name = "groq"
    model = "openai/gpt-oss-20b"

    def __init__(self):
        self._client: AsyncOpenAI | None = None

    def _get_client(self) -> AsyncOpenAI:
        if not self._client:
            self._client = AsyncOpenAI(
                api_key=settings.groq_api_key,
                base_url="https://api.groq.com/openai/v1",
            )
        return self._client

    @property
    def is_configured(self) -> bool:
        return bool(settings.groq_api_key)

    async def complete(self, messages: list[dict], params: LLMParams) -> tuple[str, int]:
        extras = {k: v for k, v in (params.extras or {}).items() if k not in _UNSUPPORTED}
        resp = await self._get_client().chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=params.max_tokens,
            temperature=params.temperature,
            top_p=params.top_p,
            stream=params.stream,
            **extras,
        )
        if not resp.choices:
            raise ValueError("Groq retornou choices vazio (possível filtro de conteúdo)")
        resposta = resp.choices[0].message.content or ""
        tokens = resp.usage.total_tokens if resp.usage else 0
        return resposta, tokens
