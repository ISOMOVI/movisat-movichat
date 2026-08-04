from sqlalchemy import Column, BigInteger, Integer, String, Boolean, DateTime, ForeignKey, Index, func
from database import Base


class WesoErrorLog(Base):
    __tablename__ = "weso_error_logs"
    __table_args__ = (
        Index("idx_weso_log_client", "client_id", "resolvido"),
        Index("idx_weso_log_criado", "criado_em"),
    )

    id              = Column(BigInteger, primary_key=True, index=True)
    client_id       = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False)
    tipo            = Column(String(30))   # sync_5min | batch_noturno | manual | validacao | ao_vivo
    endpoint        = Column(String(200))
    http_status     = Column(Integer)
    mensagem_erro   = Column(String, nullable=False)
    resolvido       = Column(Boolean, default=False)
    criado_em       = Column(DateTime, server_default=func.now())
