import re
import httpx
import asyncio
from collections import defaultdict
from datetime import datetime, date, timedelta
from config import settings

RATE_LIMIT_SECONDS = 62  # margem de segurança acima dos 60s exigidos
_last_request: dict[int, float] = {}  # client_id → timestamp
_rate_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)  # client_id → lock


async def _rate_limit_wait(client_id: int):
    # Lock por cliente: evita que duas syncs do mesmo cliente rodando em paralelo
    # (ex: batch atrasado sobrepondo o vigilante) leiam o mesmo "last" e disparem
    # a chamada quase simultânea, violando o limite de 62s exigido pela WESO.
    async with _rate_locks[client_id]:
        last = _last_request.get(client_id, 0)
        elapsed = asyncio.get_event_loop().time() - last
        if elapsed < RATE_LIMIT_SECONDS:
            await asyncio.sleep(RATE_LIMIT_SECONDS - elapsed)
        _last_request[client_id] = asyncio.get_event_loop().time()


async def get_ultima_posicao(weso_key: str) -> dict:
    url = f"{settings.weso_base_url}/Posicao/UltimaPosicao"
    async with httpx.AsyncClient(timeout=45) as client:
        resp = await client.get(url, params={"key": weso_key})
        resp.raise_for_status()
        return resp.json()


async def get_posicoes_veiculo(
    weso_key: str,
    placa: str,
    data: date,
    hora_inicial: str = "00:00:00",
    hora_final: str = "23:59:59",
    client_id: int = 0,
) -> dict:
    await _rate_limit_wait(client_id)
    url = f"{settings.weso_base_url}/Posicao/ConsultaVeiculo"
    params = {
        "key": weso_key,
        "placa": placa,
        "data": data.strftime("%Y-%m-%d"),
        "horaInicial": hora_inicial,
        "horaFinal": hora_final,
    }
    async with httpx.AsyncClient(timeout=45) as client:
        resp = await client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()


_PLACA_RE   = re.compile(r'^[A-Z]{3}\s?\d[A-Z0-9]\d{2}$')
_RD_SUFIXO  = re.compile(r'\(RD\)\s*$', re.IGNORECASE)

def extrair_placa(placa_raw: str) -> str:
    """Retorna a placa limpa. Use is_redundante() para verificar flag RD."""
    if "(" in placa_raw:
        inside = placa_raw.split("(")[-1].rstrip(")").strip().upper()
        if _PLACA_RE.match(inside):
            return inside   # formato "APELIDO (PLACA)"
        return placa_raw.split("(")[0].strip()  # formato "PLACA (SUFIXO)"
    return placa_raw.strip()


def is_redundante(placa_raw: str) -> bool:
    """Retorna True se a placa tem sufixo (RD) — equipamento redundante."""
    return bool(_RD_SUFIXO.search(placa_raw))


def ontem() -> date:
    return date.today() - timedelta(days=1)
