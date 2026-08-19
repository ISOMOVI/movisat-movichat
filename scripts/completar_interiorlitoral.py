"""Completa o cadastro do Sub 9 com o que a WESO tem do cliente 9950.

Origem dos dados: /Clientes/Consultar?cnpjcpf=47.396.822/0001-05 (18/08).
Nao inventa nada: campo que a WESO nao tem fica vazio.
"""
import asyncio
import sys

sys.path.insert(0, "/home/claude/IA_agente_Movichat")

from sqlalchemy import select
from database import AsyncSessionLocal
from models.client import Client

LOGIN = "interiorlitoral"

# copiado da resposta da WESO, conferido campo a campo
DADOS = {
    "razao_social": "INTERIOR LITORAL TRANSPORTES LTDA",
    "cnpj": "47.396.822/0001-05",
    "contato_nome": "Nildo",
    "contato_tel": "(19)995746844",
    # emailCobranca vem None na WESO -- fica vazio, nao se inventa
}
OBS = (
    "Cadastro conferido na WESO em 2026-08-18: cliente id 9950, "
    "situacao Adimplente, plano FULL MANAGER V2, cadastrado em 2023-03-16. "
    "Endereco: Rua Antonia de Moraes Souza, 221, BETEL, Paulinia/SP, CEP 13.148-171. "
    "Sem e-mail de cobranca na WESO. "
    "ATIVAR (ativo=True + weso_key) so quando a chave do cliente chegar: "
    "scripts/ativar_interiorlitoral.py"
)


async def main():
    async with AsyncSessionLocal() as db:
        c = (await db.execute(select(Client).where(Client.login == LOGIN))).scalar_one_or_none()
        if not c:
            print("Sub {!r} nao existe.".format(LOGIN))
            return
        for campo, valor in DADOS.items():
            # os campos sao String(N): estourar truncaria em silencio
            limite = getattr(Client, campo).type.length
            if limite and len(valor) > limite:
                print("ABORTADO: {} tem {} chars, limite {}".format(campo, len(valor), limite))
                return
            setattr(c, campo, valor)
        c.observacoes = OBS
        await db.commit()

    # confere RELENDO
    async with AsyncSessionLocal() as db:
        c = (await db.execute(select(Client).where(Client.login == LOGIN))).scalar_one_or_none()
        print("RELIDO DO BANCO:")
        for campo in ["id", "nome", "login", "ativo", "razao_social", "cnpj",
                      "contato_nome", "contato_tel", "contato_email"]:
            print("  {:14} {!r}".format(campo, getattr(c, campo)))
        print("  {:14} {}".format("weso_key", "presente" if c.weso_key else "ausente (esperado)"))


asyncio.run(main())
