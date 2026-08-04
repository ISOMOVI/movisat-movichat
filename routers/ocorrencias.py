from datetime import date, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from database import get_db
from models.ocorrencia import Ocorrencia
from models.client import Client
from routers.auth import get_current_client

router = APIRouter(tags=["ocorrencias"])


def _fmt(o: Ocorrencia) -> dict:
    return {
        "id": o.id, "client_id": o.client_id, "vehicle_id": o.vehicle_id,
        "tipo": o.tipo, "subtipo": o.subtipo, "severidade": o.severidade,
        "placa": o.placa, "motorista": o.motorista, "mot_id": o.mot_id,
        "velocidade": o.velocidade, "endereco": o.endereco,
        "latitude": float(o.latitude) if o.latitude else None,
        "longitude": float(o.longitude) if o.longitude else None,
        "ocorreu_em": o.ocorreu_em.strftime("%d/%m/%Y %H:%M") if o.ocorreu_em else None,
        "ocorreu_em_iso": o.ocorreu_em.isoformat() if o.ocorreu_em else None,
        "visto": o.visto, "resolvido": o.resolvido,
    }


def _build_query(base_q, client_id=None, severidade=None, tipo=None,
                 resolvido=None, de=None, ate=None, limite=200):
    q = base_q.order_by(Ocorrencia.ocorreu_em.desc())
    if client_id  is not None: q = q.where(Ocorrencia.client_id  == client_id)
    if severidade:             q = q.where(Ocorrencia.severidade  == severidade)
    if tipo:                   q = q.where(Ocorrencia.tipo        == tipo)
    if resolvido  is not None: q = q.where(Ocorrencia.resolvido   == resolvido)
    if de:
        try: q = q.where(Ocorrencia.ocorreu_em >= date.fromisoformat(de))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Data 'de' inválida: {de!r} (esperado YYYY-MM-DD)")
    if ate:
        try: q = q.where(Ocorrencia.ocorreu_em < date.fromisoformat(ate) + timedelta(days=1))
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Data 'ate' inválida: {ate!r} (esperado YYYY-MM-DD)")
    return q.limit(limite)


# ── Client helpers ────────────────────────────────────────────────────────────

async def _client_list(client_id, severidade, tipo, resolvido, de, ate, limite, db):
    q = _build_query(
        select(Ocorrencia).where(Ocorrencia.client_id == client_id),
        severidade=severidade, tipo=tipo, resolvido=resolvido,
        de=de, ate=ate, limite=limite
    )
    result = await db.execute(q)
    return [_fmt(o) for o in result.scalars().all()]


async def _client_resumo_data(client_id, db):
    r = await db.execute(
        select(Ocorrencia.severidade, func.count().label("total"))
        .where(Ocorrencia.client_id == client_id, Ocorrencia.resolvido == False)
        .group_by(Ocorrencia.severidade)
    )
    contagens = {row.severidade: row.total for row in r.all()}
    return {
        "critico": contagens.get("critico", 0),
        "aviso":   contagens.get("aviso",   0),
        "info":    contagens.get("info",    0),
        "total":   sum(contagens.values()),
    }


# ── Client /client/eventos/* ───────────────────────────────────────────────────

@router.get("/client/eventos")
async def client_eventos_listar(
    severidade: Optional[str]  = Query(None),
    tipo:       Optional[str]  = Query(None),
    resolvido:  Optional[bool] = Query(None),
    de:         Optional[str]  = Query(None),
    ate:        Optional[str]  = Query(None),
    limite:     int            = Query(200, le=500),
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    return await _client_list(cliente.id, severidade, tipo, resolvido, de, ate, limite, db)


@router.get("/client/eventos/resumo")
async def client_eventos_resumo(
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    return await _client_resumo_data(cliente.id, db)


@router.patch("/client/eventos/{ocorrencia_id}/resolver")
async def client_eventos_resolver(
    ocorrencia_id: int,
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    o = await db.get(Ocorrencia, ocorrencia_id)
    if not o or o.client_id != cliente.id:
        raise HTTPException(404, "Ocorrencia nao encontrada")
    o.resolvido = True
    o.visto     = True
    await db.commit()
    return {"ok": True}
