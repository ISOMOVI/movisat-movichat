"""Reprocessa 06/08 e 14/08 do Sub 9, com repeticao automatica.

Os 4 buracos vieram de `ReadTimeout` da WESO -- 2 em ~48 chamadas. Com ate 3
tentativas por dia, a chance de um buraco sobreviver fica abaixo de 1 em mil.

`force=False` de proposito: o sistema PULA o veiculo que ja tem o dia coberto,
entao so os buracos vao a rede. Nao duplica o que ja existe.
"""
import asyncio
import sys
import time
from datetime import date, datetime, timedelta

sys.path.insert(0, "/home/claude/IA_agente_Movichat")

from sqlalchemy import select, func
from database import AsyncSessionLocal
from models.position import Position
from models.vehicle import Vehicle
from services.sync_service import _batch_para_data

CLIENT = 9
DIAS = [date(2026, 8, 6), date(2026, 8, 14)]
TENTATIVAS = 3


async def buracos_de(dia):
    """Veiculos sem NENHUMA posicao neste dia."""
    ini = datetime.combine(dia, datetime.min.time())
    fim = ini + timedelta(days=1)
    fora = []
    async with AsyncSessionLocal() as db:
        veics = (await db.execute(
            select(Vehicle).where(Vehicle.client_id == CLIENT).order_by(Vehicle.placa)
        )).scalars().all()
        for v in veics:
            n = (await db.execute(
                select(func.count()).select_from(Position).where(
                    Position.vehicle_id == v.id,
                    Position.coletado_em >= ini,
                    Position.coletado_em < fim))).scalar()
            if n == 0:
                fora.append(v.placa)
    return fora


async def main():
    t0 = time.time()
    for dia in DIAS:
        antes = await buracos_de(dia)
        print("{} | buracos ANTES: {}".format(dia, antes or "nenhum"))
        if not antes:
            continue

        for tentativa in range(1, TENTATIVAS + 1):
            print("   tentativa {}/{} ... ".format(tentativa, TENTATIVAS), end="", flush=True)
            try:
                await _batch_para_data(dia, "00:00:00", "23:59:59",
                                       force=False, client_id_filtro=CLIENT)
                print("chamada ok", end="")
            except Exception as e:
                print("ERRO {}".format(type(e).__name__), end="")
            restam = await buracos_de(dia)
            print(" | restam: {}".format(restam or "NENHUM"))
            if not restam:
                break

        depois = await buracos_de(dia)
        print("{} | buracos DEPOIS: {}".format(dia, depois or "NENHUM ✔"))
        print()

    print("=== conferencia final ===")
    todos = []
    for dia in DIAS:
        b = await buracos_de(dia)
        todos.extend((dia, p) for p in b)
        print("  {}: {}".format(dia, b or "completo"))
    print()
    if todos:
        print("🚨 ainda faltam {}: {}".format(len(todos), todos))
    else:
        print("OS DOIS DIAS ESTAO COMPLETOS.")
    print("levou {:.0f} min".format((time.time() - t0) / 60))


asyncio.run(main())
