from sqlalchemy import Column, BigInteger, Integer, String, DateTime, JSON, ForeignKey, Index, func
from database import Base


class ChatSession(Base):
    __tablename__ = "chat_sessions"
    __table_args__ = (
        Index("idx_chat_client_criado", "client_id", "criado_em"),
    )

    id             = Column(BigInteger, primary_key=True, index=True)
    client_id      = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    pergunta       = Column(String, nullable=False)
    resposta       = Column(String, nullable=True)
    tokens_usados  = Column(Integer, default=0)
    tema           = Column(String(50), nullable=True)
    provider_usado = Column(String(20), nullable=True)
    funcao_usada   = Column(String(50), nullable=True)
    criado_em      = Column(DateTime, server_default=func.now())


class FleetContextCache(Base):
    __tablename__ = "fleet_context_cache"

    client_id     = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), primary_key=True)
    contexto_json = Column(JSON, nullable=False)
    atualizado_em = Column(DateTime, server_default=func.now(), onupdate=func.now())
