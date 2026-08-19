"""Cria o Sub 'Interior Litoral' no MoviChat, SEM a chave WESO.

Espelha `routers/admin.py::criar_cliente` em vez de chamar a API com credencial
de admin no shell -- mesmo caminho usado para a Tessile em 06/07, consistente
com a regra de nunca passar segredo por linha de comando.

🚨 NASCE `ativo=False` DE PROPOSITO. Sem `weso_key` o cliente nao entra em
nenhum job de sync (todos filtram `ativo=True AND weso_key IS NOT NULL`), mas
`ativo=True` diria no painel que ele esta operando, e nao esta. Ativar e um
passo consciente, junto com a chave.

A senha provisoria NAO e impressa: vai para um arquivo 600 na VPS.
"""
import asyncio
import os
import sys
from datetime import date

sys.path.insert(0, "/home/claude/IA_agente_Movichat")

from sqlalchemy import select
from database import AsyncSessionLocal
from models.client import Client
from models.client_user import ClientUser
from routers.admin import _senha_owner, pwd_ctx

NOME = "Interior Litoral"
LOGIN = "interiorlitoral"
DESTINO = "/home/claude/IA_agente_Movichat/backups/credenciais_interiorlitoral.txt"


async def main():
    async with AsyncSessionLocal() as db:
        # as duas travas que o endpoint faz, na mesma ordem
        if (await db.execute(select(Client).where(Client.login == LOGIN))).scalar_one_or_none():
            print("JA EXISTE cliente com esse login. Nada feito.")
            return
        if (await db.execute(select(ClientUser).where(ClientUser.login == LOGIN))).scalar_one_or_none():
            print("JA EXISTE usuario com esse login. Nada feito.")
            return

        cliente = Client(
            nome=NOME,
            login=LOGIN,
            weso_key=None,      # chega depois
            ativo=False,        # ver docstring
            observacoes=("Criado em {} sem a chave WESO, a pedido do usuario. "
                         "ATIVAR (ativo=True + weso_key) so quando a chave chegar."
                         ).format(date.today().isoformat()),
        )
        db.add(cliente)
        await db.flush()

        senha_prov = _senha_owner(NOME)
        owner = ClientUser(
            client_id=cliente.id,
            nome=NOME,
            login=LOGIN,
            senha_hash=pwd_ctx.hash(senha_prov),
            is_owner=True,
        )
        db.add(owner)
        await db.commit()
        await db.refresh(cliente)

        # credencial em arquivo restrito, nunca no stdout
        fd = os.open(DESTINO, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("MoviChat -- Sub '{}'\n".format(NOME))
            f.write("criado em {}\n\n".format(date.today().isoformat()))
            f.write("login: {}\n".format(LOGIN))
            f.write("senha provisoria: {}\n\n".format(senha_prov))
            f.write("A senha segue a regra publica primeirapalavra(nome).DDMMYY --\n")
            f.write("ou seja, e DEDUZIVEL por quem conhece o nome e a data.\n")
            f.write("Trocar no primeiro acesso: Minha Conta -> Alterar senha.\n")

        print("CRIADO")
        print("  client_id : {}".format(cliente.id))
        print("  nome      : {}".format(cliente.nome))
        print("  login     : {}".format(cliente.login))
        print("  ativo     : {}".format(cliente.ativo))
        print("  weso_key  : {}".format("presente" if cliente.weso_key else "ausente (esperado)"))
        print("  owner id  : {} (is_owner={})".format(owner.id, owner.is_owner))
        print()
        print("  credenciais gravadas em {} (modo 600)".format(DESTINO))


asyncio.run(main())
