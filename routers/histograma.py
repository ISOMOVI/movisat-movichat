"""Etapa 22 — Histograma do dia por placa."""
from datetime import datetime, date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from database import get_db
from models.vehicle import Vehicle, VehicleCurrentStatus
from models.position import Position, VehicleDailySummary
from models.client import Client
from routers.auth import get_current_client

router = APIRouter(prefix="/client", tags=["histograma"])


@router.get("/histograma")
async def histograma(
    placa: str = Query(...),
    data: str  = Query(default=""),
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    placa = placa.upper().strip()
    try:
        dia = date.fromisoformat(data) if data else date.today()
    except ValueError:
        dia = date.today()

    # Verifica se a placa pertence ao cliente
    result = await db.execute(
        select(Vehicle).where(Vehicle.client_id == cliente.id, Vehicle.placa == placa)
    )
    veiculo = result.scalar_one_or_none()
    if not veiculo:
        return {
            "disponivel": False,
            "mensagem": f"Placa {placa} não encontrada na sua frota. Verifique e tente novamente.",
        }

    # coletado_em é BRT naive (WESO envia BRT) — janela direta sem offset
    horas = []
    dia_inicio = datetime.combine(dia, datetime.min.time())
    dia_fim    = datetime.combine(dia + timedelta(days=1), datetime.min.time())

    posicoes_result = await db.execute(
        select(Position)
        .where(Position.vehicle_id == veiculo.id,
               Position.coletado_em >= dia_inicio,
               Position.coletado_em < dia_fim)
        .order_by(Position.coletado_em)
    )
    posicoes = posicoes_result.scalars().all()

    for h in range(24):
        h_ini = dia_inicio + timedelta(hours=h)
        h_fim = h_ini + timedelta(hours=1)
        ps = [p for p in posicoes if h_ini <= p.coletado_em < h_fim]
        if not ps:
            horas.append({"hora": h, "estado": "sem_dados", "eventos": []})
            continue

        em_mov = sum(1 for p in ps if p.velocidade and p.velocidade > 0)
        motor_on = sum(1 for p in ps if p.ignicao)
        if em_mov > len(ps) * 0.4:
            estado = "movimento"
        elif motor_on > len(ps) * 0.4:
            estado = "parado_motor"
        else:
            estado = "desligado"

        eventos = []
        for p in ps:
            if p.tipo_evento in ("Ignição Ligada", "Ignição Desligada"):
                eventos.append({"hora": p.coletado_em.strftime("%H:%M"), "tipo": p.tipo_evento})
            elif p.velocidade and p.velocidade > 80:
                eventos.append({"hora": p.coletado_em.strftime("%H:%M"),
                                 "tipo": f"Velocidade {p.velocidade}km/h"})

        horas.append({"hora": h, "estado": estado, "eventos": eventos[:3]})

    # Resumo do dia via summary ou calculado
    summary_result = await db.execute(
        select(VehicleDailySummary).where(
            VehicleDailySummary.vehicle_id == veiculo.id,
            VehicleDailySummary.data == dia,
        )
    )
    summary = summary_result.scalar_one_or_none()

    resumo = {}
    if summary:
        resumo = {
            "km_rodados": float(summary.km_rodados or 0),
            "max_velocidade": summary.max_velocidade or 0,
            "qtd_ignicao": summary.qtd_ignicao_ligada or 0,
            "excessos": summary.qtd_excesso_vel or 0,
            "primeira_ignicao": str(summary.primeira_ignicao) if summary.primeira_ignicao else None,
        }
    elif posicoes:
        max_vel = max((p.velocidade or 0) for p in posicoes)
        resumo = {
            "km_rodados": 0,
            "max_velocidade": max_vel,
            "qtd_ignicao": sum(1 for p in posicoes if p.tipo_evento == "Ignição Ligada"),
            "excessos": sum(1 for p in posicoes if (p.velocidade or 0) > 80),
            "primeira_ignicao": None,
        }

    if not posicoes and dia != date.today():
        return {
            "disponivel": False,
            "mensagem": f"Sem dados históricos para {placa} em {dia.strftime('%d/%m/%Y')}. O histórico é gerado automaticamente a partir das 01:00.",
        }

    # Para hoje, se sem posições mas tem status atual
    if not posicoes and dia == date.today():
        status = await db.get(VehicleCurrentStatus, veiculo.id)
        if not status:
            return {"disponivel": False, "mensagem": f"Ainda sem dados para {placa} hoje."}
        hora_atual = datetime.now().hour
        for i, h in enumerate(horas):
            if h["hora"] == hora_atual:
                horas[i]["estado"] = ("movimento" if status.velocidade and status.velocidade > 0
                                      else ("parado_motor" if status.ignicao else "desligado"))

    # Grid de registros para o modal de posições (coletado_em já é BRT)
    registros = [
        {
            "hora":        p.coletado_em.strftime("%H:%M"),
            "tipo_evento": p.tipo_evento or "",
            "velocidade":  p.velocidade or 0,
            "ignicao":     bool(p.ignicao),
            "endereco":    p.endereco or "",
            "motorista":   p.motorista or "",
        }
        for p in posicoes
    ]

    return {
        "disponivel": True,
        "placa": placa,
        "apelido": veiculo.apelido or placa,
        "data": dia.strftime("%d/%m/%Y"),
        "horas": horas,
        "resumo": resumo,
        "registros": registros,
    }
