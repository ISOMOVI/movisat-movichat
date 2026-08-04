from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional
from passlib.context import CryptContext

from database import get_db
from models.admin_user import AdminUser
from routers.auth import get_current_admin

router = APIRouter(prefix="/admin/usuarios", tags=["usuarios"])
pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")


class UsuarioCreate(BaseModel):
    nome: str
    login: str
    senha: str


class UsuarioUpdate(BaseModel):
    nome: Optional[str] = None
    senha: Optional[str] = None
    ativo: Optional[bool] = None


@router.get("")
async def listar(_=Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(AdminUser).order_by(AdminUser.id))
    return [
        {"id": u.id, "nome": u.nome, "login": u.login, "ativo": u.ativo,
         "criado_em": u.criado_em.isoformat() if u.criado_em else None}
        for u in result.scalars().all()
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
async def criar(body: UsuarioCreate, _=Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    existe = await db.execute(select(AdminUser).where(AdminUser.login == body.login))
    if existe.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Login já cadastrado")
    u = AdminUser(nome=body.nome, login=body.login, senha_hash=pwd_ctx.hash(body.senha))
    db.add(u)
    await db.commit()
    await db.refresh(u)
    return {"id": u.id, "nome": u.nome, "login": u.login}


@router.put("/{user_id}")
async def editar(user_id: int, body: UsuarioUpdate, _=Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    u = await db.get(AdminUser, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    if body.nome  is not None: u.nome       = body.nome
    if body.senha is not None: u.senha_hash = pwd_ctx.hash(body.senha)
    if body.ativo is not None:
        # não permite desativar o último admin ativo
        if not body.ativo:
            ativos = await db.execute(select(AdminUser).where(AdminUser.ativo == True))
            if len(ativos.scalars().all()) <= 1:
                raise HTTPException(status_code=400, detail="Não é possível desativar o último usuário ativo")
        u.ativo = body.ativo
    await db.commit()
    return {"ok": True}
