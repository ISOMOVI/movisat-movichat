"""Backfill de 15 dias do Sub 9 (Ponto do Encanador). Autorizado em 18/08.

Roda solto (nohup): sao ~50 minutos por causa do rate limit de 62s por cliente
que a WESO exige. Escreve progresso no log a cada dia concluido, para dar para
acompanhar sem adivinhar.
"""
import asyncio
import sys
import time
from datetime import date, timedelta

sys.path.insert(0, "/home/claude/IA_agente_Movichat")

from sqlalchemy import select, func
from database import AsyncSessionLocal
from models.client import Client
from models.position import Position
from models.vehicle import Vehicle
from services.sync_service import _batch_para_data

LOGIN = "pontodoencanador"
# 15 dias, reduzido de 30 a pedido do usuario em 18/08. Sao 3 veiculos x 16
# dias = 48 chamadas, ~50 min no rate limit de 62s da WESO.
DIAS = 15


async def contar(client_id):
    async with AsyncSessionLocal() as db:
        return (await db.execute(
            select(func.count()).select_from(Position)
            .join(Vehicle, Vehicle.id == Position.vehicle_id)
            .where(Vehicle.client_id == client_id)
        )).scalar()


async def main():
    async with AsyncSessionLocal() as db:
        c = (await db.execute(select(Client).where(Client.login == LOGIN))).scalar_one_or_none()
    if not c:
        print("Sub nao encontrado", flush=True)
        return

    t0 = time.time()
    inicial = await contar(c.id)
    print("INICIO {} | Sub {} ({}) | posicoes antes: {}".format(
        time.strftime("%H:%M:%S"), c.id, c.nome, inicial), flush=True)

    hoje = date.today()
    for n in range(DIAS, -1, -1):
        dia = hoje - timedelta(days=n)
        try:
            await _batch_para_data(dia, "00:00:00", "23:59:59",
                                   force=False, client_id_filtro=c.id)
            total = await contar(c.id)
            print("  {} dia {} ok | posicoes acumuladas: {} | {:.0f} min corridos".format(
                time.strftime("%H:%M:%S"), dia, total, (time.time() - t0) / 60), flush=True)
        except Exception as e:
            print("  {} dia {} FALHOU: {}: {}".format(
                time.strftime("%H:%M:%S"), dia, type(e).__name__, str(e)[:100]), flush=True)

    final = await contar(c.id)
    print("FIM {} | posicoes: {} -> {} (+{}) em {:.0f} min".format(
        time.strftime("%H:%M:%S"), inicial, final, final - inicial,
        (time.time() - t0) / 60), flush=True)


asyncio.run(main())
