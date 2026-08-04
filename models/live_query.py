from sqlalchemy import Column, Integer, DateTime, ForeignKey, func
from database import Base


class FleetLiveQuery(Base):
    __tablename__ = "fleet_live_query"

    client_id       = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), primary_key=True)
    ultima_consulta = Column(DateTime, nullable=True)
    total_consultas = Column(Integer, default=0)
