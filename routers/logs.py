from fastapi import APIRouter, Depends, Query
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import Optional

from database import get_db
from models.weso_log import WesoErrorLog
from models.client import Client
from routers.auth import get_current_admin

router = APIRouter(prefix="/admin/logs", tags=["logs"])


@router.get("")
async def listar(
    client_id: Optional[int] = Query(None),
    resolvido: Optional[bool] = Query(None),
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    q = select(WesoErrorLog)
    if client_id: q = q.where(WesoErrorLog.client_id == client_id)
    if resolvido is not None: q = q.where(WesoErrorLog.resolvido == resolvido)
    q = q.order_by(WesoErrorLog.criado_em.desc()).limit(200)
    result = await db.execute(q)
    logs = result.scalars().all()

    # Enriquecer com nome do cliente
    out = []
    nomes: dict = {}
    for l in logs:
        if l.client_id not in nomes:
            c = await db.get(Client, l.client_id)
            nomes[l.client_id] = c.nome if c else "—"
        out.append({
            "id": l.id, "client_id": l.client_id, "cliente_nome": nomes[l.client_id],
            "tipo": l.tipo, "endpoint": l.endpoint, "http_status": l.http_status,
            "mensagem_erro": l.mensagem_erro, "resolvido": l.resolvido,
            "criado_em": l.criado_em.isoformat() if l.criado_em else None,
        })
    return out


@router.delete("")
async def limpar(
    antes_de: str = Query(None, description="YYYY-MM-DD -- remove logs criados antes dessa data. Sem esse parametro, remove tudo."),
    apenas_resolvidos: bool = Query(True, description="Se true (padrao), so remove logs ja marcados como resolvidos -- protege pendentes de limpeza acidental"),
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    q = select(WesoErrorLog)
    if antes_de:
        try:
            corte = datetime.strptime(antes_de, "%Y-%m-%d")
        except ValueError:
            corte = datetime.now() - timedelta(days=1)
        q = q.where(WesoErrorLog.criado_em < corte)
    if apenas_resolvidos:
        q = q.where(WesoErrorLog.resolvido == True)
    result = await db.execute(q)
    logs = result.scalars().all()
    total = len(logs)
    for l in logs:
        await db.delete(l)
    await db.commit()
    return {"ok": True, "removidos": total}


@router.patch("/{log_id}/resolver")
async def resolver(log_id: int, _=Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    log = await db.get(WesoErrorLog, log_id)
    if log:
        log.resolvido = True
        await db.commit()
    return {"ok": True}
