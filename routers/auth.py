import hmac
import logging
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, HTTPAuthorizationCredentials
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from jose import jwt, JWTError
from passlib.context import CryptContext

from database import get_db
from models.client import Client
from models.admin_user import AdminUser
from models.client_user import ClientUser
from config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])
bearer = HTTPBearer()
pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

ALGORITHM = "HS256"


class LoginInput(BaseModel):
    login: str
    senha: str


class TokenResponse(BaseModel):
    access_token: str
    tipo: str
    nome: str
    deve_trocar_senha: bool = False


class EsqueciSenhaInput(BaseModel):
    login: str


def criar_token(data: dict) -> str:
    payload = data.copy()
    payload["exp"] = datetime.utcnow() + timedelta(hours=settings.token_expire_hours)
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def decodificar_token(token: str) -> dict:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")


async def get_current_admin(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False)),
):
    raw = credentials.credentials if credentials else None
    if not raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Não autenticado")
    payload = decodificar_token(raw)
    if payload.get("tipo") != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado")
    return payload


async def get_current_client(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False)),
    db: AsyncSession = Depends(get_db),
):
    """Retorna o Client (empresa). Compatível com todas as rotas existentes."""
    raw = credentials.credentials if credentials else None
    if not raw:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Nao autenticado")
    payload = decodificar_token(raw)
    if payload.get("tipo") != "client":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado")
    client = await db.get(Client, payload.get("client_id"))
    if not client or not client.ativo:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Cliente inativo")
    return client


async def get_current_client_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer),
    db: AsyncSession = Depends(get_db),
):
    """Retorna o ClientUser (pessoa). Para endpoints de gestão de usuários."""
    payload = decodificar_token(credentials.credentials)
    if payload.get("tipo") != "client":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso negado")
    user = await db.get(ClientUser, payload.get("user_id"))
    if not user or not user.ativo:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário inativo")
    return user


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginInput, db: AsyncSession = Depends(get_db)):
    # Tenta login admin
    result_adm = await db.execute(select(AdminUser).where(AdminUser.login == body.login))
    admin_user = result_adm.scalar_one_or_none()
    if admin_user:
        if not admin_user.ativo:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário administrador desativado")
        if pwd_ctx.verify(body.senha, admin_user.senha_hash):
            token = criar_token({"tipo": "admin", "login": admin_user.login, "admin_id": admin_user.id})
            return TokenResponse(access_token=token, tipo="admin", nome=admin_user.nome)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Senha incorreta")

    if body.login == settings.admin_login:
        if hmac.compare_digest(body.senha, settings.admin_senha):
            token = criar_token({"tipo": "admin", "login": body.login})
            return TokenResponse(access_token=token, tipo="admin", nome="Administrador")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Senha incorreta")

    # Tenta login como usuário de empresa (client_users)
    result_cu = await db.execute(select(ClientUser).where(ClientUser.login == body.login))
    cu = result_cu.scalar_one_or_none()
    if cu:
        if not cu.ativo:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário desativado. Contate o administrador.")
        if pwd_ctx.verify(body.senha, cu.senha_hash):
            empresa = await db.get(Client, cu.client_id)
            if not empresa or not empresa.ativo:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Empresa inativa. Contate o suporte.")
            cu.ultimo_login = datetime.now()  # BRT: Postgres/SO desta VPS estao em America/Sao_Paulo (bug corrigido 2026-07-14 -- era .utcnow(), 3h adiantado na exibicao)
            await db.commit()
            token = criar_token({
                "tipo": "client",
                "client_id": cu.client_id,
                "user_id": cu.id,
                "login": cu.login,
                "nome": cu.nome,
                "is_owner": cu.is_owner,
            })
            return TokenResponse(
                access_token=token, tipo="client", nome=cu.nome,
                deve_trocar_senha=cu.deve_trocar_senha,
            )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Senha incorreta")

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuário não encontrado")


@router.post("/esqueci-senha")
async def esqueci_senha(body: EsqueciSenhaInput, db: AsyncSession = Depends(get_db)):
    """
    Gera senha provisória nova e envia por e-mail (mesmo formato usado no onboarding:
    PrimeiraPalavraDoNome.DDMMYY). Marca deve_trocar_senha=True — próximo login força
    troca antes de liberar o painel. Resposta é sempre genérica (não revela se o login existe).
    """
    resposta_generica = {
        "ok": True,
        "mensagem": "Se o login existir, uma nova senha foi enviada para o e-mail cadastrado.",
    }

    result = await db.execute(select(ClientUser).where(ClientUser.login == body.login))
    usuario = result.scalar_one_or_none()
    if not usuario or not usuario.ativo or not usuario.email:
        return resposta_generica

    primeira_palavra = usuario.nome.strip().split()[0]
    nova_senha = f"{primeira_palavra}.{datetime.now().strftime('%d%m%y')}"  # BRT, consistente com o resto do sistema
    usuario.senha_hash = pwd_ctx.hash(nova_senha)
    usuario.deve_trocar_senha = True
    await db.commit()

    try:
        from notificacao_email import send_email_async, render_template
        from notificacao_email.config import get_config
        cfg = get_config()
        if cfg.api_key or cfg.smtp_host:
            empresa = await db.get(Client, usuario.client_id)
            html = render_template(
                "movichat/senha_temporaria.html",
                nome=usuario.nome,
                login=usuario.login,
                empresa=empresa.nome if empresa else "",
                senha_temporaria=nova_senha,
                url_movichat="https://movichat.movisat.com.br",
            )
            await send_email_async(
                to=usuario.email,
                subject="Nova senha de acesso — MoviChat",
                html=html,
                tags=["esqueci-senha", "movichat"],
            )
        else:
            logger.warning("esqueci-senha: MAILER não configurado, senha gerada mas não enviada (login=%s)", body.login)
    except Exception as e:
        logger.warning("esqueci-senha: falha ao enviar e-mail para %s: %s", body.login, e)

    return resposta_generica
