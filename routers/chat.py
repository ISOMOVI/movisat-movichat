import logging
import re
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional

logger = logging.getLogger(__name__)

from datetime import datetime, timedelta
from database import get_db
from models.chat import ChatSession
from models.client import Client
from models.client_user import ClientUser
from models.live_query import FleetLiveQuery
from services.context_builder import get_context_from_cache, build_fleet_context
from services.llm import get_gateway, classificar_tema
from services.sync_service import sync_ultima_posicao_cliente
from routers.auth import get_current_client

LIVE_KEYWORDS = ["agora", "atual", "momento", "onde estão", "em movimento", "localização", "onde está", "posição atual"]
LIVE_COOLDOWN_HOURS = 1


def _e_consulta_ao_vivo(pergunta: str) -> bool:
    p = pergunta.lower()
    return any(k in p for k in LIVE_KEYWORDS)

router = APIRouter(prefix="/chat", tags=["chat"])


class MensagemInput(BaseModel):
    pergunta: str


class ResumoEmailInput(BaseModel):
    email: Optional[str] = None


@router.post("/mensagem")
async def enviar_mensagem(
    body: MensagemInput,
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    pergunta = body.pergunta.strip()
    if not pergunta:
        raise HTTPException(status_code=400, detail="Mensagem vazia.")
    if len(pergunta) > 500:
        raise HTTPException(status_code=400, detail="Mensagem muito longa (max 500 caracteres).")
    _REJEITAR = re.compile(
        r'<[a-z]|javascript:|on\w+=|SELECT.{0,20}FROM|DROP\s+TABLE|INSERT\s+INTO|<script',
        re.IGNORECASE
    )
    if _REJEITAR.search(pergunta):
        raise HTTPException(status_code=400, detail="Somente mensagens de texto sao permitidas.")
    body.pergunta = pergunta

    ao_vivo = False
    dados_de = None

    if _e_consulta_ao_vivo(body.pergunta) and cliente.weso_key:
        lq = await db.get(FleetLiveQuery, cliente.id)
        agora = datetime.now()
        pode_consultar = (
            lq is None or
            lq.ultima_consulta is None or
            (agora - lq.ultima_consulta) >= timedelta(hours=LIVE_COOLDOWN_HOURS)
        )
        if pode_consultar:
            try:
                await sync_ultima_posicao_cliente(cliente.id, cliente.weso_key, cliente.nome)
                ao_vivo = True
                if not lq:
                    lq = FleetLiveQuery(client_id=cliente.id, ultima_consulta=agora, total_consultas=1)
                    db.add(lq)
                else:
                    lq.ultima_consulta = agora
                    lq.total_consultas = (lq.total_consultas or 0) + 1
                await db.commit()
            except Exception as e:
                logger.warning(f"Sync ao vivo falhou para {cliente.nome}: {type(e).__name__}: {e}")
        else:
            proxima = lq.ultima_consulta + timedelta(hours=LIVE_COOLDOWN_HOURS)
            minutos = max(0, int((proxima - agora).total_seconds() / 60))
            dados_de = lq.ultima_consulta.strftime("%H:%M") if lq and lq.ultima_consulta else None

    contexto = await get_context_from_cache(cliente.id, db)
    if not contexto:
        raise HTTPException(status_code=503, detail="Dados da frota ainda não disponíveis. Aguarde a próxima sincronização.")
    # Sobrescreve configurações com valores frescos do cliente (cache pode estar obsoleto)
    contexto["plano_llm"]     = cliente.plano_llm if cliente.plano_llm is not None else 2
    contexto["prompt_perfil"] = cliente.prompt_perfil or ""

    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.client_id == cliente.id)
        .order_by(ChatSession.criado_em.desc())
        .limit(6)
    )
    historico = [
        {"pergunta": s.pergunta, "resposta": s.resposta}
        for s in reversed(result.scalars().all())
        if s.resposta
    ]

    try:
        resposta, tokens, provider, funcao_usada = await get_gateway().chat_completion(
            contexto, body.pergunta, historico, db, cliente.id
        )
    except Exception as e:
        msg = str(e)
        if "Insufficient Balance" in msg or "insufficient_quota" in msg:
            raise HTTPException(status_code=402, detail="Serviço de IA temporariamente indisponível. Entre em contato com o suporte.")
        if "429" in msg or "rate_limit" in msg or "rate limit" in msg.lower():
            raise HTTPException(status_code=429, detail="Limite de requisições atingido. Tente novamente em alguns segundos.")
        if "413" in msg or "context_length" in msg or "too long" in msg.lower():
            raise HTTPException(status_code=400, detail="Pergunta ou histórico muito longo. Tente uma pergunta mais curta.")
        logger.error("Erro LLM: %s", msg)
        raise HTTPException(status_code=503, detail="Serviço de IA temporariamente indisponível.")

    tema = classificar_tema(body.pergunta)
    sessao = ChatSession(
        client_id=cliente.id,
        pergunta=body.pergunta,
        resposta=resposta,
        tokens_usados=tokens,
        tema=tema,
        provider_usado=provider,
        funcao_usada=funcao_usada,
    )
    db.add(sessao)
    await db.commit()

    return {"resposta": resposta, "tokens": tokens, "tema": tema, "provider": provider, "ao_vivo": ao_vivo, "dados_de": dados_de}


