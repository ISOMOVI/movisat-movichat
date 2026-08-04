from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, func
from geoalchemy2 import Geometry
from database import Base


class Cerca(Base):
    __tablename__ = "cercas"

    id          = Column(Integer, primary_key=True, index=True)
    client_id   = Column(Integer, ForeignKey("clients.id", ondelete="CASCADE"), nullable=False, index=True)
    nome        = Column(String(100), nullable=False)
    tipo        = Column(String(10), nullable=False)  # 'circulo' | 'poligono'
    # 'circulo' → geom guarda um POINT (centro), containment via ST_DWithin(geography, raio_m)
    # 'poligono' → geom guarda um POLYGON, containment via ST_Contains
    geom        = Column(Geometry(geometry_type="GEOMETRY", srid=4326), nullable=False)
    raio_m      = Column(Integer, nullable=True)  # obrigatório só para tipo='circulo'
    ativo       = Column(Boolean, default=True)
    criado_em   = Column(DateTime, server_default=func.now())


class CercaVeiculo(Base):
    __tablename__ = "cerca_veiculos"

    id         = Column(Integer, primary_key=True, index=True)
    cerca_id   = Column(Integer, ForeignKey("cercas.id", ondelete="CASCADE"), nullable=False, index=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True)
    criado_em  = Column(DateTime, server_default=func.now())

    __table_args__ = ({"sqlite_autoincrement": False},)


class CercaEvento(Base):
    __tablename__ = "cerca_eventos"

    id         = Column(Integer, primary_key=True, index=True)
    cerca_id   = Column(Integer, ForeignKey("cercas.id", ondelete="CASCADE"), nullable=False, index=True)
    vehicle_id = Column(Integer, ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False, index=True)
    tipo       = Column(String(10), nullable=False)  # 'entrada' | 'saida'
    latitude   = Column(String(20), nullable=True)
    longitude  = Column(String(20), nullable=True)
    criado_em  = Column(DateTime, server_default=func.now(), index=True)
