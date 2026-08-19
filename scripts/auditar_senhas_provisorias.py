"""As senhas provisorias dos Subs ainda estao em uso?

A regra `primeirapalavra(nome).DDMMYY` e PUBLICA (esta na documentacao) e os
dois ingredientes -- nome da empresa e data de criacao -- aparecem no painel
admin. Entao toda conta que nunca trocou a senha tem senha DEDUZIVEL.

Este script nao adivinha nada: deriva o candidato da regra e testa contra o
hash gravado. Nao imprime senha nenhuma -- so diz quais contas ainda usam a
provisoria.

Testa a data de criacao do usuario e a do cliente, mais alguns dias ao redor
(a senha e gerada com `date.today()` no momento da criacao, e criar cliente e
criar owner podem cair em dias diferentes; `esqueci-senha` regera com a data
do reset).
"""
import asyncio
import sys
from datetime import timedelta

sys.path.insert(0, "/home/claude/IA_agente_Movichat")

from sqlalchemy import select
from database import AsyncSessionLocal
from models.client import Client
from models.client_user import ClientUser
from routers.admin import pwd_ctx

JANELA = 3   # dias para tras e para frente


def candidatos(nome_cliente, nome_usuario, datas):
    """🚨 GERA AS DUAS CAIXAS, e o motivo importa.

    Ate 18/08 a regra COPIAVA a caixa do nome cadastrado; a partir de 18/08 ela
    forca minuscula. Uma auditoria que conheca so uma das duas da falso
    negativo -- foi o que aconteceu na primeira rodada deste script, que dizia
    "trocada" para uma senha que era a provisoria em minuscula.

    A licao e a mesma do resto do dia: script que reimplementa a regra do
    sistema diverge dele em silencio.
    """
    fora = []
    for base in {nome_cliente, nome_usuario}:
        if not base or not base.strip():
            continue
        primeira = base.strip().split()[0]
        for variante in {primeira, primeira.lower()}:
            for d in datas:
                fora.append("{}.{}".format(variante, d.strftime("%d%m%y")))
    return sorted(set(fora))


async def main():
    async with AsyncSessionLocal() as db:
        users = (await db.execute(
            select(ClientUser).order_by(ClientUser.client_id, ClientUser.id)
        )).scalars().all()
        clientes = {c.id: c for c in (await db.execute(select(Client))).scalars().all()}

    print("{:<5} {:<22} {:<16} {:<7} {:<7} {:<12} {}".format(
        "id", "cliente", "login", "owner", "ativo", "ult.login", "SENHA PROVISORIA"))
    print("-" * 96)

    fracos = []
    for u in users:
        c = clientes.get(u.client_id)
        datas = set()
        for dt in (u.criado_em, getattr(c, "criado_em", None)):
            if dt:
                for k in range(-JANELA, JANELA + 1):
                    datas.add((dt + timedelta(days=k)).date())
        cands = candidatos(c.nome if c else "", u.nome, datas)

        achou = None
        for cand in cands:
            try:
                if pwd_ctx.verify(cand, u.senha_hash):
                    achou = cand
                    break
            except Exception:
                pass

        veredito = "AINDA A PROVISORIA" if achou else "trocada (ou outro formato)"
        if achou:
            fracos.append((u.login, c.nome if c else "?"))
        print("{:<5} {:<22} {:<16} {:<7} {:<7} {:<12} {}".format(
            u.id, (c.nome if c else "?")[:22], u.login[:16],
            "sim" if u.is_owner else "-",
            "sim" if u.ativo else "NAO",
            str(u.ultimo_login)[:10] if u.ultimo_login else "nunca",
            veredito))

    print()
    print("=== resumo ===")
    print("usuarios: {} | ainda com a senha provisoria: {}".format(len(users), len(fracos)))
    for login, nome in fracos:
        print("   {} ({})".format(login, nome))
    print()
    print("As senhas em si NAO sao impressas aqui de proposito.")


asyncio.run(main())
