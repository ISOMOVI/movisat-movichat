"""Estado atual dos Subs do MoviChat. Le a config do projeto -- nada em argv."""
import asyncio
import sys

sys.path.insert(0, "/home/claude/IA_agente_Movichat")

from sqlalchemy import select, func
from database import AsyncSessionLocal
from models.client import Client
from models.client_user import ClientUser
from models.vehicle import Vehicle


async def main():
    async with AsyncSessionLocal() as db:
        cs = (await db.execute(select(Client).order_by(Client.id))).scalars().all()
        print("{:<4} {:<22} {:<14} {:<6} {:<8} {:<8} {}".format(
            "id", "nome", "login", "ativo", "weso_key", "veics", "criado"))
        print("-" * 86)
        for c in cs:
            n = (await db.execute(
                select(func.count()).select_from(Vehicle).where(Vehicle.client_id == c.id)
            )).scalar()
            print("{:<4} {:<22} {:<14} {:<6} {:<8} {:<8} {}".format(
                c.id, (c.nome or "")[:22], (c.login or "")[:14],
                "sim" if c.ativo else "NAO",
                "sim" if c.weso_key else "NAO",
                n, str(c.criado_em)[:10]))

        print()
        print("=== ja existe algum login parecido com o novo? ===")
        for termo in ["interior", "litoral"]:
            achou = (await db.execute(
                select(Client).where(Client.login.ilike("%" + termo + "%"))
            )).scalars().all()
            achou2 = (await db.execute(
                select(ClientUser).where(ClientUser.login.ilike("%" + termo + "%"))
            )).scalars().all()
            print("  {!r}: {} em clients, {} em client_users".format(
                termo, len(achou), len(achou2)))


asyncio.run(main())
