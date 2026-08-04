"""Etapa 27 — Relatórios de gestão (sem IA): consultam vehicle_daily_summary."""
from datetime import date, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from database import get_db
from models.client import Client
from models.vehicle import Vehicle
from models.position import VehicleDailySummary
from routers.auth import get_current_client

router = APIRouter(prefix="/client/relatorios", tags=["relatorios"])


def _hoje() -> date:
    return date.today()


def _parse_datas(de: Optional[str], ate: Optional[str]):
    try:
        d_de  = date.fromisoformat(de)  if de  else _hoje() - timedelta(days=7)
        d_ate = date.fromisoformat(ate) if ate else _hoje()
    except ValueError:
        raise HTTPException(400, "Datas devem estar no formato YYYY-MM-DD")
    if d_de > d_ate:
        raise HTTPException(400, "Data inicial nao pode ser maior que a final")
    if (d_ate - d_de).days > 92:
        raise HTTPException(400, "Periodo maximo de 92 dias")
    return d_de, d_ate


async def _veiculos_cliente(client_id: int, db: AsyncSession, placa: Optional[str] = None):
    q = select(Vehicle).where(
        Vehicle.client_id == client_id,
        Vehicle.ativo == True,
        Vehicle.is_redundant == False,
    )
    if placa:
        q = q.where(Vehicle.placa.ilike(f"%{placa.upper()}%"))
    r = await db.execute(q)
    return {v.id: v for v in r.scalars().all()}


def _fmt_min(minutos: int) -> str:
    if not minutos:
        return "0min"
    h, m = divmod(minutos, 60)
    return f"{h}h{m:02d}min" if h else f"{m}min"


# ── 1. Ociosidade ─────────────────────────────────────────────────────────────

@router.get("/ociosidade")
async def relatorio_ociosidade(
    de:      Optional[str] = Query(None, description="YYYY-MM-DD"),
    ate:     Optional[str] = Query(None, description="YYYY-MM-DD"),
    placa:   Optional[str] = Query(None),
    formato: str           = Query("json", description="json | xlsx | pdf"),
    cliente: Client        = Depends(get_current_client),
    db: AsyncSession       = Depends(get_db),
):
    d_de, d_ate = _parse_datas(de, ate)
    veiculos = await _veiculos_cliente(cliente.id, db, placa)

    rows = await db.execute(
        select(
            VehicleDailySummary.vehicle_id,
            func.sum(VehicleDailySummary.tempo_ocioso_min).label("ocioso_total"),
            func.sum(VehicleDailySummary.tempo_movimento_min).label("mov_total"),
            func.sum(VehicleDailySummary.tempo_desligado_min).label("deslig_total"),
            func.count().label("dias"),
        )
        .where(
            VehicleDailySummary.vehicle_id.in_(veiculos.keys()),
            VehicleDailySummary.data >= d_de,
            VehicleDailySummary.data <= d_ate,
        )
        .group_by(VehicleDailySummary.vehicle_id)
        .order_by(func.sum(VehicleDailySummary.tempo_ocioso_min).desc())
    )

    dados = []
    for r in rows:
        v = veiculos.get(r.vehicle_id)
        if not v:
            continue
        total_min = (r.ocioso_total or 0) + (r.mov_total or 0) + (r.deslig_total or 0)
        pct = round((r.ocioso_total or 0) / total_min * 100, 1) if total_min else 0
        dados.append({
            "placa":          v.placa,
            "apelido":        v.apelido or v.placa,
            "ocioso_min":     r.ocioso_total or 0,
            "ocioso_fmt":     _fmt_min(r.ocioso_total or 0),
            "pct_ocioso":     pct,
            "movimento_fmt":  _fmt_min(r.mov_total or 0),
            "dias_com_dados": r.dias,
        })

    if formato in ("xlsx", "pdf"):
        colunas = ["Placa", "Apelido", "Tempo ocioso", "% Ocioso", "Tempo em mov.", "Dias"]
        linhas  = [[d["placa"], d["apelido"], d["ocioso_fmt"],
                    f"{d['pct_ocioso']}%", d["movimento_fmt"], d["dias_com_dados"]]
                   for d in dados]
        titulo = f"Ociosidade {d_de.strftime('%d/%m')} a {d_ate.strftime('%d/%m/%Y')} — {cliente.nome}"
        return _exportar(formato, titulo, colunas, linhas, "ociosidade")

    return {"periodo": {"de": str(d_de), "ate": str(d_ate)}, "dados": dados, "total": len(dados)}


# ── 2. Ranking KM ─────────────────────────────────────────────────────────────

