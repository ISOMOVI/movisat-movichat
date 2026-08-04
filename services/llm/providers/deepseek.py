"""
Adapter DeepSeek Chat.
API compatível com OpenAI SDK — usa base_url customizada.
"""
import logging
from openai import AsyncOpenAI
from config import settings
from services.llm.params import LLMParams
from services.llm.providers.base import LLMProvider

logger = logging.getLogger(__name__)


class DeepSeekProvider(LLMProvider):
    # "deepseek-chat" e "deepseek-reasoner" são desativados pela DeepSeek em
    # 2026-07-24 15:59 UTC — migrado em 2026-07-15 pra "deepseek-v4-flash"
    # com thinking mode desligado (extra_body abaixo), que reproduz o
    # comportamento não-pensante do antigo "deepseek-chat". Não trocar de
    # volta pro nome antigo mesmo que pareça "mais estável" — ele para de
    # funcionar de vez após a data acima.
    name = "deepseek"
    model = "deepseek-v4-flash"

    # O SDK da OpenAI vem com read=600s e max_retries=2 — até ~30 min de
    # trabalho por trás de um nginx que corta em 120s. O cliente recebia 504
    # sem explicação enquanto o backend seguia gastando token numa resposta
    # que ninguém ia ler. Teto abaixo do nginx, com 1 retry: uma rodada de
    # tool-calling completa cabe folgada em 45s (medido: 2 a 6s por rodada).
    _TIMEOUT_S = 45.0
    _MAX_RETRIES = 1

    def __init__(self):
        self._client: AsyncOpenAI | None = None

    def _get_client(self) -> AsyncOpenAI:
        if not self._client:
            self._client = AsyncOpenAI(
                api_key=settings.deepseek_api_key,
                base_url="https://api.deepseek.com",
                timeout=self._TIMEOUT_S,
                max_retries=self._MAX_RETRIES,
            )
        return self._client

    @property
    def is_configured(self) -> bool:
        return bool(settings.deepseek_api_key)

    async def complete(self, messages: list[dict], params: LLMParams) -> tuple[str, int]:
        resp = await self._get_client().chat.completions.create(
            model=self.model,
            messages=messages,
            max_tokens=params.max_tokens,
            temperature=params.temperature,
            top_p=params.top_p,
            stream=params.stream,
            extra_body={"thinking": {"type": "disabled"}},
            **(params.extras or {}),
        )
        if not resp.choices:
            raise ValueError("DeepSeek retornou choices vazio (possível filtro de conteúdo)")
        resposta = resp.choices[0].message.content or ""
        tokens = resp.usage.total_tokens if resp.usage else 0

        # Visibilidade de cache — sem isso não dá pra saber se o context caching
        # da DeepSeek está sendo aproveitado ou não (achado da auditoria de custo, 2026-07-14).
        if resp.usage:
            hit = getattr(resp.usage, "prompt_cache_hit_tokens", None)
            miss = getattr(resp.usage, "prompt_cache_miss_tokens", None)
            if hit is not None:
                logger.info(
                    "DeepSeek cache: hit=%s miss=%s total=%s",
                    hit, miss, tokens,
                )

        return resposta, tokens
