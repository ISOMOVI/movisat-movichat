"""Sub 9 deixa de ser 'Interior Litoral' e passa a ser 'Ponto do Encanador'.

Troca nome, login, senha e TODOS os dados da empresa -- os antigos eram de
outra pessoa juridica e nao podiam ficar.

🚨 O LOGIN VIVE EM DOIS LUGARES. `clients.login` e `client_users.login` sao
colunas independentes, e quem AUTENTICA e o do `client_users`. O endpoint
`PUT /admin/clientes/{id}` do sistema atualiza SO o do `clients` -- usa-lo aqui
deixaria o owner logando com o nome antigo e ninguem perceberia, porque a tela
mostra o nome novo. Este script muda os dois.

Dados da WESO (cliente 667), lidos em 18/08.
"""
import asyncio
import os
import sys
from datetime import date

sys.path.insert(0, "/home/claude/IA_agente_Movichat")

import httpx
from sqlalchemy import select
from database import AsyncSessionLocal
from models.client import Client
from models.client_user import ClientUser
from routers.admin import _senha_owner, pwd_ctx

LOGIN_ANTIGO = "interiorlitoral"
NOME_NOVO = "Ponto do Encanador"
LOGIN_NOVO = "pontodoencanador"
DESTINO = "/home/claude/IA_agente_Movichat/backups/credenciais_pontodoencanador.txt"

DADOS = {
    "razao_social": "PONTO DO ENCANADOR LTDA",
    "cnpj": "05.414.611/0001-08",
    "contato_nome": "Luciano Bruler",
    "contato_tel": "(19) 3249-3000",
}
OBS = (
    "Cadastro conferido na WESO em 2026-08-18: cliente id 667, situacao Adimplente, "
    "plano 'FULL MANAGER - NAO USAR MAIS', cadastrado em 2016-05-10. "
    "Endereco: Av Albino Jose Barbosa De Oliveira, 2141 - Jardim Afife, Campinas/SP. "
    "Sem e-mail de cobranca na WESO. "
    "Este Sub foi criado em 18/08 como 'Interior Litoral' e renomeado no mesmo dia; "
    "a chave WESO e a frota sempre foram deste cliente."
)


async def main():
    async with AsyncSessionLocal() as db:
        c = (await db.execute(
            select(Client).where(Client.login == LOGIN_ANTIGO))).scalar_one_or_none()
        if not c:
            print("Sub {!r} nao encontrado.".format(LOGIN_ANTIGO)); return

        # unicidade, nas DUAS tabelas -- e o que o endpoint de criacao checa
        for modelo, rotulo in ((Client, "clients"), (ClientUser, "client_users")):
            achou = (await db.execute(
                select(modelo).where(modelo.login == LOGIN_NOVO))).scalar_one_or_none()
            if achou and getattr(achou, "id", None) and modelo is Client and achou.id == c.id:
                continue
            if achou:
                print("ABORTADO: login {!r} ja existe em {}.".format(LOGIN_NOVO, rotulo))
                return

        owner = (await db.execute(
            select(ClientUser).where(ClientUser.client_id == c.id,
                                     ClientUser.is_owner == True))).scalar_one_or_none()
        if not owner:
            print("ABORTADO: owner nao encontrado."); return

        senha_nova = _senha_owner(NOME_NOVO)

        print("ANTES: cliente.login={!r} cliente.nome={!r} owner.login={!r} owner.nome={!r}".format(
            c.login, c.nome, owner.login, owner.nome))

        c.nome = NOME_NOVO
        c.login = LOGIN_NOVO
        for campo, valor in DADOS.items():
            limite = getattr(Client, campo).type.length
            if limite and len(valor) > limite:
                print("ABORTADO: {} tem {} chars, limite {}".format(campo, len(valor), limite))
                return
            setattr(c, campo, valor)
        c.observacoes = OBS

        owner.login = LOGIN_NOVO
        owner.nome = NOME_NOVO
        owner.senha_hash = pwd_ctx.hash(senha_nova)

        await db.commit()

    # ── prova: relendo, e pela rota real ──────────────────────────────────
    async with AsyncSessionLocal() as db:
        c = (await db.execute(
            select(Client).where(Client.login == LOGIN_NOVO))).scalar_one_or_none()
        owner = (await db.execute(
            select(ClientUser).where(ClientUser.client_id == c.id,
                                     ClientUser.is_owner == True))).scalar_one_or_none()
        print()
        print("RELIDO DO BANCO:")
        for campo in ["id", "nome", "login", "ativo", "razao_social", "cnpj",
                      "contato_nome", "contato_tel"]:
            print("  cliente.{:14} {!r}".format(campo, getattr(c, campo)))
        print("  owner.login          {!r}".format(owner.login))
        print("  owner.nome           {!r}".format(owner.nome))
        print("  weso_key             {}".format("presente" if c.weso_key else "AUSENTE"))

    senha_nova = _senha_owner(NOME_NOVO)
    async with httpx.AsyncClient(base_url="http://127.0.0.1:8002", timeout=20) as cli:
        r_novo = await cli.post("/api/auth/login",
                                json={"login": LOGIN_NOVO, "senha": senha_nova})
        r_antigo = await cli.post("/api/auth/login",
                                  json={"login": LOGIN_ANTIGO, "senha": senha_nova})
    print()
    print("login NOVO  ({}): HTTP {}".format(LOGIN_NOVO, r_novo.status_code))
    print("login ANTIGO ({}): HTTP {}".format(LOGIN_ANTIGO, r_antigo.status_code))

    if r_novo.status_code == 200 and r_antigo.status_code != 200:
        fd = os.open(DESTINO, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("MoviChat -- Sub 'Ponto do Encanador' (client_id 9)\n")
            f.write("renomeado em {} (era 'Interior Litoral')\n\n".format(date.today().isoformat()))
            f.write("login: {}\n".format(LOGIN_NOVO))
            f.write("senha provisoria: {}\n\n".format(senha_nova))
            f.write("Regra: primeirapalavra(nome) em MINUSCULA + . + DDMMYY.\n")
            f.write("E DEDUZIVEL -- serve so para o primeiro acesso.\n")
            f.write("Trocar em Minha Conta -> Alterar senha.\n")
        try:
            os.unlink("/home/claude/IA_agente_Movichat/backups/credenciais_interiorlitoral.txt")
            print("credencial antiga removida")
        except FileNotFoundError:
            pass
        print("credenciais em {} (modo 600)".format(DESTINO))
    else:
        print("ALGO ERRADO -- conferir antes de comunicar.")


asyncio.run(main())