@router.get("/historico")
async def historico(
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.client_id == cliente.id)
        .order_by(ChatSession.criado_em.desc())
        .limit(20)
    )
    sessoes = result.scalars().all()
    return [
        {
            "id": s.id,
            "pergunta": s.pergunta,
            "resposta": s.resposta,
            "tema": s.tema,
            "provider_usado": s.provider_usado,
            "criado_em": s.criado_em.isoformat() if s.criado_em else None,
        }
        for s in reversed(sessoes)
    ]


@router.post("/resumo-email")
async def enviar_resumo_email(
    body: ResumoEmailInput = Body(default_factory=ResumoEmailInput),
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    contexto = await get_context_from_cache(cliente.id, db)
    if not contexto:
        raise HTTPException(status_code=503, detail="Dados da frota não disponíveis.")

    pergunta = (
        "Gere um resumo executivo da situação atual da frota. "
        "Destaque: veículos em movimento, parados há mais tempo, ociosidade, "
        "e qualquer ponto de atenção. Use tópicos e seja direto."
    )
    try:
        resposta, tokens, provider, _ = await get_gateway().chat_completion(contexto, pergunta, [])
    except Exception as e:
        logger.error("Erro LLM no resumo-email: %s", e)
        raise HTTPException(status_code=503, detail="Serviço de IA indisponível.")

    # Determinar destinatário
    destino = body.email
    if not destino:
        owner_result = await db.execute(
            select(ClientUser).where(
                ClientUser.client_id == cliente.id,
                ClientUser.is_owner == True,
                ClientUser.ativo == True,
            ).limit(1)
        )
        owner = owner_result.scalar_one_or_none()
        if owner:
            destino = owner.email

    enviado = False
    motivo = None

    if destino:
        try:
            from notificacao_email import send_email_async
            from notificacao_email.config import get_config
            cfg = get_config()
            if not cfg.api_key and not cfg.smtp_host:
                motivo = "Envio de e-mail não configurado no servidor."
            else:
                html_body = (
                    "<div style='font-family:sans-serif;max-width:600px;padding:24px'>"
                    f"<h2 style='color:#1e293b'>Resumo da Frota — {contexto.get('data_referencia', '')}</h2>"
                    f"<p style='color:#334155;line-height:1.6'>{resposta.replace(chr(10), '<br>')}</p>"
                    "<hr style='margin-top:32px;border-color:#e2e8f0'>"
                    "<p style='color:#94a3b8;font-size:12px'>Gerado pelo MoviChat · movisat.com.br</p>"
                    "</div>"
                )
                enviado = await send_email_async(
                    to=destino,
                    subject=f"Resumo MoviChat — {cliente.nome} — {contexto.get('data_referencia', '')}",
                    html=html_body,
                    tags=["resumo", "movichat"],
                )
                if not enviado:
                    motivo = "Falha no envio. Verifique as configurações do servidor."
        except ImportError:
            motivo = "Módulo de e-mail não instalado no servidor."
        except Exception as e:
            motivo = f"Erro inesperado: {type(e).__name__}"
            logger.warning("Falha no envio de resumo por e-mail para %s: %s", cliente.nome, e)
    else:
        motivo = "Nenhum e-mail cadastrado para o responsável desta conta."

    return {
        "resumo": resposta,
        "enviado": enviado,
        "destino": destino if enviado else None,
        "motivo": motivo if not enviado else None,
        "provider": provider,
        "tokens": tokens,
    }
