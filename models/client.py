from sqlalchemy import Column, Integer, SmallInteger, String, Boolean, DateTime, Date, Text, func
from database import Base


class Client(Base):
    __tablename__ = "clients"

    id             = Column(Integer, primary_key=True, index=True)
    nome           = Column(String(100), nullable=False)
    login          = Column(String(50), unique=True, nullable=False, index=True)
    weso_key       = Column(String, nullable=True)
    ativo          = Column(Boolean, default=True)
    criado_em      = Column(DateTime, server_default=func.now())
    razao_social   = Column(String(150), nullable=True)
    cnpj           = Column(String(18), nullable=True)
    contato_nome   = Column(String(100), nullable=True)
    contato_email  = Column(String(100), nullable=True)
    contato_tel    = Column(String(20), nullable=True)
    observacoes    = Column(String, nullable=True)
    ativo_desde    = Column(Date, nullable=True)
    prompt_perfil  = Column(Text, nullable=True)
    plano_llm      = Column(SmallInteger, nullable=True, default=2)
