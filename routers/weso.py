from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.client import Client
from services.sync_service import sync_ultima_posicao_cliente
from services.crypto_service import decrypt_key
from routers.auth import get_current_admin

router = APIRouter(prefix="/admin/sync", tags=["weso"])


@router.post("/{client_id}")
async def sync_manual(
    client_id: int,
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    cliente = await db.get(Client, client_id)
    if not cliente:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    if not cliente.weso_key:
        raise HTTPException(status_code=400, detail="Cliente sem KEY WESO configurada")

    await sync_ultima_posicao_cliente(client_id, decrypt_key(cliente.weso_key), cliente.nome)
    return {"ok": True, "cliente": cliente.nome}