@router.get("/ranking-km")
async def relatorio_ranking_km(
    de:      Optional[str] = Query(None),
    ate:     Optional[str] = Query(None),
    placa:   Optional[str] = Query(None),
    formato: str           = Query("json"),
    cliente: Client        = Depends(get_current_client),
    db: AsyncSession       = Depends(get_db),
):
    d_de, d_ate = _parse_datas(de, ate)
    veiculos = await _veiculos_cliente(cliente.id, db, placa)

    rows = await db.execute(
        select(
            VehicleDailySummary.vehicle_id,
            func.sum(VehicleDailySummary.km_rodados).label("km_total"),
            func.max(VehicleDailySummary.max_velocidade).label("vel_max"),
            func.count().label("dias"),
        )
        .where(
            VehicleDailySummary.vehicle_id.in_(veiculos.keys()),
            VehicleDailySummary.data >= d_de,
            VehicleDailySummary.data <= d_ate,
        )
        .group_by(VehicleDailySummary.vehicle_id)
        .order_by(func.sum(VehicleDailySummary.km_rodados).desc())
    )

    dados = []
    for r in rows:
        v = veiculos.get(r.vehicle_id)
        if not v:
            continue
        dias = r.dias or 1
        dados.append({
            "placa":      v.placa,
            "apelido":    v.apelido or v.placa,
            "km_total":   float(r.km_total or 0),
            "km_media":   round(float(r.km_total or 0) / dias, 1),
            "vel_max":    r.vel_max or 0,
            "dias":       dias,
        })

    if formato in ("xlsx", "pdf"):
        colunas = ["Placa", "Apelido", "KM total", "KM médio/dia", "Vel. máx (km/h)", "Dias"]
        linhas  = [[d["placa"], d["apelido"], d["km_total"],
                    d["km_media"], d["vel_max"], d["dias"]] for d in dados]
        titulo = f"Ranking KM {d_de.strftime('%d/%m')} a {d_ate.strftime('%d/%m/%Y')} — {cliente.nome}"
        return _exportar(formato, titulo, colunas, linhas, "ranking_km")

    return {"periodo": {"de": str(d_de), "ate": str(d_ate)}, "dados": dados, "total": len(dados)}


# ── 3. Excesso de velocidade ──────────────────────────────────────────────────

@router.get("/excesso-velocidade")
async def relatorio_excesso(
    de:      Optional[str] = Query(None),
    ate:     Optional[str] = Query(None),
    placa:   Optional[str] = Query(None),
    formato: str           = Query("json"),
    cliente: Client        = Depends(get_current_client),
    db: AsyncSession       = Depends(get_db),
):
    d_de, d_ate = _parse_datas(de, ate)
    veiculos = await _veiculos_cliente(cliente.id, db, placa)

    rows = await db.execute(
        select(
            VehicleDailySummary.vehicle_id,
            func.sum(VehicleDailySummary.qtd_excesso_vel).label("total_excessos"),
            func.max(VehicleDailySummary.max_velocidade).label("vel_max"),
        )
        .where(
            VehicleDailySummary.vehicle_id.in_(veiculos.keys()),
            VehicleDailySummary.data >= d_de,
            VehicleDailySummary.data <= d_ate,
            VehicleDailySummary.qtd_excesso_vel > 0,
        )
        .group_by(VehicleDailySummary.vehicle_id)
        .order_by(func.sum(VehicleDailySummary.qtd_excesso_vel).desc())
    )

    dados = [
        {
            "placa":      (v := veiculos.get(r.vehicle_id)) and v.placa,
            "apelido":    v.apelido or v.placa if v else None,
            "excessos":   r.total_excessos or 0,
            "vel_max":    r.vel_max or 0,
        }
        for r in rows
        if veiculos.get(r.vehicle_id)
    ]

    if formato in ("xlsx", "pdf"):
        colunas = ["Placa", "Apelido", "Qtd excessos", "Vel. máx (km/h)"]
        linhas  = [[d["placa"], d["apelido"], d["excessos"], d["vel_max"]] for d in dados]
        titulo = f"Excesso velocidade {d_de.strftime('%d/%m')} a {d_ate.strftime('%d/%m/%Y')} — {cliente.nome}"
        return _exportar(formato, titulo, colunas, linhas, "excesso_vel")

    return {"periodo": {"de": str(d_de), "ate": str(d_ate)}, "dados": dados, "total": len(dados)}


# ── 4. Veículos sem uso ───────────────────────────────────────────────────────

