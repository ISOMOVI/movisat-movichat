"""
Geocodificação de endereço → (latitude, longitude).

Estratégia em camadas (mais barato/determinístico primeiro):
  1. CEP (se informado) via BrasilAPI — mais preciso pra endereço brasileiro,
     não depende de correspondência difusa de texto.
  2. Nominatim (OpenStreetMap) — texto livre, fallback quando não há CEP
     ou a consulta por CEP não retorna coordenada.

Sem custo, sem chave de API. Nominatim exige User-Agent próprio e
respeita o limite de 1 req/s da instância pública (uso esporádico,
disparado só quando um cliente cria uma cerca — nunca em lote).
"""
import logging
import httpx

logger = logging.getLogger(__name__)

_NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
_BRASILAPI_CEP_URL = "https://brasilapi.com.br/api/cep/v2/{cep}"
_USER_AGENT = "MoviChat-Movisat/1.0 (contato: iago@movisat.com.br)"


async def _geocode_por_cep(cep: str) -> tuple[float, float] | None:
    cep_limpo = "".join(c for c in cep if c.isdigit())
    if len(cep_limpo) != 8:
        return None
    url = _BRASILAPI_CEP_URL.format(cep=cep_limpo)
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(url, headers={"User-Agent": _USER_AGENT})
        if r.status_code != 200:
            return None
        data = r.json()
        loc = data.get("location", {}).get("coordinates", {})
        lat, lon = loc.get("latitude"), loc.get("longitude")
        if lat is None or lon is None:
            return None
        return float(lat), float(lon)
    except Exception as exc:
        logger.warning("geocoding: BrasilAPI falhou para CEP %s: %s", cep, exc)
        return None


async def _geocode_por_texto(endereco: str) -> tuple[float, float] | None:
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(
                _NOMINATIM_URL,
                params={"q": endereco, "format": "json", "limit": 1, "countrycodes": "br"},
                headers={"User-Agent": _USER_AGENT},
            )
        if r.status_code != 200:
            return None
        results = r.json()
        if not results:
            return None
        return float(results[0]["lat"]), float(results[0]["lon"])
    except Exception as exc:
        logger.warning("geocoding: Nominatim falhou para %r: %s", endereco, exc)
        return None


async def geocode(endereco: str, cep: str | None = None) -> tuple[float, float] | None:
    """Retorna (latitude, longitude) ou None se não conseguir resolver por nenhuma via."""
    if cep:
        resultado = await _geocode_por_cep(cep)
        if resultado:
            return resultado
    return await _geocode_por_texto(endereco)


# ── Busca por proximidade (2026-07-29) ────────────────────────────────────────
# O endereço gravado é "Logradouro, Cidade, Estado, Brasil" — sem número, sem
# bairro, sem CEP. Casar o texto que o cliente digita contra isso falha por
# formato e devolve zero, que a IA lia como "nunca esteve lá". A coordenada,
# essa sim, existe em 100% dos registros: geocodificar o termo e buscar por
# raio resolve número, bairro, CEP e grafia de uma vez só.
#
# O raio sai do TIPO devolvido pelo Nominatim: um ponto de rua e um bairro
# inteiro não podem usar a mesma tolerância. Medido no caso real de 28/07 —
# 150m perdia o veículo (o ponto do CEP fica ~250m do local), 300m achava.
_RAIO_POR_TIPO = {
    "house": 300, "building": 300, "residential": 400,
    "road": 400, "street": 400, "footway": 400, "pedestrian": 400,
    "neighbourhood": 1200, "suburb": 1500, "quarter": 1200,
    "postcode": 800, "station": 800,
    "town": 5000, "village": 5000, "municipality": 8000, "city": 8000,
}
_RAIO_PADRAO = 500

# Nominatim público pede 1 req/s e é dependência externa NA HORA da pergunta.
# Cache em memória por worker: o mesmo endereço perguntado de novo não sai
# pela rede. Sem TTL de propósito — coordenada de rua não muda.
_cache_geo: dict[str, tuple | None] = {}
_CACHE_MAX = 500


async def geocode_para_busca(termo: str) -> dict | None:
    """{lat, lon, raio_m, tipo} para busca por proximidade, ou None.

    Devolve None quando o termo não resolve — nesse caso quem chama deve
    seguir só com a busca textual, nunca concluir ausência.
    """
    chave = " ".join(termo.lower().split())
    if chave in _cache_geo:
        return _cache_geo[chave]

    resultado = None
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(
                _NOMINATIM_URL,
                params={"q": termo, "format": "json", "limit": 1,
                        "countrycodes": "br", "addressdetails": 0},
                headers={"User-Agent": _USER_AGENT},
            )
        if r.status_code == 200:
            achados = r.json()
            if achados:
                a = achados[0]
                tipo = a.get("type") or a.get("class") or ""
                resultado = {
                    "lat": float(a["lat"]),
                    "lon": float(a["lon"]),
                    "raio_m": _RAIO_POR_TIPO.get(tipo, _RAIO_PADRAO),
                    "tipo": tipo,
                }
    except Exception as exc:
        logger.warning("geocoding: proximidade falhou para %r: %s", termo, exc)
        resultado = None

    if len(_cache_geo) >= _CACHE_MAX:
        _cache_geo.clear()
    _cache_geo[chave] = resultado
    return resultado
