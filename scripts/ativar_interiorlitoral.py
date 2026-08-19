"""Ativa o Sub 'Interior Litoral' QUANDO a chave WESO chegar.

COMO USAR (na VPS):
  1. gravar a chave, sozinha, num arquivo -- nunca em linha de comando:
       nano /home/claude/IA_agente_Movichat/backups/key_interiorlitoral.txt
       chmod 600 /home/claude/IA_agente_Movichat/backups/key_interiorlitoral.txt
  2. ensaio (nao grava nada):
       cd ~/IA_agente_Movichat && ./venv/bin/python /tmp/mc_ativar.py
  3. valendo:
       cd ~/IA_agente_Movichat && ./venv/bin/python /tmp/mc_ativar.py --gravar

🚨 VALIDA ANTES DE GRAVAR. A chave da Tessile foi recusada pela WESO em 06/07
(`empId` nulo) e so funcionou em 13/07, depois de corrigida do lado deles. Sem
o ensaio, isso viraria um cliente `ativo=True` com chave morta -- que erra em
todo ciclo de sync e parece defeito nosso.

🚨 NAO DISPARA O BATCH HISTORICO sozinho. A WESO exige 62s entre chamadas por
cliente e o backfill e serial: e uma decisao, nao um efeito colateral.
"""
import asyncio
import os
import sys

sys.path.insert(0, "/home/claude/IA_agente_Movichat")

import httpx
from sqlalchemy import select
from config import settings
from database import AsyncSessionLocal
from models.client import Client
from services.crypto_service import encrypt_key

LOGIN = "interiorlitoral"
ARQ_KEY = "/home/claude/IA_agente_Movichat/backups/key_interiorlitoral.txt"
GRAVAR = "--gravar" in sys.argv


async def main():
    if not os.path.exists(ARQ_KEY):
        print("SEM A CHAVE. Grave-a em {} (modo 600) e rode de novo.".format(ARQ_KEY))
        return
    chave = open(ARQ_KEY, encoding="utf-8").read().strip()
    if not chave:
        print("O arquivo da chave esta vazio.")
        return
    print("chave lida do arquivo: {} caracteres".format(len(chave)))

    # ── 1. valida contra a WESO, como faz /admin/clientes/validar-key ──────
    url = "{}/Posicao/UltimaPosicao".format(settings.weso_base_url)
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.get(url, params={"key": chave})
        data = r.json()
    except Exception as e:
        print("ERRO ao contatar a WESO: {}".format(str(e)[:120]))
        return
    if data.get("HasError"):
        print("CHAVE RECUSADA pela WESO: {}".format(data.get("Result")))
        print("Nada foi gravado. Foi o que aconteceu com a Tessile em 06/07.")
        return

    veiculos = data.get("Result", []) or []
    placas = []
    for v in veiculos:
        raw = v.get("placa", "")
        placas.append(raw.split("(")[-1].rstrip(")") if "(" in raw else raw.strip())
    print("CHAVE VALIDA -- a WESO devolveu {} veiculo(s)".format(len(veiculos)))
    for p in placas[:20]:
        print("   {}".format(p))
    if len(placas) > 20:
        print("   ... e mais {}".format(len(placas) - 20))

    if not veiculos:
        print()
        print("⚠️  A chave e valida mas a frota veio VAZIA. Confirmar com o cliente")
        print("    antes de ativar -- Sub ativo sem veiculo nao rende nada.")

    if not GRAVAR:
        print()
        print("ENSAIO. Nada gravado. Repita com --gravar para valer.")
        return

    # ── 2. grava e ativa ──────────────────────────────────────────────────
    async with AsyncSessionLocal() as db:
        cli = (await db.execute(select(Client).where(Client.login == LOGIN))).scalar_one_or_none()
        if not cli:
            print("Cliente {!r} nao existe.".format(LOGIN))
            return
        cli.weso_key = encrypt_key(chave)
        cli.ativo = True
        await db.commit()

    # ── 3. confere RELENDO, nao pelo retorno ──────────────────────────────
    async with AsyncSessionLocal() as db:
        cli = (await db.execute(select(Client).where(Client.login == LOGIN))).scalar_one_or_none()
        print()
        print("RELIDO DO BANCO:")
        print("  id={} ativo={} weso_key={}".format(
            cli.id, cli.ativo, "presente" if cli.weso_key else "AUSENTE"))
        print()
        print("O cliente entra sozinho no ciclo de sync -- os jobs selecionam por")
        print("`ativo=True AND weso_key IS NOT NULL` a cada execucao, sem lista fixa.")
        print("Backfill de 30 dias, se quiser, e um passo a parte:")
        print("  POST /api/admin/batch/historico?force=true  (ou onboarding_batch({}))".format(cli.id))


asyncio.run(main())