@router.get("/sem-uso")
async def relatorio_sem_uso(
    de:      Optional[str] = Query(None),
    ate:     Optional[str] = Query(None),
    formato: str           = Query("json"),
    cliente: Client        = Depends(get_current_client),
    db: AsyncSession       = Depends(get_db),
):
    d_de, d_ate = _parse_datas(de, ate)
    veiculos = await _veiculos_cliente(cliente.id, db)

    # Veículos que tiveram ALGUMA ignição no período
    ativos_result = await db.execute(
        select(VehicleDailySummary.vehicle_id).where(
            VehicleDailySummary.vehicle_id.in_(veiculos.keys()),
            VehicleDailySummary.data >= d_de,
            VehicleDailySummary.data <= d_ate,
            VehicleDailySummary.qtd_ignicao_ligada > 0,
        ).distinct()
    )
    ativos_ids = {r[0] for r in ativos_result}

    dados = [
        {
            "placa":   v.placa,
            "apelido": v.apelido or v.placa,
            "eqp_id":  v.eqp_id,
        }
        for vid, v in veiculos.items()
        if vid not in ativos_ids
    ]
    dados.sort(key=lambda x: x["placa"])

    if formato in ("xlsx", "pdf"):
        colunas = ["Placa", "Apelido", "EqpId"]
        linhas  = [[d["placa"], d["apelido"], d["eqp_id"]] for d in dados]
        titulo = f"Sem uso {d_de.strftime('%d/%m')} a {d_ate.strftime('%d/%m/%Y')} — {cliente.nome}"
        return _exportar(formato, titulo, colunas, linhas, "sem_uso")

    return {
        "periodo": {"de": str(d_de), "ate": str(d_ate)},
        "dados": dados,
        "total": len(dados),
        "total_frota": len(veiculos),
        "pct_sem_uso": round(len(dados) / len(veiculos) * 100, 1) if veiculos else 0,
    }


# ── 5. Resumo da frota no dia ─────────────────────────────────────────────────

@router.get("/resumo-frota")
async def resumo_frota(
    data:    Optional[str] = Query(None, description="YYYY-MM-DD (padrão: hoje)"),
    formato: str           = Query("json"),
    cliente: Client        = Depends(get_current_client),
    db: AsyncSession       = Depends(get_db),
):
    try:
        dia = date.fromisoformat(data) if data else _hoje()
    except ValueError:
        raise HTTPException(400, "Data deve estar no formato YYYY-MM-DD")

    veiculos = await _veiculos_cliente(cliente.id, db)

    rows = await db.execute(
        select(VehicleDailySummary).where(
            VehicleDailySummary.vehicle_id.in_(veiculos.keys()),
            VehicleDailySummary.data == dia,
        )
    )
    summaries = rows.scalars().all()

    km_total    = sum(float(s.km_rodados or 0) for s in summaries)
    oci_total   = sum(s.tempo_ocioso_min or 0   for s in summaries)
    mov_total   = sum(s.tempo_movimento_min or 0 for s in summaries)
    excessos    = sum(s.qtd_excesso_vel or 0     for s in summaries)
    com_dados   = len(summaries)
    sem_dados   = len(veiculos) - com_dados

    por_veiculo = sorted(
        [
            {
                "placa":         (v := veiculos[s.vehicle_id]).placa,
                "apelido":       v.apelido or v.placa,
                "km":            float(s.km_rodados or 0),
                "ocioso_fmt":    _fmt_min(s.tempo_ocioso_min or 0),
                "movimento_fmt": _fmt_min(s.tempo_movimento_min or 0),
                "excessos":      s.qtd_excesso_vel or 0,
                "primeira_ign":  str(s.primeira_ignicao) if s.primeira_ignicao else None,
            }
            for s in summaries
        ],
        key=lambda x: x["km"],
        reverse=True,
    )

    if formato in ("xlsx", "pdf"):
        colunas = ["Placa", "Apelido", "KM", "Ocioso", "Em mov.", "Excessos", "1ª Ignição"]
        linhas  = [[d["placa"], d["apelido"], d["km"], d["ocioso_fmt"],
                    d["movimento_fmt"], d["excessos"], d["primeira_ign"] or "-"]
                   for d in por_veiculo]
        titulo = f"Resumo frota {dia.strftime('%d/%m/%Y')} — {cliente.nome}"
        return _exportar(formato, titulo, colunas, linhas, f"resumo_{dia}")

    return {
        "data": str(dia),
        "empresa": cliente.nome,
        "totais": {
            "veiculos_frota":    len(veiculos),
            "com_dados":         com_dados,
            "sem_dados":         sem_dados,
            "km_total":          round(km_total, 1),
            "ocioso_total_fmt":  _fmt_min(oci_total),
            "movimento_total_fmt": _fmt_min(mov_total),
            "excessos_velocidade": excessos,
        },
        "por_veiculo": por_veiculo,
    }


# ── Export helper ─────────────────────────────────────────────────────────────

def _exportar(formato: str, titulo: str, colunas: list, linhas: list, nome_arquivo: str):
    from services.export_service import exportar_xlsx, exportar_pdf
    if formato == "pdf":
        buf = exportar_pdf(titulo, colunas, linhas)
        return StreamingResponse(buf, media_type="application/pdf",
            headers={"Content-Disposition": f"attachment; filename={nome_arquivo}.pdf"})
    buf = exportar_xlsx(titulo, colunas, linhas)
    return StreamingResponse(buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={nome_arquivo}.xlsx"})
