"""Preferências de notificação por usuário (canal x tipo de evento).

Duas formas de acesso, mesma preferência por baixo:
  /minha    — painel logado (Bearer token normal, via get_current_client_user)
  /via-link — link de descadastro no rodapé do e-mail (token JWT de curta duração
              e escopo próprio "notif_prefs", sem exigir login)
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from datetime import datetime, timedelta
from jose import jwt, JWTError

from database import get_db
from models.client_user import ClientUser
from models.notification_preference import NotificationPreference
from routers.auth import get_current_client_user, ALGORITHM
from config import settings

router = APIRouter(prefix="/client/notificacoes", tags=["notificacoes"])

CANAIS = ("push", "whatsapp", "email")
TIPOS_EVENTO = ("alertas_rastreador", "eventos_cerca", "relatorio_mensal")


class PreferenciaUpdate(BaseModel):
    canal: str
    tipo_evento: str
    habilitado: bool


def criar_token_notificacoes(client_user_id: int) -> str:
    """Token de curta duração (7 dias) só para a tela de notificações — usado no link do e-mail."""
    payload = {
        "tipo": "notif_prefs",
        "user_id": client_user_id,
        "exp": datetime.utcnow() + timedelta(days=7),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


async def _resolver_usuario_por_token(token: str, db: AsyncSession) -> ClientUser:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(401, "Link inválido ou expirado")
    if payload.get("tipo") != "notif_prefs":
        raise HTTPException(401, "Link inválido")
    user = await db.get(ClientUser, payload.get("user_id"))
    if not user or not user.ativo:
        raise HTTPException(401, "Usuário não encontrado")
    return user


def _fmt_preferencias(prefs: list[NotificationPreference]) -> list[dict]:
    existentes = {(p.canal, p.tipo_evento): p.habilitado for p in prefs}
    saida = []
    for canal in CANAIS:
        for tipo in TIPOS_EVENTO:
            saida.append({
                "canal": canal,
                "tipo_evento": tipo,
                # padrão: habilitado, exceto whatsapp (canal ainda não ativo, aguarda número da Nina/ATENDIMENTO)
                "habilitado": existentes.get((canal, tipo), canal != "whatsapp"),
            })
    return saida


async def _salvar_preferencia(usuario_id: int, body: PreferenciaUpdate, db: AsyncSession) -> dict:
    if body.canal not in CANAIS:
        raise HTTPException(400, f"Canal inválido. Use um de: {', '.join(CANAIS)}")
    if body.tipo_evento not in TIPOS_EVENTO:
        raise HTTPException(400, f"Tipo de evento inválido. Use um de: {', '.join(TIPOS_EVENTO)}")

    result = await db.execute(
        select(NotificationPreference).where(
            NotificationPreference.client_user_id == usuario_id,
            NotificationPreference.canal == body.canal,
            NotificationPreference.tipo_evento == body.tipo_evento,
        )
    )
    pref = result.scalar_one_or_none()
    if pref:
        pref.habilitado = body.habilitado
    else:
        db.add(NotificationPreference(
            client_user_id=usuario_id, canal=body.canal,
            tipo_evento=body.tipo_evento, habilitado=body.habilitado,
        ))
    await db.commit()
    return {"canal": body.canal, "tipo_evento": body.tipo_evento, "habilitado": body.habilitado}


# ── Painel logado ──────────────────────────────────────────────────────────────

@router.get("/minha")
async def listar_minhas_preferencias(
    usuario: ClientUser = Depends(get_current_client_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(NotificationPreference).where(NotificationPreference.client_user_id == usuario.id)
    )
    return {"usuario": usuario.nome, "preferencias": _fmt_preferencias(result.scalars().all())}


@router.put("/minha")
async def atualizar_minha_preferencia(
    body: PreferenciaUpdate,
    usuario: ClientUser = Depends(get_current_client_user),
    db: AsyncSession = Depends(get_db),
):
    return await _salvar_preferencia(usuario.id, body, db)


# ── Link do e-mail (sem login) ──────────────────────────────────────────────────

@router.get("/via-link")
async def listar_preferencias_via_link(
    token: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    usuario = await _resolver_usuario_por_token(token, db)
    result = await db.execute(
        select(NotificationPreference).where(NotificationPreference.client_user_id == usuario.id)
    )
    return {"usuario": usuario.nome, "preferencias": _fmt_preferencias(result.scalars().all())}


@router.put("/via-link")
async def atualizar_preferencia_via_link(
    body: PreferenciaUpdate,
    token: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    usuario = await _resolver_usuario_por_token(token, db)
    return await _salvar_preferencia(usuario.id, body, db)
