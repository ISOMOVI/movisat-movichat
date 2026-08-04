from sqlalchemy import Column, Integer, String, Boolean, Text, DateTime, ForeignKey, Index, func
from database import Base


class ClientUser(Base):
    __tablename__ = "client_users"
    __table_args__ = (
        Index("idx_client_users_client", "client_id"),
        Index("idx_client_users_login",  "login"),
    )

    id         = Column(Integer, primary_key=True, index=True)
    client_id  = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    nome       = Column(String(100), nullable=False)
    login      = Column(String(50), nullable=False, unique=True)
    senha_hash = Column(Text, nullable=False)
    email      = Column(String(120), nullable=True)
    telefone   = Column(String(20), nullable=True)
    cpf        = Column(String(14), nullable=True)
    is_owner   = Column(Boolean, default=False, nullable=False)
    ativo      = Column(Boolean, default=True,  nullable=False)
    criado_em  = Column(DateTime, server_default=func.now())
    ultimo_login = Column(DateTime, nullable=True)
    deve_trocar_senha = Column(Boolean, default=False, nullable=False)  # true após reset via "esqueci minha senha"
