from sqlalchemy import Column, Integer, String, Boolean, DateTime, func
from database import Base


class AdminUser(Base):
    __tablename__ = "admin_users"

    id         = Column(Integer, primary_key=True, index=True)
    nome       = Column(String(100), nullable=False)
    login      = Column(String(50), unique=True, nullable=False, index=True)
    senha_hash = Column(String, nullable=False)
    ativo      = Column(Boolean, default=True)
    criado_em  = Column(DateTime, server_default=func.now())
