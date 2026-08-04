from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    secret_key: str
    weso_base_url: str = "http://apirota.wesotecnologia.com.br"
    admin_login: str = "admin"
    admin_senha: str = "admin123"
    token_expire_hours: int = 8
    encryption_key: str = ""

    # ── LLM providers ──────────────────────────────────────────────────────────
    # Keys opcionais: ausência desativa o provider (is_configured=False)
    deepseek_api_key: str = ""
    groq_api_key: str = ""

    # Qual provider usar como primary: groq | deepseek
    llm_provider: str = "groq"

    # Estratégia de roteamento: single | fallback | shadow | smart
    llm_strategy: str = "single"

    # Limiar de complexidade para estratégia smart (tokens no contexto)
    llm_smart_threshold: int = 800

    class Config:
        env_file = ".env"


settings = Settings()
