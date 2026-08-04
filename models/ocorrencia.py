from sqlalchemy import Column, Integer, String, Boolean, DateTime, Numeric, ForeignKey, Index, func
from database import Base


class Ocorrencia(Base):
    __tablename__ = "ocorrencias"
    __table_args__ = (
        Index("idx_ocorr_client_data",   "client_id",  "ocorreu_em"),
        Index("idx_ocorr_vehicle_data",  "vehicle_id", "ocorreu_em"),
        Index("idx_ocorr_nao_resolvido", "client_id",  "resolvido"),
    )

    id           = Column(Integer, primary_key=True, index=True)
    client_id    = Column(Integer, ForeignKey("clients.id",  ondelete="CASCADE"), nullable=False)
    vehicle_id   = Column(Integer, ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    tipo         = Column(String(50),  nullable=False)
    subtipo      = Column(String(100), nullable=False)
    id_evento    = Column(Integer, nullable=True)
    severidade   = Column(String(10),  nullable=False)
    placa        = Column(String(20),  nullable=True)
    motorista    = Column(String(150), nullable=True)
    mot_id       = Column(Integer, nullable=True)
    velocidade   = Column(Integer, nullable=True)
    endereco     = Column(String,  nullable=True)
    latitude     = Column(Numeric(10, 7), nullable=True)
    longitude    = Column(Numeric(10, 7), nullable=True)
    ocorreu_em   = Column(DateTime, nullable=False)
    detectado_em = Column(DateTime, server_default=func.now())
    visto        = Column(Boolean, default=False)
    resolvido    = Column(Boolean, default=False)
