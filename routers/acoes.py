"""Etapa 17 — Ações rápidas sem IA: consultam o banco diretamente."""
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func

def _brt(dt, fmt: str):
    return dt.strftime(fmt) if dt else None

from database import get_db
from models.vehicle import Vehicle, VehicleCurrentStatus
from models.motorista import Motorista
from models.position import Position, VehicleDailySummary
from models.client import Client
from routers.auth import get_current_client

router = APIRouter(prefix="/client/acoes", tags=["acoes"])


def _fmt_status(s: VehicleCurrentStatus | None) -> dict:
    if not s:
        return {"status": "sem dados", "velocidade": None, "local": None,
                "ignicao": None, "motorista": None, "bateria": None, "atualizado_em": None}
    if s.ignicao and s.velocidade and s.velocidade > 0:
        estado = "em movimento"
    elif s.ignicao:
        estado = "parado c/ motor ligado"
    else:
        estado = "desligado"

    parado_min = None
    if s.parado_desde:
        parado_min = int((datetime.now() - s.parado_desde).total_seconds() / 60)

    return {
        "status": estado,
        "velocidade": s.velocidade,
        "local": s.endereco,
        "ignicao": s.ignicao,
        "motorista": s.motorista,
        "bateria": float(s.bateria) if s.bateria else None,
        "parado_min": parado_min,
        "atualizado_em": _brt(s.atualizado_em, "%H:%M"),
    }


async def _veiculos_com_status(client_id: int, db: AsyncSession) -> list[dict]:
    result = await db.execute(
        select(Vehicle).where(Vehicle.client_id == client_id, Vehicle.ativo == True, Vehicle.is_redundant == False)
        .order_by(Vehicle.placa)
    )
    veiculos = result.scalars().all()
    if not veiculos:
        return []

    vehicle_ids = [v.id for v in veiculos]

    # Batch 1: todos os status em 1 query (era N queries)
    st_result = await db.execute(
        select(VehicleCurrentStatus).where(VehicleCurrentStatus.vehicle_id.in_(vehicle_ids))
    )
    status_map = {s.vehicle_id: s for s in st_result.scalars().all()}

    # Batch 2: último endereço conhecido apenas para veículos sem endereço no status
    ids_sem_endereco = [
        v.id for v in veiculos
        if not (status_map.get(v.id) and status_map[v.id].endereco)
    ]
    endereco_map: dict[int, str] = {}
    if ids_sem_endereco:
        # Subquery: max(coletado_em) por vehicle_id com endereço preenchido
        sub = (
            select(Position.vehicle_id, func.max(Position.coletado_em).label("max_dt"))
            .where(
                Position.vehicle_id.in_(ids_sem_endereco),
                Position.endereco.isnot(None),
                Position.endereco != "",
            )
            .group_by(Position.vehicle_id)
            .subquery()
        )
        end_result = await db.execute(
            select(Position.vehicle_id, Position.endereco)
            .join(sub, (Position.vehicle_id == sub.c.vehicle_id) & (Position.coletado_em == sub.c.max_dt))
        )
        endereco_map = {row.vehicle_id: row.endereco for row in end_result.all()}

    out = []
    for v in veiculos:
        s = status_map.get(v.id)
        row = {"placa": v.placa, "apelido": v.apelido or v.placa, **_fmt_status(s)}
        if not row["local"]:
            row["local"] = endereco_map.get(v.id)
        out.append(row)
    return out


@router.get("/placas")
async def listar_placas(
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    return await _veiculos_com_status(cliente.id, db)


@router.get("/ultima-posicao")
async def ultima_posicao(
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    return await _veiculos_com_status(cliente.id, db)


@router.get("/em-movimento")
async def em_movimento(
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    todos = await _veiculos_com_status(cliente.id, db)
    return [v for v in todos if v["status"] == "em movimento"]


@router.get("/parados")
async def parados_mais_de_1h(
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    todos = await _veiculos_com_status(cliente.id, db)
    return [v for v in todos
            if v["status"] in ("parado c/ motor ligado", "desligado")
            and v.get("parado_min") and v["parado_min"] >= 60]


@router.get("/excesso-velocidade")
async def excesso_velocidade(
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    from datetime import date
    hoje = date.today()
    result = await db.execute(
        select(Vehicle).where(Vehicle.client_id == cliente.id, Vehicle.ativo == True, Vehicle.is_redundant == False)
        .order_by(Vehicle.placa)
    )
    veiculos = result.scalars().all()
    out = []
    for v in veiculos:
        s = await db.execute(
            select(VehicleDailySummary).where(
                VehicleDailySummary.vehicle_id == v.id,
                VehicleDailySummary.data == hoje,
                VehicleDailySummary.qtd_excesso_vel > 0,
            )
        )
        summary = s.scalar_one_or_none()
        if summary:
            out.append({
                "placa": v.placa, "apelido": v.apelido or v.placa,
                "excessos": summary.qtd_excesso_vel,
                "max_velocidade": summary.max_velocidade,
            })
    return out


@router.get("/bateria-baixa")
async def bateria_baixa(
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    todos = await _veiculos_com_status(cliente.id, db)
    return [v for v in todos if v.get("bateria") is not None and v["bateria"] < 12.0]

@router.get("/motoristas")
async def listar_motoristas(
    cliente: Client = Depends(get_current_client),
    db: AsyncSession = Depends(get_db),
):
    """Lista motoristas detectados nos dados WESO do cliente (auto-registro)."""
    result = await db.execute(
        select(Motorista)
        .where(Motorista.client_id == cliente.id, Motorista.ativo == True)
        .order_by(Motorista.nome)
    )
    motoristas = result.scalars().all()
    return [
        {
            "id": m.id,
            "nome": m.nome,
            "id_externo": m.id_externo,
            "rfid_pendente": m.nome.startswith("ID ") and m.id_externo is not None,
            "ultima_vez_visto": _brt(m.ultima_vez_visto, "%d/%m %H:%M"),
        }
        for m in motoristas
    ]
