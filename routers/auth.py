import hmac
import logging
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials, HTTPAuthorizationCredentials
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import func, select
from pydantic import BaseModel
from jose import jwt, JWTError
from passlib.context import CryptContext

import ratelimit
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
async def login(body: LoginInput, request: Request, db: AsyncSession = Depends(get_db)):
    """🚨 Duas correções em 2026-08-05, de uma auditoria dos quatro painéis.

    1. LIMITE DE TENTATIVAS. Não havia nenhum: força bruta ilimitada numa
       rota pública. Roda ANTES do bcrypt, senão a própria verificação vira o
       custo do ataque e sai de graça para o atacante.

    2. MENSAGEM ÚNICA. A rota respondia "Senha incorreta" para conta que
       existe e "Usuário não encontrado" para conta que não existe -- ou
       seja, entregava a lista de logins válidos a quem perguntasse. O mesmo
       valia para "desativado" e "empresa inativa". Agora toda falha de
       autenticação sai igual; o motivo real vai para o log, não para a tela.
    """
    # 🚨 CORRIGIDO EM 07/08. As três buscas abaixo comparavam o login EXATO.
    # Digitar `Xomv` em vez de `xomv` devolvia 401 SEM NEM CHEGAR NO BCRYPT, e
    # a mensagem única -- que existe por um bom motivo -- tornava impossível
    # desconfiar. Depois de 5 tentativas, 5 minutos de bloqueio, com cliente do
    # outro lado e ninguém para diagnosticar.
    #
    # Aconteceu de verdade no FPSL em 07/08, com o dono do sistema. O que
    # atrasou o diagnóstico: o `ratelimit.chave_de` já usava `casefold`, então
    # o LOG registrava o login em minúsculo mesmo quando o digitado era outro
    # -- e a evidência apontava para o lado errado.
    #
    # Login é identificador de pessoa, não segredo: quem protege é a senha.
    # Os 4 painéis agora concordam nisto.
    login_procurado = (body.login or "").strip()

    chave = ratelimit.chave_de(ratelimit.ip_do_cliente(request), login_procurado)

    resta = ratelimit.bloqueado_por(chave)
    if resta:
        logger.warning("login bloqueado por tentativas: %s (%ss restantes)", chave, resta)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Muitas tentativas. Tente de novo em {resta // 60 + 1} min.",
        )

    def recusar(motivo: str):
        """Falha de autenticação: mesma resposta, sempre. O motivo fica no log."""
        ratelimit.registrar_falha(chave)
        logger.info("login recusado (%s): login=%r", motivo, body.login)
        return HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login ou senha inválidos.",
        )

    # Tenta login admin
    result_adm = await db.execute(
        select(AdminUser).where(func.lower(AdminUser.login) == login_procurado.lower()))
    admin_user = result_adm.scalar_one_or_none()
    if admin_user:
        if not admin_user.ativo:
            raise recusar("admin desativado")
        if pwd_ctx.verify(body.senha, admin_user.senha_hash):
            ratelimit.registrar_sucesso(chave)
            token = criar_token({"tipo": "admin", "login": admin_user.login, "admin_id": admin_user.id})
            return TokenResponse(access_token=token, tipo="admin", nome=admin_user.nome)
        raise recusar("senha de admin")

    if login_procurado.casefold() == (settings.admin_login or "").casefold():
        if hmac.compare_digest(body.senha, settings.admin_senha):
            ratelimit.registrar_sucesso(chave)
            token = criar_token({"tipo": "admin", "login": body.login})
            return TokenResponse(access_token=token, tipo="admin", nome="Administrador")
        raise recusar("senha do admin do .env")

    # Tenta login como usuário de empresa (client_users)
    result_cu = await db.execute(
        select(ClientUser).where(func.lower(ClientUser.login) == login_procurado.lower()))
    cu = result_cu.scalar_one_or_none()
    if cu:
        if not cu.ativo:
            raise recusar("usuario de empresa desativado")
        if pwd_ctx.verify(body.senha, cu.senha_hash):
            empresa = await db.get(Client, cu.client_id)
            if not empresa or not empresa.ativo:
                raise recusar("empresa inativa")
            ratelimit.registrar_sucesso(chave)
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
        raise recusar("senha de usuario de empresa")

    # 🚨 Mesma resposta de todas as outras falhas. Antes esta linha dizia
    # "Usuário não encontrado", o que transformava a rota num verificador de
    # logins válidos para qualquer um.
    raise recusar("login inexistente")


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
