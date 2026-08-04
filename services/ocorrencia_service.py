"""Etapa 30 — detecção e persistência de ocorrências a partir de eventos WESO."""
import logging
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text

from models.ocorrencia import Ocorrencia
from models.vehicle import Vehicle

log = logging.getLogger("ocorrencias")

# ── Mapeamento de eventos → tipo / severidade ─────────────────────────────────

EVENTOS_MAP = {
    207: ("conducao_agressiva", "Aceleração Brusca",  "aviso"  ),
    206: ("conducao_agressiva", "Frenagem Brusca",    "aviso"  ),
    208: ("conducao_agressiva", "Curva Brusca",       "aviso"  ),
    94:  ("conducao_agressiva", "Movimento Impróprio","critico" ),
    352: ("emergencia",         "Emergência",          "critico" ),
    423: ("rastreador",         "Deep Sleep",          "aviso"  ),
    41:  ("motorista",          "Driver ID Login",     "info"   ),
    42:  ("motorista",          "Driver ID Logout",    "info"   ),
}

STATUS_BLOQUEIO = 15527


async def detectar_ocorrencias_posicao(
    db: AsyncSession,
    client_id: int,
    vehicle_id: int,
    placa: str,
    id_evento: int,
    status_ids: list,
    coletado_em: datetime,
    velocidade: int = None,
    endereco: str = None,
    motorista: str = None,
    mot_id: int = None,
    lat=None,
    lng=None,
):
    """Checa se a posição gera ocorrência. Evita duplicatas por (vehicle_id, id_evento, ocorreu_em)."""
    ocorrencias = []

    # Evento mapeado
    if id_evento in EVENTOS_MAP:
        tipo, subtipo, severidade = EVENTOS_MAP[id_evento]
        dup = await db.execute(
            select(Ocorrencia).where(
                Ocorrencia.vehicle_id == vehicle_id,
                Ocorrencia.id_evento  == id_evento,
                Ocorrencia.ocorreu_em == coletado_em,
            )
        )
        if not dup.scalar_one_or_none():
            ocorrencias.append(Ocorrencia(
                client_id=client_id, vehicle_id=vehicle_id,
                tipo=tipo, subtipo=subtipo, id_evento=id_evento,
                severidade=severidade, placa=placa,
                motorista=motorista, mot_id=mot_id,
                velocidade=velocidade, endereco=endereco,
                latitude=lat, longitude=lng,
                ocorreu_em=coletado_em,
            ))

    # Bloqueio via statusIds
    if status_ids and STATUS_BLOQUEIO in status_ids:
        dup = await db.execute(
            select(Ocorrencia).where(
                Ocorrencia.vehicle_id == vehicle_id,
                Ocorrencia.subtipo    == "Bloqueio",
                Ocorrencia.ocorreu_em == coletado_em,
            )
        )
        if not dup.scalar_one_or_none():
            ocorrencias.append(Ocorrencia(
                client_id=client_id, vehicle_id=vehicle_id,
                tipo="bloqueio", subtipo="Bloqueio", id_evento=None,
                severidade="critico", placa=placa,
                motorista=motorista, mot_id=mot_id,
                velocidade=velocidade, endereco=endereco,
                latitude=lat, longitude=lng,
                ocorreu_em=coletado_em,
            ))

    for o in ocorrencias:
        db.add(o)

    return len(ocorrencias)


async def popular_retroativo(db: AsyncSession):
    """Popula ocorrencias a partir de positions já existentes (run once)."""
    ids_interesse = list(EVENTOS_MAP.keys())
    placeholders  = ",".join(str(i) for i in ids_interesse)

    result = await db.execute(text(f"""
        SELECT p.id, p.vehicle_id, p.id_evento, p.coletado_em,
               p.velocidade, p.endereco, p.motorista, p.mot_id,
               p.latitude, p.longitude,
               v.client_id, v.placa
        FROM positions p
        JOIN vehicles v ON v.id = p.vehicle_id
        WHERE p.id_evento IN ({placeholders})
        ORDER BY p.coletado_em
    """))
    rows = result.fetchall()

    salvos = 0
    for r in rows:
        (pid, vid, id_evento, coletado_em, vel, end, mot, mot_id,
         lat, lng, cid, placa) = r

        if id_evento not in EVENTOS_MAP:
            continue
        tipo, subtipo, severidade = EVENTOS_MAP[id_evento]

        dup = await db.execute(
            select(Ocorrencia).where(
                Ocorrencia.vehicle_id == vid,
                Ocorrencia.id_evento  == id_evento,
                Ocorrencia.ocorreu_em == coletado_em,
            )
        )
        if dup.scalar_one_or_none():
            continue

        db.add(Ocorrencia(
            client_id=cid, vehicle_id=vid,
            tipo=tipo, subtipo=subtipo, id_evento=id_evento,
            severidade=severidade, placa=placa,
            motorista=mot, mot_id=mot_id,
            velocidade=vel, endereco=end,
            latitude=lat, longitude=lng,
            ocorreu_em=coletado_em,
        ))
        salvos += 1

        if salvos % 100 == 0:
            await db.flush()

    await db.commit()
    log.info(f"Retroativo: {salvos} ocorrências populadas de {len(rows)} posições")
    return salvos
