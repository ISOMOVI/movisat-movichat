from sqlalchemy import Column, BigInteger, Integer, String, Boolean, DateTime, Numeric, Date, Time, JSON, ForeignKey, UniqueConstraint, Index, func
from database import Base


class Position(Base):
    __tablename__ = "positions"
    __table_args__ = (
        Index("idx_positions_vehicle_coletado", "vehicle_id", "coletado_em"),
        Index("idx_positions_coletado", "coletado_em"),
    )

    id          = Column(BigInteger, primary_key=True, index=True)
    vehicle_id  = Column(Integer, ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    latitude    = Column(Numeric(10, 7), nullable=True)
    longitude   = Column(Numeric(10, 7), nullable=True)
    velocidade  = Column(Integer, nullable=True)
    ignicao     = Column(Boolean, nullable=True)
    endereco    = Column(String, nullable=True)
    motorista   = Column(String, nullable=True)
    mot_id      = Column(Integer, nullable=True)
    tipo_evento = Column(String(100), nullable=True)
    id_evento   = Column(Integer, nullable=True)
    odometro    = Column(BigInteger, nullable=True)
    horimetro   = Column(BigInteger, nullable=True)
    bateria     = Column(Numeric(5, 2), nullable=True)
    rpm         = Column(Integer, nullable=True)
    coletado_em = Column(DateTime, nullable=False)
    created_at  = Column(DateTime, server_default=func.now())


class VehicleDailySummary(Base):
    __tablename__ = "vehicle_daily_summary"
    __table_args__ = (
        UniqueConstraint("vehicle_id", "data"),
        Index("idx_summary_vehicle_data", "vehicle_id", "data"),
    )

    id                    = Column(Integer, primary_key=True, index=True)
    vehicle_id            = Column(Integer, ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False)
    data                  = Column(Date, nullable=False)
    km_rodados            = Column(Numeric(10, 2), default=0)
    tempo_movimento_min   = Column(Integer, default=0)
    tempo_parado_min      = Column(Integer, default=0)
    tempo_ocioso_min      = Column(Integer, default=0)  # etapa 27: vel=0 e ign=true
    tempo_desligado_min   = Column(Integer, default=0)  # etapa 27: ign=false
    max_velocidade        = Column(Integer, default=0)
    qtd_excesso_vel       = Column(Integer, default=0)
    qtd_ignicao_ligada    = Column(Integer, default=0)
    primeira_ignicao      = Column(Time, nullable=True)
    ultima_ignicao_deslig = Column(Time, nullable=True)
    endereco_inicio       = Column(String, nullable=True)
    endereco_fim          = Column(String, nullable=True)
    linha_do_tempo        = Column(JSON, nullable=True)
    criado_em             = Column(DateTime, server_default=func.now())
