from sqlalchemy import Column, Integer, String, Boolean, DateTime, Numeric, ForeignKey, UniqueConstraint, func
from database import Base


class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = (UniqueConstraint("client_id", "placa"),)

    id        = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    placa     = Column(String(20), nullable=False)
    apelido   = Column(String(50), nullable=True)
    eqp_id    = Column(Integer, nullable=True)
    ativo            = Column(Boolean, default=True)
    is_redundant     = Column(Boolean, default=False)   # etapa 25
    ultima_vez_visto = Column(DateTime, nullable=True)  # etapa 21


class VehicleCurrentStatus(Base):
    __tablename__ = "vehicle_current_status"

    vehicle_id    = Column(Integer, ForeignKey("vehicles.id", ondelete="CASCADE"), primary_key=True)
    latitude      = Column(Numeric(10, 7), nullable=True)
    longitude     = Column(Numeric(10, 7), nullable=True)
    velocidade    = Column(Integer, nullable=True)
    ignicao       = Column(Boolean, nullable=True)
    endereco      = Column(String, nullable=True)
    motorista     = Column(String, nullable=True)
    mot_id        = Column(Integer, nullable=True)   # RFID/iButton ID
    bateria       = Column(Numeric(5, 2), nullable=True)
    parado_desde  = Column(DateTime, nullable=True)
    atualizado_em = Column(DateTime, server_default=func.now(), onupdate=func.now())
