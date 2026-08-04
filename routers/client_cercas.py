"""Etapa 31 — Cercas virtuais (fase 1: criação por endereço, sem mapa)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel, Field
from typing import Optional

from database import get_db
from models.cerca import Cerca, CercaVeiculo
from models.vehicle import Vehicle
from routers.auth import get_current_client
from services.geocoding import geocode

router = APIRouter(prefix="/client/cercas", tags=["cercas"])


class CercaCreate(BaseModel):
    nome: str
    tipo: str = "circulo"  # só 'circulo' suportado nesta fase — 'poligono' aguarda mapa (etapa futura, ~20/07)
    endereco: str
    cep: Optional[str] = None
    raio_m: int = Field(ge=5, le=500)
    placas: list[str] = []


@router.post("")
async def criar_cerca(
    body: CercaCreate,
    client=Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    if body.tipo != "circulo":
        raise HTTPException(
            400,
            "Só cercas do tipo 'circulo' são suportadas por enquanto — criação por polígono/mapa é etapa futura.",
        )

    coords = await geocode(body.endereco, body.cep)
    if not coords:
        raise HTTPException(
            422,
            "Não foi possível localizar esse endereço. Verifique e tente novamente, ou informe o CEP.",
        )
    lat, lon = coords

    cerca = Cerca(
        client_id=client.id,
        nome=body.nome,
        tipo="circulo",
        geom=f"SRID=4326;POINT({lon} {lat})",
        raio_m=body.raio_m,
        ativo=True,
    )
    db.add(cerca)
    await db.flush()

    vinculadas: list[str] = []
    for placa in body.placas:
        placa_norm = placa.strip().upper()
        if not placa_norm:
            continue
        result = await db.execute(
            select(Vehicle).where(Vehicle.client_id == client.id, Vehicle.placa == placa_norm)
        )
        veiculo = result.scalar_one_or_none()
        if veiculo:
            db.add(CercaVeiculo(cerca_id=cerca.id, vehicle_id=veiculo.id))
            vinculadas.append(placa_norm)

    await db.commit()

    return {
        "id": cerca.id,
        "nome": cerca.nome,
        "raio_m": cerca.raio_m,
        "latitude": lat,
        "longitude": lon,
        "placas_vinculadas": vinculadas,
        "placas_nao_encontradas": [
            p.strip().upper() for p in body.placas if p.strip().upper() not in vinculadas
        ],
    }


@router.get("")
async def listar_cercas(
    client=Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Cerca).where(Cerca.client_id == client.id).order_by(Cerca.criado_em.desc())
    )
    cercas = result.scalars().all()

    saida = []
    for c in cercas:
        cv_result = await db.execute(
            select(Vehicle.placa)
            .join(CercaVeiculo, CercaVeiculo.vehicle_id == Vehicle.id)
            .where(CercaVeiculo.cerca_id == c.id)
        )
        placas = [row[0] for row in cv_result.all()]
        saida.append({
            "id": c.id,
            "nome": c.nome,
            "tipo": c.tipo,
            "raio_m": c.raio_m,
            "ativo": c.ativo,
            "criado_em": c.criado_em.isoformat() if c.criado_em else None,
            "placas": placas,
        })

    return {"cercas": saida, "total": len(saida)}


@router.patch("/{cerca_id}")
async def alternar_cerca(
    cerca_id: int,
    ativo: bool,
    client=Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    cerca = await db.get(Cerca, cerca_id)
    if not cerca or cerca.client_id != client.id:
        raise HTTPException(404, "Cerca não encontrada")
    cerca.ativo = ativo
    await db.commit()
    return {"id": cerca.id, "ativo": cerca.ativo}
