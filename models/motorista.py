from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, UniqueConstraint, Index
from database import Base


class Motorista(Base):
    __tablename__ = "motoristas"
    __table_args__ = (
        UniqueConstraint("client_id", "nome", name="uq_motoristas_client_nome"),
        Index("idx_motoristas_client", "client_id"),
    )

    id               = Column(Integer, primary_key=True, index=True)
    client_id        = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    nome             = Column(String(100), nullable=False)
    id_externo       = Column(Integer, nullable=True)   # RFID/iButton numeric ID
    ultima_vez_visto = Column(DateTime, nullable=True)
    ativo            = Column(Boolean, default=True)
