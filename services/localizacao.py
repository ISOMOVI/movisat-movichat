"""
Fonte ÚNICA de "onde o veículo está" e "até quando o histórico é confiável".

Criado 2026-07-29. Motivo: existiam dois caminhos de leitura de endereço e
eles divergiam na cara do cliente.

  - `routers/acoes.py` já caía em `positions` quando o status vinha vazio,
    então o painel mostrava o endereço certo;
  - `services/context_builder.py` fazia `status_row.endereco or "desconhecido"`
    e não caía em lugar nenhum, então a IA dizia "desconhecido" para 100%
    da frota, de todos os clientes.

`vehicle_current_status.endereco` é gravado a partir do campo `end` do
UltimaPosicao da WESO, que vem SEMPRE vazio — a coluna está em branco em
200 de 200 veículos. A coluna não é removida (regra do usuário, 27/07:
"nunca destruir registro que já foi usado"), mas ninguém deve lê-la
direto: usa-se este módulo.

O horário volta junto de propósito. Endereço vindo do histórico pode ser
de horas atrás; apresentá-lo como "posição atual" sem a hora troca um erro
por outro.
"""
import logging
from datetime import date, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.position import Position
from models.vehicle import Vehicle

logger = logging.getLogger(__name__)

# Fração da frota que precisa ter posição de hoje para o dia ser
# considerado carregado. O histórico detalhado entra em 2 janelas (03h e
# 15h); fora delas só o canário grava, e ele sonda UM veículo. Sem este
# corte, 1 veículo de 112 faria o dia parecer disponível.
_FRACAO_DIA_CARREGADO = 0.5


async def ultimo_endereco_conhecido(
    db: AsyncSession, vehicle_ids: list[int]
) -> dict[int, tuple[str, datetime]]:
    """{vehicle_id: (endereco, coletado_em)} do ping mais recente COM endereço.

    Só consulta os ids pedidos. Devolve dict vazio se a lista vier vazia.
    """
    if not vehicle_ids:
        return {}
    sub = (
        select(Position.vehicle_id, func.max(Position.coletado_em).label("max_dt"))
        .where(
            Position.vehicle_id.in_(vehicle_ids),
            Position.endereco.isnot(None),
            Position.endereco != "",
        )
        .group_by(Position.vehicle_id)
        .subquery()
    )
    res = await db.execute(
        select(Position.vehicle_id, Position.endereco, Position.coletado_em).join(
            sub,
            (Position.vehicle_id == sub.c.vehicle_id)
            & (Position.coletado_em == sub.c.max_dt),
        )
    )
    return {r.vehicle_id: (r.endereco, r.coletado_em) for r in res.all()}


async def ultima_bateria_conhecida(
    db: AsyncSession, vehicle_ids: list[int]
) -> dict[int, tuple[float, datetime]]:
    """{vehicle_id: (bateria, coletado_em)} da última leitura MAIOR QUE ZERO.

    Mesmo defeito do endereço, achado na validação de 2026-07-29:
    `vehicle_current_status.bateria` está em 0.00 para 112 de 112 veículos da
    XOMV, porque o sync grava `v.get("bateria")` do UltimaPosicao
    (sync_service.py:139) e a WESO não devolve esse campo ali — no histórico o
    campo se chama `bat` (sync_service.py:423) e vem preenchido: 215.143
    leituras positivas em 7 dias, até 58,92V.
    Zero aqui NÃO é bateria descarregada, é ausência de leitura — e o prompt
    apresentava a bateria do bloco VEÍCULOS como confiável, então a IA
    respondia "todos com 0V, recomendo verificar" para a frota inteira.
    """
    if not vehicle_ids:
        return {}
    sub = (
        select(Position.vehicle_id, func.max(Position.coletado_em).label("max_dt"))
        .where(
            Position.vehicle_id.in_(vehicle_ids),
            Position.bateria.isnot(None),
            Position.bateria > 0,
        )
        .group_by(Position.vehicle_id)
        .subquery()
    )
    res = await db.execute(
        select(Position.vehicle_id, Position.bateria, Position.coletado_em).join(
            sub,
            (Position.vehicle_id == sub.c.vehicle_id)
            & (Position.coletado_em == sub.c.max_dt),
        )
    )
    return {r.vehicle_id: (float(r.bateria), r.coletado_em) for r in res.all()}


async def calcular_frescor(db: AsyncSession, client_id: int) -> dict:
    """Até quando o histórico detalhado está completo para este cliente.

    Medido, não deduzido do relógio: se a janela das 15h falhar, o frescor
    acompanha sozinho em vez de mentir que o dia está carregado.

    Retorna:
      completo_ate    date  — último dia com a frota coberta
      hoje_carregado  bool
      hoje_ate        datetime | None — até que hora o dia de hoje tem dado
      veiculos_hoje / veiculos_total
    """
    hoje = date.today()
    total = await db.scalar(
        select(func.count(Vehicle.id)).where(
            Vehicle.client_id == client_id, Vehicle.ativo.is_(True)
        )
    ) or 0

    com_hoje = await db.scalar(
        select(func.count(func.distinct(Position.vehicle_id)))
        .select_from(Position)
        .join(Vehicle, Vehicle.id == Position.vehicle_id)
        .where(Vehicle.client_id == client_id, Position.coletado_em >= hoje)
    ) or 0

    hoje_carregado = bool(total) and (com_hoje / total) >= _FRACAO_DIA_CARREGADO

    hoje_ate = None
    if hoje_carregado:
        hoje_ate = await db.scalar(
            select(func.max(Position.coletado_em))
            .select_from(Position)
            .join(Vehicle, Vehicle.id == Position.vehicle_id)
            .where(Vehicle.client_id == client_id, Position.coletado_em >= hoje)
        )

    return {
        "completo_ate": hoje if hoje_carregado else hoje - timedelta(days=1),
        "hoje_carregado": hoje_carregado,
        "hoje_ate": hoje_ate,
        "veiculos_hoje": com_hoje,
        "veiculos_total": total,
    }


def _fmt(valor, formato: str) -> str:
    """O contexto trafega por JSON (fleet_context_cache), entao datas chegam
    como STRING ja formatada quando vem do cache e como date/datetime quando
    vem do build direto. Aceitar so um dos dois derrubou o chat com 503 em
    2026-07-29 — os dois caminhos existem e ambos sao legitimos."""
    if valor is None:
        return ""
    if isinstance(valor, str):
        return valor
    try:
        return valor.strftime(formato)
    except AttributeError:
        return str(valor)


def frescor_para_prompt(frescor: dict) -> str:
    """Linha injetada no system prompt. Fala de PERIODO, nunca de rotina
    interna — o cliente nao deve ouvir sobre janelas de sincronizacao."""
    if not frescor:
        return ""
    completo = _fmt(frescor.get("completo_ate"), "%d/%m/%Y")
    if not completo:
        return ""
    hoje_ate = _fmt(frescor.get("hoje_ate"), "%H:%M")
    if frescor.get("hoje_carregado") and hoje_ate:
        return (
            f"COBERTURA DO HISTÓRICO: completo até hoje ({completo}), "
            f"com registros até {hoje_ate}."
        )
    return (
        f"COBERTURA DO HISTÓRICO: o histórico detalhado de trajetos está "
        f"completo até {completo} (ontem). O dia de hoje ainda não está "
        f"consolidado — para hoje você tem a POSIÇÃO ATUAL de cada veículo, "
        f"atualizada em minutos, mas não o trajeto completo."
    )
