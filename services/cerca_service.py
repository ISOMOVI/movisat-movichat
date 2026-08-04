"""
Motor de detecção de cercas virtuais — Etapa 31.

Decisão 2026-07-14: roda 1x/dia (não a cada 5 min) — granularidade diária é
suficiente pro caso de uso e bem mais barato. Só cerca tipo 'circulo' é
suportada nesta fase (polígono aguarda mapa, etapa futura ~20/07).
"""
import logging
from datetime import datetime
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, AsyncSession
from database import engine as _engine

logger = logging.getLogger(__name__)
_Session = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)


async def verificar_cercas_diario():
    """
    Pra cada par (cerca ativa, veículo vinculado): compara a posição atual do
    veículo contra o círculo da cerca (ST_DWithin, geography — cálculo métrico
    real, não distorcido por projeção). Estado anterior é inferido do último
    cerca_eventos (entrada sem saída posterior = "dentro"). Só grava evento
    novo quando o estado realmente muda — não grava a cada execução.
    """
    async with _Session() as db:
        pares = (await db.execute(text("""
            SELECT
                cv.cerca_id, cv.vehicle_id,
                ST_DWithin(
                    geography(c.geom),
                    geography(ST_MakePoint(vcs.longitude, vcs.latitude)),
                    c.raio_m
                ) AS dentro_agora,
                vcs.latitude, vcs.longitude
            FROM cerca_veiculos cv
            JOIN cercas c ON c.id = cv.cerca_id AND c.ativo = true AND c.tipo = 'circulo'
            JOIN vehicle_current_status vcs ON vcs.vehicle_id = cv.vehicle_id
            WHERE vcs.latitude IS NOT NULL AND vcs.longitude IS NOT NULL
        """))).all()

        if not pares:
            logger.info("verificar_cercas_diario: nenhum par cerca-veículo com posição disponível")
            return

        ultimos = (await db.execute(text("""
            SELECT DISTINCT ON (cerca_id, vehicle_id) cerca_id, vehicle_id, tipo
            FROM cerca_eventos
            ORDER BY cerca_id, vehicle_id, criado_em DESC
        """))).all()
        estado_anterior = {(u.cerca_id, u.vehicle_id): u.tipo for u in ultimos}

        agora = datetime.now()  # BRT, consistente com cerca_eventos e o resto do sistema (bug corrigido 2026-07-14)
        eventos = []
        for p in pares:
            estava_dentro = estado_anterior.get((p.cerca_id, p.vehicle_id)) == "entrada"
            if p.dentro_agora and not estava_dentro:
                eventos.append({
                    "cerca_id": p.cerca_id, "vehicle_id": p.vehicle_id, "tipo": "entrada",
                    "lat": str(p.latitude), "lon": str(p.longitude), "agora": agora,
                })
            elif not p.dentro_agora and estava_dentro:
                eventos.append({
                    "cerca_id": p.cerca_id, "vehicle_id": p.vehicle_id, "tipo": "saida",
                    "lat": str(p.latitude), "lon": str(p.longitude), "agora": agora,
                })

        for ev in eventos:
            await db.execute(text("""
                INSERT INTO cerca_eventos (cerca_id, vehicle_id, tipo, latitude, longitude, criado_em)
                VALUES (:cerca_id, :vehicle_id, :tipo, :lat, :lon, :agora)
            """), ev)

        await db.commit()
        logger.info(
            "verificar_cercas_diario: %d par(es) checado(s), %d evento(s) gerado(s)",
            len(pares), len(eventos),
        )
