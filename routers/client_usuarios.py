"""Etapa 24 — Gestão de usuários por empresa (client_users)."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from typing import Optional
from passlib.context import CryptContext
import re

from database import get_db
from models.client_user import ClientUser
from models.client import Client
from routers.auth import get_current_admin, get_current_client_user

router = APIRouter(tags=["client_usuarios"])
pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

LIMITE_SELF_SERVICE = 5
LIMITE_ADMIN        = 10


class UserCreate(BaseModel):
    nome: str
    login: str
    senha: str
    email: Optional[str] = None
    telefone: Optional[str] = None
    cpf: Optional[str] = None

class UserUpdate(BaseModel):
    nome: Optional[str] = None
    senha: Optional[str] = None
    email: Optional[str] = None
    telefone: Optional[str] = None
    cpf: Optional[str] = None
    ativo: Optional[bool] = None
    is_owner: Optional[bool] = None


def _validar_input(texto: str, campo: str, max_len: int = 100):
    if not texto or not texto.strip():
        raise HTTPException(400, f"{campo} nao pode ser vazio")
    if len(texto) > max_len:
        raise HTTPException(400, f"{campo} muito longo (max {max_len})")
    if re.search(r'[<>\'"`;\\]', texto):
        raise HTTPException(400, f"{campo} contem caracteres invalidos")


def _fmt_user(u: ClientUser) -> dict:
    return {
        "id": u.id, "client_id": u.client_id, "nome": u.nome,
        "login": u.login, "email": getattr(u, "email", None),
        "telefone": u.telefone, "cpf": u.cpf,
        "is_owner": u.is_owner, "ativo": u.ativo,
        "criado_em": u.criado_em.isoformat() if u.criado_em else None,
        "ultimo_login": u.ultimo_login.isoformat() if u.ultimo_login else None,
    }


@router.get("/client/usuarios")
async def listar_meus_usuarios(
    eu: ClientUser = Depends(get_current_client_user),
    db: AsyncSession = Depends(get_db),
):
    if not eu.is_owner:
        raise HTTPException(403, "Somente o owner pode gerenciar usuarios")
    result = await db.execute(
        select(ClientUser).where(ClientUser.client_id == eu.client_id).order_by(ClientUser.nome)
    )
    return [_fmt_user(u) for u in result.scalars().all()]


@router.post("/client/usuarios", status_code=201)
async def criar_usuario(
    body: UserCreate,
    eu: ClientUser = Depends(get_current_client_user),
    db: AsyncSession = Depends(get_db),
):
    if not eu.is_owner:
        raise HTTPException(403, "Somente o owner pode criar usuarios")
    _validar_input(body.nome, "Nome")
    _validar_input(body.login, "Login", 50)
    _validar_input(body.senha, "Senha", 128)
    cnt = await db.execute(
        select(func.count()).where(
            ClientUser.client_id == eu.client_id,
            ClientUser.is_owner == False,
            ClientUser.ativo == True,
        )
    )
    if (cnt.scalar() or 0) >= LIMITE_SELF_SERVICE:
        raise HTTPException(403,
            f"Limite de {LIMITE_SELF_SERVICE} usuarios atingido. Solicite ao administrador.")
    existe = await db.execute(select(ClientUser).where(ClientUser.login == body.login))
    if existe.scalar_one_or_none():
        raise HTTPException(409, "Login ja em uso")
    u = ClientUser(
        client_id=eu.client_id, nome=body.nome.strip(), login=body.login.strip(),
        senha_hash=pwd_ctx.hash(body.senha), cpf=body.cpf, telefone=body.telefone,
        is_owner=False,
    )
    if body.email is not None:
        u.email = body.email.strip() or None
    db.add(u)
    await db.commit()
    await db.refresh(u)
    return _fmt_user(u)


@router.put("/client/usuarios/{user_id}")
async def editar_usuario(
    user_id: int, body: UserUpdate,
    eu: ClientUser = Depends(get_current_client_user),
    db: AsyncSession = Depends(get_db),
):
    u = await db.get(ClientUser, user_id)
    if not u or u.client_id != eu.client_id:
        raise HTTPException(404, "Usuario nao encontrado")
    if not eu.is_owner and eu.id != user_id:
        raise HTTPException(403, "Acesso negado")
    if body.ativo is False and u.is_owner:
        cnt = await db.execute(
            select(func.count()).where(
                ClientUser.client_id == eu.client_id,
                ClientUser.is_owner == True, ClientUser.ativo == True,
            )
        )
        if (cnt.scalar() or 0) <= 1:
            raise HTTPException(400, "Nao e possivel desativar o unico owner ativo")
    if body.nome     is not None: u.nome       = body.nome.strip()
    if body.senha    is not None: u.senha_hash = pwd_ctx.hash(body.senha)
    if body.email    is not None: u.email      = body.email.strip() or None
    if body.telefone is not None: u.telefone   = body.telefone
    if body.cpf      is not None: u.cpf        = body.cpf
    if body.ativo    is not None: u.ativo      = body.ativo
    await db.commit()
    return {"ok": True}


@router.delete("/client/usuarios/{user_id}")
async def excluir_usuario(
    user_id: int,
    eu: ClientUser = Depends(get_current_client_user),
    db: AsyncSession = Depends(get_db),
):
    if not eu.is_owner:
        raise HTTPException(403, "Somente o owner pode excluir usuarios")
    u = await db.get(ClientUser, user_id)
    if not u or u.client_id != eu.client_id:
        raise HTTPException(404, "Usuario nao encontrado")
    if u.is_owner:
        raise HTTPException(400, "Nao e possivel excluir o owner")
    if u.id == eu.id:
        raise HTTPException(400, "Nao e possivel excluir seu proprio usuario")
    await db.delete(u)
    await db.commit()
    return {"ok": True}


@router.get("/admin/clientes/{client_id}/usuarios")
async def admin_listar_usuarios(
    client_id: int,
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ClientUser).where(ClientUser.client_id == client_id).order_by(ClientUser.nome)
    )
    return [_fmt_user(u) for u in result.scalars().all()]


@router.post("/admin/clientes/{client_id}/usuarios", status_code=201)
async def admin_criar_usuario(
    client_id: int, body: UserCreate,
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    empresa = await db.get(Client, client_id)
    if not empresa:
        raise HTTPException(404, "Empresa nao encontrada")
    _validar_input(body.nome, "Nome")
    _validar_input(body.login, "Login", 50)
    _validar_input(body.senha, "Senha", 128)
    cnt = await db.execute(
        select(func.count()).where(ClientUser.client_id == client_id, ClientUser.ativo == True)
    )
    if (cnt.scalar() or 0) >= LIMITE_ADMIN:
        raise HTTPException(403, f"Limite de {LIMITE_ADMIN} usuarios por empresa atingido")
    existe = await db.execute(select(ClientUser).where(ClientUser.login == body.login))
    if existe.scalar_one_or_none():
        raise HTTPException(409, "Login ja em uso")
    u = ClientUser(
        client_id=client_id, nome=body.nome.strip(), login=body.login.strip(),
        senha_hash=pwd_ctx.hash(body.senha), cpf=body.cpf, telefone=body.telefone,
        is_owner=False,
    )
    db.add(u)
    await db.commit()
    await db.refresh(u)
    return _fmt_user(u)


@router.put("/admin/clientes/{client_id}/usuarios/{user_id}")
async def admin_editar_usuario(
    client_id: int, user_id: int, body: UserUpdate,
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    u = await db.get(ClientUser, user_id)
    if not u or u.client_id != client_id:
        raise HTTPException(404, "Usuario nao encontrado")
    if body.ativo is False and u.is_owner:
        cnt = await db.execute(
            select(func.count()).where(
                ClientUser.client_id == client_id,
                ClientUser.is_owner == True, ClientUser.ativo == True,
            )
        )
        if (cnt.scalar() or 0) <= 1:
            raise HTTPException(400, "Nao e possivel desativar o unico owner ativo")
    if body.is_owner is False and u.is_owner:
        cnt = await db.execute(
            select(func.count()).where(
                ClientUser.client_id == client_id,
                ClientUser.is_owner == True, ClientUser.ativo == True,
            )
        )
        if (cnt.scalar() or 0) <= 1:
            raise HTTPException(400, "Nao e possivel remover o unico owner ativo")
    if body.nome     is not None: u.nome       = body.nome.strip()
    if body.senha    is not None: u.senha_hash = pwd_ctx.hash(body.senha)
    if body.cpf      is not None: u.cpf        = body.cpf
    if body.telefone is not None: u.telefone   = body.telefone
    if body.ativo    is not None: u.ativo      = body.ativo
    if body.is_owner is not None: u.is_owner   = body.is_owner
    await db.commit()
    return {"ok": True}
