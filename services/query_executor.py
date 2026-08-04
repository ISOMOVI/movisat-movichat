"""
Executor de SQLs pré-escritos para funções Layer 1.
Todos os parâmetros são bound — sem geração dinâmica de SQL.
Isolamento por client_id garantido em todas as queries.
"""
import logging
import re
from datetime import datetime, date, timedelta
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from services.geocoding import geocode_para_busca

logger = logging.getLogger(__name__)

# Janela padrão e máxima de buscas no histórico de posições, em dias.
# Definida em 2026-07-29: 31 dias cobrem ~68% dos pings da maior frota
# (891k de 1,3M no XOMV) e limitam a varredura em positions (2,4M linhas).
# Períodos maiores são atendidos por chamadas sucessivas — o retorno marca
# janela_limitada pra o modelo não afirmar "em todo o período".
JANELA_DIAS = 31

# Normaliza placa removendo separadores (DB pode ter "QMZ 5C93", regex extrai "QMZ5C93")
def _norm(placa: str) -> str:
    return placa.upper().replace("-", "").replace(" ", "")


# Endereço gravado em positions vem do ConsultaVeiculo da WESO no formato
# "Logradouro, Cidade, Estado, Brasil" — sem número, bairro ou CEP. Termo
# que carrega qualquer um dos três nunca casa no ILIKE e devolve zero, que
# o modelo lia como "nunca esteve lá". Detectar isso permite devolver
# "termo_nao_reconhecido" em vez de um falso negativo.
_CEP_RE = re.compile(r"\d{5}-?\d{3}")
_NUM_RE = re.compile(r"(?:^|[,\s])\d{1,6}(?:$|[,\s])")


def _local_suspeito(local: str) -> bool:
    """True quando o termo tem número, CEP ou UF — partes que o endereço
    gravado não contém, e que fazem o ILIKE falhar por formato."""
    if _CEP_RE.search(local):
        return True
    if _NUM_RE.search(local):
        return True
    # " - SP", " / RJ": sigla de UF, que não existe no gravado (vem por extenso)
    if re.search(r"[-/]\s*[A-Z]{2}\b", local):
        return True
    return len([p for p in local.split(",") if p.strip()]) > 2


def _termo_para_texto(local: str) -> str:
    """Reduz o termo do cliente ao que tem chance de casar no texto gravado.

    "Rua Serra de Bragança, 442, Tatuapé, São Paulo - SP, 03318-000, Brasil"
      -> "Rua Serra de Bragança"

    Fica com o primeiro segmento útil: é o logradouro (ou a cidade, quando o
    cliente informa só a cidade). Número, CEP, UF e país nunca casam e, ao
    entrarem no ILIKE, zeravam a busca inteira.
    """
    for parte in local.split(","):
        parte = parte.strip()
        if not parte:
            continue
        if _CEP_RE.fullmatch(parte) or parte.isdigit():
            continue
        if parte.lower() in ("brasil", "brazil", "br"):
            continue
        # "São Paulo - SP" -> "São Paulo"
        parte = re.sub(r"\s*[-/]\s*[A-Za-z]{2}$", "", parte).strip()
        if parte:
            return parte
    return local.strip()


async def execute(function_id: str, args: dict, db: AsyncSession, client_id: int) -> dict | None:
    """Executa a query pré-escrita para a função. Retorna dict com resultado ou None."""
    handler = _HANDLERS.get(function_id)
    if not handler:
        logger.warning("query_executor: função '%s' sem handler", function_id)
        return None
    try:
        return await handler(args, db, client_id)
    except Exception as exc:
        logger.error("query_executor [%s] erro: %s", function_id, exc)
        return None


# ── Handlers ─────────────────────────────────────────────────────────────────

async def _ranking_km(args: dict, db: AsyncSession, client_id: int) -> dict:
    dias = int(args.get("dias", 7))
    rows = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa) AS apelido,
               ROUND(SUM(vds.km_rodados)::numeric, 1)  AS total_km
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id = :cid
          AND  v.ativo     = true
          AND  vds.data   >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data   <  CURRENT_DATE
          AND  vds.km_rodados > 0
        GROUP BY v.id, v.placa, v.apelido
        ORDER BY total_km DESC
        LIMIT  10
    """), {"cid": client_id, "dias": dias})).fetchall()

    return {
        "tipo": "ranking_km",
        "periodo_dias": dias,
        "ranking": [
            {"pos": i + 1, "placa": r.placa, "apelido": r.apelido, "km": float(r.total_km)}
            for i, r in enumerate(rows)
        ],
    }


async def _ranking_ociosidade(args: dict, db: AsyncSession, client_id: int) -> dict:
    dias = int(args.get("dias", 7))
    rows = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa)     AS apelido,
               SUM(vds.tempo_ocioso_min)                   AS total_min
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id = :cid
          AND  v.ativo     = true
          AND  vds.data   >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data   <  CURRENT_DATE
        GROUP BY v.id, v.placa, v.apelido
        HAVING SUM(vds.tempo_ocioso_min) > 0
        ORDER BY total_min DESC
        LIMIT  10
    """), {"cid": client_id, "dias": dias})).fetchall()

    def _fmt(m):
        h, mn = divmod(int(m), 60)
        return f"{h}h{mn:02d}min"

    return {
        "tipo": "ranking_ociosidade",
        "periodo_dias": dias,
        "ranking": [
            {"pos": i + 1, "placa": r.placa, "apelido": r.apelido,
             "ocioso_min": int(r.total_min), "ocioso_fmt": _fmt(r.total_min)}
            for i, r in enumerate(rows)
        ],
    }


async def _ranking_excessos(args: dict, db: AsyncSession, client_id: int) -> dict:
    dias = int(args.get("dias", 7))
    rows = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa) AS apelido,
               SUM(vds.qtd_excesso_vel)                AS total_exc
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id = :cid
          AND  v.ativo     = true
          AND  vds.data   >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data   <  CURRENT_DATE
        GROUP BY v.id, v.placa, v.apelido
        HAVING SUM(vds.qtd_excesso_vel) > 0
        ORDER BY total_exc DESC
        LIMIT  10
    """), {"cid": client_id, "dias": dias})).fetchall()

    return {
        "tipo": "ranking_excessos",
        "periodo_dias": dias,
        "ranking": [
            {"pos": i + 1, "placa": r.placa, "apelido": r.apelido, "excessos": int(r.total_exc)}
            for i, r in enumerate(rows)
        ],
    }


async def _km_veiculo_periodo(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))
    dias  = int(args.get("dias", 7))
    row = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa)     AS apelido,
               ROUND(SUM(vds.km_rodados)::numeric, 1)      AS total_km,
               COUNT(*)                                    AS dias_com_dados
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id                = :cid
          AND  REPLACE(v.placa,' ','')   = :placa
          AND  vds.data                 >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data                 <  CURRENT_DATE
          AND  vds.km_rodados           >  0
        GROUP BY v.id, v.placa, v.apelido
    """), {"cid": client_id, "placa": placa, "dias": dias})).fetchone()

    if not row:
        return {"tipo": "km_veiculo", "placa": placa, "periodo_dias": dias, "encontrado": False}

    return {
        "tipo": "km_veiculo",
        "placa": row.placa,
        "apelido": row.apelido,
        "periodo_dias": dias,
        "total_km": float(row.total_km),
        "dias_com_dados": int(row.dias_com_dados),
        "encontrado": True,
    }


async def _veiculos_sem_uso(args: dict, db: AsyncSession, client_id: int) -> dict:
    dias = int(args.get("dias", 7))
    rows = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa) AS apelido
        FROM   vehicles v
        WHERE  v.client_id = :cid
          AND  v.ativo     = true
          AND  NOT EXISTS (
              SELECT 1 FROM vehicle_daily_summary vds
              WHERE  vds.vehicle_id  = v.id
                AND  vds.data       >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
                AND  vds.km_rodados  > 0
          )
        ORDER BY v.placa
    """), {"cid": client_id, "dias": dias})).fetchall()

    return {
        "tipo": "veiculos_sem_uso",
        "periodo_dias": dias,
        "total": len(rows),
        "veiculos": [{"placa": r.placa, "apelido": r.apelido} for r in rows],
    }


async def _tempo_movimento_veiculo(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))
    dias  = int(args.get("dias", 7))
    row = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa)     AS apelido,
               SUM(vds.tempo_movimento_min)                AS mov_min,
               ROUND(SUM(vds.km_rodados)::numeric, 1)      AS total_km
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id              = :cid
          AND  REPLACE(v.placa,' ','') = :placa
          AND  vds.data               >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data               <  CURRENT_DATE
        GROUP BY v.id, v.placa, v.apelido
    """), {"cid": client_id, "placa": placa, "dias": dias})).fetchone()

    if not row:
        return {"tipo": "tempo_movimento", "placa": placa, "periodo_dias": dias, "encontrado": False}

    h, m = divmod(int(row.mov_min or 0), 60)
    return {
        "tipo": "tempo_movimento",
        "placa": row.placa, "apelido": row.apelido,
        "periodo_dias": dias,
        "movimento_min": int(row.mov_min or 0),
        "movimento_fmt": f"{h}h{m:02d}min",
        "km_total": float(row.total_km or 0),
        "encontrado": True,
    }


async def _velocidade_maxima(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))
    dias  = int(args.get("dias", 7))
    row = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa)  AS apelido,
               MAX(vds.max_velocidade)                  AS vel_max,
               ROUND(AVG(vds.max_velocidade))::int      AS vel_media_max
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id              = :cid
          AND  REPLACE(v.placa,' ','') = :placa
          AND  vds.data               >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data               <  CURRENT_DATE
          AND  vds.max_velocidade      > 0
        GROUP BY v.id, v.placa, v.apelido
    """), {"cid": client_id, "placa": placa, "dias": dias})).fetchone()

    if not row:
        return {"tipo": "velocidade_maxima", "placa": placa, "periodo_dias": dias, "encontrado": False}

    return {
        "tipo": "velocidade_maxima",
        "placa": row.placa, "apelido": row.apelido,
        "periodo_dias": dias,
        "vel_max_kmh": int(row.vel_max or 0),
        "vel_media_max_kmh": int(row.vel_media_max or 0),
        "encontrado": True,
    }


async def _resumo_frota_ontem(args: dict, db: AsyncSession, client_id: int) -> dict:
    row = (await db.execute(text("""
        SELECT COUNT(DISTINCT v.id)              AS veiculos_ativos,
               ROUND(SUM(vds.km_rodados)::numeric,1) AS km_total,
               SUM(vds.tempo_movimento_min)       AS mov_total_min,
               SUM(vds.tempo_ocioso_min)          AS ocioso_total_min,
               SUM(vds.qtd_excesso_vel)           AS excessos_total,
               MAX(vds.max_velocidade)            AS vel_maxima
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id = :cid
          AND  v.ativo     = true
          AND  vds.data    = CURRENT_DATE - INTERVAL '1 day'
    """), {"cid": client_id})).fetchone()

    if not row or not row.km_total:
        return {"tipo": "resumo_ontem", "disponivel": False}

    def _fmt(m):
        if not m:
            return "0min"
        h, mn = divmod(int(m), 60)
        return f"{h}h{mn:02d}min"

    return {
        "tipo": "resumo_ontem",
        "disponivel": True,
        "veiculos_com_dados": int(row.veiculos_ativos or 0),
        "km_total": float(row.km_total or 0),
        "movimento_fmt": _fmt(row.mov_total_min),
        "ocioso_fmt": _fmt(row.ocioso_total_min),
        "excessos_total": int(row.excessos_total or 0),
        "vel_maxima_kmh": int(row.vel_maxima or 0),
    }




async def _historico_km_veiculo_dia(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))
    dias  = int(args.get("dias", 30))
    rows = (await db.execute(text("""
        SELECT vds.data,
               ROUND(vds.km_rodados::numeric, 1)  AS km,
               vds.max_velocidade,
               vds.qtd_excesso_vel
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id              = :cid
          AND  REPLACE(v.placa,' ','') = :placa
          AND  vds.data               >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data               <  CURRENT_DATE
        ORDER BY vds.data DESC
        LIMIT 30
    """), {"cid": client_id, "placa": placa, "dias": dias})).fetchall()

    if not rows:
        return {"tipo": "historico_km_dia", "placa": placa, "encontrado": False}

    return {
        "tipo": "historico_km_dia",
        "placa": placa,
        "periodo_dias": dias,
        "encontrado": True,
        "dias": [
            {
                "data": str(r.data),
                "km": float(r.km or 0),
                "vel_max": int(r.max_velocidade or 0),
                "excessos": int(r.qtd_excesso_vel or 0),
            }
            for r in rows
        ],
    }


async def _resumo_diario_veiculo(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))
    dias  = int(args.get("dias", 1))
    row = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa)  AS apelido,
               vds.data,
               ROUND(vds.km_rodados::numeric, 1)        AS km,
               vds.tempo_movimento_min,
               vds.tempo_parado_min,
               vds.tempo_ocioso_min,
               vds.tempo_desligado_min,
               vds.max_velocidade,
               vds.qtd_excesso_vel,
               vds.qtd_ignicao_ligada,
               vds.primeira_ignicao,
               vds.ultima_ignicao_deslig,
               vds.endereco_inicio,
               vds.endereco_fim
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id              = :cid
          AND  REPLACE(v.placa,' ','') = :placa
          AND  vds.data               = CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
    """), {"cid": client_id, "placa": placa, "dias": dias})).fetchone()

    if not row:
        return {"tipo": "resumo_diario", "placa": placa, "encontrado": False}

    def _fmt(m):
        if not m:
            return "0min"
        h, mn = divmod(int(m), 60)
        return f"{h}h{mn:02d}min" if h else f"{mn}min"

    return {
        "tipo": "resumo_diario",
        "placa": row.placa,
        "apelido": row.apelido,
        "data": str(row.data),
        "encontrado": True,
        "km": float(row.km or 0),
        "movimento_fmt": _fmt(row.tempo_movimento_min),
        "parado_fmt": _fmt(row.tempo_parado_min),
        "ocioso_fmt": _fmt(row.tempo_ocioso_min),
        "desligado_fmt": _fmt(row.tempo_desligado_min),
        "vel_max_kmh": int(row.max_velocidade or 0),
        "excessos_vel": int(row.qtd_excesso_vel or 0),
        "ignicoes": int(row.qtd_ignicao_ligada or 0),
        "primeira_ignicao": str(row.primeira_ignicao) if row.primeira_ignicao else None,
        "ultima_desligado": str(row.ultima_ignicao_deslig) if row.ultima_ignicao_deslig else None,
        "endereco_inicio": row.endereco_inicio,
        "endereco_fim": row.endereco_fim,
    }


async def _conducao_agressiva_frota(args: dict, db: AsyncSession, client_id: int) -> dict:
    dias = int(args.get("dias", 7))
    rows = (await db.execute(text("""
        SELECT placa,
               COUNT(*)                                                             AS total,
               SUM(CASE WHEN subtipo ILIKE '%Aceler%' THEN 1 ELSE 0 END)           AS acel,
               SUM(CASE WHEN subtipo ILIKE '%Frenagem%' OR subtipo ILIKE '%Brusca%'
                         AND subtipo NOT ILIKE '%Aceler%' AND subtipo NOT ILIKE '%Curva%'
                    THEN 1 ELSE 0 END)                                              AS fren,
               SUM(CASE WHEN subtipo ILIKE '%Curva%' THEN 1 ELSE 0 END)            AS curva,
               SUM(CASE WHEN subtipo ILIKE '%Impr%'  THEN 1 ELSE 0 END)            AS improprio
        FROM   ocorrencias
        WHERE  client_id   = :cid
          AND  tipo        = 'conducao_agressiva'
          AND  ocorreu_em >= NOW() - CAST(:dias AS INT) * INTERVAL '1 day'
        GROUP BY placa
        HAVING COUNT(*) > 0
        ORDER BY total DESC
        LIMIT 10
    """), {"cid": client_id, "dias": dias})).fetchall()

    return {
        "tipo": "conducao_agressiva",
        "periodo_dias": dias,
        "ranking": [
            {
                "pos": i + 1,
                "placa": r.placa,
                "total": int(r.total),
                "acel_brusca": int(r.acel),
                "frenagem_brusca": int(r.fren),
                "curva_brusca": int(r.curva),
                "movimento_improprio": int(r.improprio),
            }
            for i, r in enumerate(rows)
        ],
    }


async def _desempenho_frota_periodo(args: dict, db: AsyncSession, client_id: int) -> dict:
    dias = int(args.get("dias", 7))
    row = (await db.execute(text("""
        SELECT COUNT(DISTINCT v.id)                      AS veiculos_ativos,
               ROUND(SUM(vds.km_rodados)::numeric, 1)   AS km_total,
               SUM(vds.tempo_movimento_min)              AS mov_total_min,
               SUM(vds.tempo_ocioso_min)                 AS ocioso_total_min,
               SUM(vds.qtd_excesso_vel)                  AS excessos_total,
               MAX(vds.max_velocidade)                   AS vel_maxima,
               COUNT(DISTINCT vds.data)                  AS dias_com_dados
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id = :cid
          AND  v.ativo     = true
          AND  vds.data   >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data   <  CURRENT_DATE
    """), {"cid": client_id, "dias": dias})).fetchone()

    if not row or not row.km_total:
        return {"tipo": "desempenho_periodo", "periodo_dias": dias, "disponivel": False}

    def _fmt(m):
        if not m:
            return "0min"
        h, mn = divmod(int(m), 60)
        return f"{h}h{mn:02d}min"

    return {
        "tipo": "desempenho_periodo",
        "periodo_dias": dias,
        "disponivel": True,
        "dias_com_dados": int(row.dias_com_dados or 0),
        "veiculos_com_dados": int(row.veiculos_ativos or 0),
        "km_total": float(row.km_total or 0),
        "movimento_fmt": _fmt(row.mov_total_min),
        "ocioso_fmt": _fmt(row.ocioso_total_min),
        "excessos_total": int(row.excessos_total or 0),
        "vel_maxima_kmh": int(row.vel_maxima or 0),
    }



async def _ocorrencias_veiculo(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))
    dias  = int(args.get("dias", 7))
    rows = (await db.execute(text("""
        SELECT tipo, subtipo, velocidade, endereco, ocorreu_em
        FROM   ocorrencias
        WHERE  client_id                  = :cid
          AND  REPLACE(placa,' ','')     = :placa
          AND  tipo                      != 'motorista'
          AND  ocorreu_em               >= NOW() - CAST(:dias AS INT) * INTERVAL '1 day'
        ORDER BY ocorreu_em DESC
        LIMIT 20
    """), {"cid": client_id, "placa": placa, "dias": dias})).fetchall()

    if not rows:
        return {"tipo": "ocorrencias_veiculo", "placa": placa, "periodo_dias": dias, "encontrado": False}

    return {
        "tipo": "ocorrencias_veiculo",
        "placa": placa,
        "periodo_dias": dias,
        "encontrado": True,
        "total": len(rows),
        "eventos": [
            {
                "tipo": r.tipo,
                "subtipo": r.subtipo,
                "velocidade_kmh": r.velocidade,
                "endereco": r.endereco,
                "quando": r.ocorreu_em.strftime("%d/%m %H:%M") if r.ocorreu_em else None,
            }
            for r in rows
        ],
    }


async def _paradas_veiculo_dia(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))
    dias  = int(args.get("dias", 1))
    rows = (await db.execute(text("""
        SELECT p.endereco, p.coletado_em, p.bateria
        FROM   positions p
        JOIN   vehicles v ON v.id = p.vehicle_id
        WHERE  v.client_id              = :cid
          AND  REPLACE(v.placa,' ','') = :placa
          AND  p.tipo_evento            = 'Parado'
          AND  p.coletado_em           >= NOW() - CAST(:dias AS INT) * INTERVAL '1 day'
        ORDER BY p.coletado_em DESC
        LIMIT 20
    """), {"cid": client_id, "placa": placa, "dias": dias})).fetchall()

    if not rows:
        return {"tipo": "paradas_veiculo", "placa": placa, "periodo_dias": dias, "encontrado": False}

    return {
        "tipo": "paradas_veiculo",
        "placa": placa,
        "periodo_dias": dias,
        "encontrado": True,
        "total_paradas": len(rows),
        "paradas": [
            {
                "endereco": r.endereco,
                "quando": r.coletado_em.strftime("%d/%m %H:%M") if r.coletado_em else None,
            }
            for r in rows
        ],
    }


async def _origem_destino_veiculo(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))
    dias  = int(args.get("dias", 3))
    rows = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa)  AS apelido,
               vds.data,
               vds.km_rodados,
               vds.primeira_ignicao,
               vds.ultima_ignicao_deslig,
               vds.endereco_inicio,
               vds.endereco_fim
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id              = :cid
          AND  REPLACE(v.placa,' ','') = :placa
          AND  vds.data               >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data               <  CURRENT_DATE
        ORDER BY vds.data DESC
        LIMIT 7
    """), {"cid": client_id, "placa": placa, "dias": dias})).fetchall()

    if not rows:
        return {"tipo": "origem_destino", "placa": placa, "encontrado": False}

    return {
        "tipo": "origem_destino",
        "placa": rows[0].placa,
        "apelido": rows[0].apelido,
        "encontrado": True,
        "dias": [
            {
                "data": str(r.data),
                "km": float(r.km_rodados or 0),
                "saiu_as": str(r.primeira_ignicao) if r.primeira_ignicao else None,
                "voltou_as": str(r.ultima_ignicao_deslig) if r.ultima_ignicao_deslig else None,
                "saiu_de": r.endereco_inicio,
                "voltou_para": r.endereco_fim,
            }
            for r in rows
        ],
    }


async def _ranking_velocidade_maxima_frota(args: dict, db: AsyncSession, client_id: int) -> dict:
    dias = int(args.get("dias", 7))
    rows = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa)  AS apelido,
               MAX(vds.max_velocidade)                  AS vel_max,
               SUM(vds.qtd_excesso_vel)                 AS total_excessos
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id = :cid
          AND  v.ativo     = true
          AND  vds.data   >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data   <  CURRENT_DATE
          AND  vds.max_velocidade > 0
        GROUP BY v.id, v.placa, v.apelido
        ORDER BY vel_max DESC
        LIMIT 10
    """), {"cid": client_id, "dias": dias})).fetchall()

    return {
        "tipo": "ranking_velocidade_maxima",
        "periodo_dias": dias,
        "ranking": [
            {
                "pos": i + 1,
                "placa": r.placa,
                "apelido": r.apelido,
                "vel_max_kmh": int(r.vel_max or 0),
                "total_excessos": int(r.total_excessos or 0),
            }
            for i, r in enumerate(rows)
        ],
    }


async def _emergencias_frota(args: dict, db: AsyncSession, client_id: int) -> dict:
    dias = int(args.get("dias", 7))
    rows = (await db.execute(text("""
        SELECT placa, subtipo, endereco, ocorreu_em
        FROM   ocorrencias
        WHERE  client_id   = :cid
          AND  tipo        = 'emergencia'
          AND  ocorreu_em >= NOW() - CAST(:dias AS INT) * INTERVAL '1 day'
        ORDER BY ocorreu_em DESC
        LIMIT 20
    """), {"cid": client_id, "dias": dias})).fetchall()

    return {
        "tipo": "emergencias",
        "periodo_dias": dias,
        "total": len(rows),
        "eventos": [
            {
                "placa": r.placa,
                "subtipo": r.subtipo,
                "endereco": r.endereco,
                "quando": r.ocorreu_em.strftime("%d/%m %H:%M") if r.ocorreu_em else None,
            }
            for r in rows
        ],
    }


async def _horario_operacao_veiculo(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))
    dias  = int(args.get("dias", 1))
    rows = (await db.execute(text("""
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa)  AS apelido,
               vds.data,
               vds.primeira_ignicao,
               vds.ultima_ignicao_deslig,
               vds.qtd_ignicao_ligada,
               ROUND(vds.km_rodados::numeric, 1)        AS km,
               vds.tempo_movimento_min,
               vds.tempo_desligado_min
        FROM   vehicles v
        JOIN   vehicle_daily_summary vds ON vds.vehicle_id = v.id
        WHERE  v.client_id              = :cid
          AND  REPLACE(v.placa,' ','') = :placa
          AND  vds.data               >= CURRENT_DATE - CAST(:dias AS INT) * INTERVAL '1 day'
          AND  vds.data               <  CURRENT_DATE
        ORDER BY vds.data DESC
        LIMIT 7
    """), {"cid": client_id, "placa": placa, "dias": dias})).fetchall()

    if not rows:
        return {"tipo": "horario_operacao", "placa": placa, "encontrado": False}

    def _fmt(m):
        if not m:
            return "0min"
        h, mn = divmod(int(m), 60)
        return f"{h}h{mn:02d}min" if h else f"{mn}min"

    return {
        "tipo": "horario_operacao",
        "placa": rows[0].placa,
        "apelido": rows[0].apelido,
        "encontrado": True,
        "dias": [
            {
                "data": str(r.data),
                "primeira_ignicao": str(r.primeira_ignicao) if r.primeira_ignicao else None,
                "ultima_ignicao": str(r.ultima_ignicao_deslig) if r.ultima_ignicao_deslig else None,
                "qtd_ignicoes": int(r.qtd_ignicao_ligada or 0),
                "km": float(r.km or 0),
                "movimento_fmt": _fmt(r.tempo_movimento_min),
                "desligado_fmt": _fmt(r.tempo_desligado_min),
            }
            for r in rows
        ],
    }


async def _bateria_baixa_frota(args: dict, db: AsyncSession, client_id: int) -> dict:
    rows = (await db.execute(text("""
        WITH ultima AS (
            SELECT DISTINCT ON (p.vehicle_id)
                   p.vehicle_id, p.bateria, p.coletado_em
            FROM   positions p
            JOIN   vehicles v ON v.id = p.vehicle_id
            WHERE  v.client_id = :cid
              AND  v.ativo = true
              AND  p.bateria IS NOT NULL
              AND  p.coletado_em >= now() - interval '7 days'
            ORDER BY p.vehicle_id, p.coletado_em DESC
        )
        SELECT v.placa,
               COALESCE(NULLIF(v.apelido,''), v.placa)  AS apelido,
               u.bateria,
               u.coletado_em AS atualizado_em
        FROM   ultima u
        JOIN   vehicles v ON v.id = u.vehicle_id
        WHERE  u.bateria < 12.0
        ORDER BY u.bateria ASC
        LIMIT 20
    """), {"cid": client_id})).fetchall()

    # 0V não é "bateria fraca" comum -- é ausência de leitura, que o cliente
    # confirmou (2026-07-15) ser evento crítico: normalmente indica remoção
    # do equipamento ou da própria bateria do veículo, não desgaste gradual.
    # Separado do resto pra não diluir o alerta mais grave dentro de uma
    # lista genérica de "bateria fraca".
    #
    # FONTE TROCADA em 2026-07-29: lia vehicle_current_status.bateria, que
    # está em 0.00 para 112 de 112 veículos da XOMV — a WESO não devolve esse
    # campo no UltimaPosicao (só no histórico, onde se chama "bat"). O alerta
    # de remoção disparava para a frota inteira, todo dia. Agora lê a última
    # leitura real dos últimos 7 dias em positions; a regra de negócio acima
    # continua valendo, aplicada a um valor que significa alguma coisa.
    sem_leitura = [r for r in rows if float(r.bateria) == 0.0]
    fraca       = [r for r in rows if float(r.bateria) > 0.0]

    def _fmt(r):
        return {
            "placa": r.placa,
            "apelido": r.apelido,
            "bateria_v": float(r.bateria),
            "atualizado": r.atualizado_em.strftime("%d/%m %H:%M") if r.atualizado_em else None,
        }

    return {
        "tipo": "bateria_baixa",
        "total": len(rows),
        "total_sem_leitura": len(sem_leitura),
        "aviso_sem_leitura": "0V não é bateria fraca comum -- é ausência de leitura, geralmente indica remoção do rastreador ou da bateria do veículo. Tratar como evento crítico, não como manutenção de rotina.",
        "veiculos_sem_leitura": [_fmt(r) for r in sem_leitura],
        "veiculos_bateria_fraca": [_fmt(r) for r in fraca],
    }

async def _buscar_veiculos_avancado(args: dict, db: AsyncSession, client_id: int) -> dict:
    """Busca flexível no histórico de posições: local (rua/bairro/cidade)
    e/ou velocidade mínima e/ou intervalo de datas e/ou placa. Generaliza a
    antiga busca_veiculos_por_endereco (2026-07-15) pra cobrir combinações
    que o catálogo fixo não previa — cidade inteira, range de dias, excesso
    de velocidade da frota toda numa data. Requer idx_positions_endereco_trgm
    (pg_trgm) pra ILIKE não fazer seq scan em positions (761k+ linhas).
    Agrupa pings em "sessões de visita" (gap > 15min = nova sessão) em vez
    de listar ping a ping."""
    local          = (args.get("local") or "").strip()
    placa          = _norm(args["placa"]) if args.get("placa") else None
    velocidade_min = args.get("velocidade_min")

    if not local and velocidade_min is None and not placa:
        return {"tipo": "busca_avancada", "encontrado": False, "erro": "sem_criterio_de_busca"}

    hoje = date.today()
    data_inicio_str = (args.get("data_inicio") or "").strip()
    data_fim_str    = (args.get("data_fim") or "").strip()

    # Sem data, o default era HOJE — o que transformava "esse veículo já
    # passou nessa rua?" numa busca de um dia só e devolvia zero como se
    # fosse "nunca". Default passa a ser a janela padrão de JANELA_DIAS.
    if not data_inicio_str and not data_fim_str:
        data_fim    = hoje
        data_inicio = hoje - timedelta(days=JANELA_DIAS - 1)
    else:
        try:
            data_inicio = datetime.strptime(data_inicio_str, "%Y-%m-%d").date() if data_inicio_str else hoje
        except ValueError:
            data_inicio = hoje
        try:
            data_fim = datetime.strptime(data_fim_str, "%Y-%m-%d").date() if data_fim_str else data_inicio
        except ValueError:
            data_fim = data_inicio
    if data_fim < data_inicio:
        data_inicio, data_fim = data_fim, data_inicio

    # Teto de JANELA_DIAS por chamada: limita o custo da varredura em
    # positions (2,4M linhas) e mantém a resposta dentro do orçamento de
    # tokens. Períodos maiores são atendidos por chamadas sucessivas — o
    # flag janela_limitada avisa o modelo pra não concluir "em todo o
    # período" a partir de um recorte.
    janela_limitada = False
    periodo_pedido = None
    if (data_fim - data_inicio).days + 1 > JANELA_DIAS:
        periodo_pedido = (data_inicio.strftime("%d/%m/%Y"), data_fim.strftime("%d/%m/%Y"))
        data_inicio = data_fim - timedelta(days=JANELA_DIAS - 1)
        janela_limitada = True

    inicio = datetime.combine(data_inicio, datetime.min.time())
    fim    = datetime.combine(data_fim, datetime.min.time()) + timedelta(days=1)

    condicoes = ["v.client_id = :cid", "p.coletado_em >= :inicio", "p.coletado_em < :fim"]
    params: dict = {"cid": client_id, "inicio": inicio, "fim": fim}

    if placa:
        condicoes.append("REPLACE(v.placa,' ','') = :placa")
        params["placa"] = placa

    # Local: texto OU proximidade, na mesma consulta.
    #
    # O texto casa contra "Logradouro, Cidade, Estado, Brasil" — some com
    # número, bairro e CEP. A coordenada não: está em 100% dos registros e
    # não depende de grafia. Quando o termo carrega qualquer parte que o
    # endereço gravado não tem, geocodifica e une por raio, senão o cliente
    # recebe "nunca esteve lá" para um lugar por onde o veículo passou.
    # Requer idx_positions_geog (GiST) — sem ele são ~2,7s por consulta.
    geo = None
    if local:
        termo_texto = _termo_para_texto(local)
        params["local"] = f"%{termo_texto}%"
        if _local_suspeito(local):
            try:
                geo = await geocode_para_busca(local)
            except Exception as exc:
                logger.warning("busca_avancada: geocodificação falhou (%s)", exc)
                geo = None
        # f_unaccent nos DOIS lados: "Braganca" tem que achar "Bragança".
        # Sem isso o termo sem acento voltava zero e a IA reportava ausência —
        # o mesmo erro de 28/07 em outra roupa. Indexado por
        # idx_positions_endereco_unaccent_trgm (45ms); usar unaccent() cru
        # aqui derrubaria o índice, porque unaccent é STABLE e não IMMUTABLE.
        cond_texto = "f_unaccent(p.endereco) ILIKE f_unaccent(:local)"
        if geo:
            condicoes.append(
                f"({cond_texto} OR ST_DWithin("
                " ST_SetSRID(ST_MakePoint(p.longitude::float8, p.latitude::float8),4326)::geography,"
                " ST_SetSRID(ST_MakePoint(:g_lon, :g_lat),4326)::geography, :g_raio))"
            )
            params.update({"g_lon": geo["lon"], "g_lat": geo["lat"], "g_raio": geo["raio_m"]})
        else:
            condicoes.append(cond_texto)
    if velocidade_min is not None:
        try:
            params["vel_min"] = int(velocidade_min)
            condicoes.append("p.velocidade >= :vel_min")
        except (ValueError, TypeError):
            pass

    where_sql = " AND ".join(condicoes)
    rows = (await db.execute(text(f"""
        WITH dados AS (
            SELECT v.placa,
                   COALESCE(NULLIF(v.apelido,''), v.placa) AS apelido,
                   p.coletado_em, p.motorista, p.endereco, p.velocidade,
                   p.coletado_em - LAG(p.coletado_em)
                       OVER (PARTITION BY v.placa ORDER BY p.coletado_em) AS gap
            FROM   positions p
            JOIN   vehicles v ON v.id = p.vehicle_id
            WHERE  {where_sql}
        ),
        marcado AS (
            SELECT *, SUM(CASE WHEN gap IS NULL OR gap > INTERVAL '15 min' THEN 1 ELSE 0 END)
                       OVER (PARTITION BY placa ORDER BY coletado_em) AS sessao
            FROM dados
        )
        SELECT placa, apelido,
               MIN(coletado_em) AS inicio, MAX(coletado_em) AS fim,
               MAX(velocidade) AS vel_max_sessao,
               string_agg(DISTINCT NULLIF(motorista,''), ', ') AS motorista,
               (array_agg(endereco ORDER BY coletado_em))[1] AS endereco_ref
        FROM marcado
        GROUP BY placa, apelido, sessao
        ORDER BY inicio
        LIMIT 60
    """), params)).fetchall()

    base = {
        "tipo": "busca_avancada",
        "local_buscado": local or None,
        "velocidade_min_buscada": velocidade_min,
        "placa_buscada": placa,
        "data_inicio": data_inicio.strftime("%d/%m/%Y"),
        "data_fim": data_fim.strftime("%d/%m/%Y"),
        "janela_dias": JANELA_DIAS,
    }
    if geo:
        # Sinaliza que a busca foi por proximidade além do texto. O modelo NÃO
        # deve explicar isso ao cliente (regra de conduta no schema_map) — serve
        # para ele saber que o resultado cobre a região, não só a grafia exata.
        base["busca_por_proximidade"] = {"raio_m": geo["raio_m"], "tipo": geo["tipo"]}
    if janela_limitada:
        base["janela_limitada"] = True
        base["periodo_pedido"] = {"de": periodo_pedido[0], "ate": periodo_pedido[1]}

    if not rows:
        base["encontrado"] = False
        # Zero resultados tem causas MUITO diferentes e o modelo não distingue
        # sozinho. Com a busca por proximidade ativa (geo), um zero é forte:
        # nem o texto nem o raio acharam nada. Sem ela, pode ser só formato do
        # termo — e aí afirmar ausência é o erro de 28/07. Ver schema_map.py.
        if local and not geo and _local_suspeito(local):
            base["motivo"] = "termo_nao_reconhecido"
            base["dica"] = (
                "Não foi possível localizar esse endereço no mapa e o termo tem número, "
                "bairro ou CEP, que não constam no histórico. Refaça a busca com apenas "
                "o nome da rua ou apenas a cidade. NÃO conclua que o veículo não esteve "
                "no local."
            )
        else:
            base["motivo"] = "sem_ocorrencia_na_janela"
        return base

    base["encontrado"] = True
    base["total_veiculos"] = len({r.placa for r in rows})
    base["total_passagens"] = len(rows)

    # Buscas de tráfego intenso ou período longo podem gerar dezenas de
    # passagens — acima de 15, resume por placa (1a/última passagem +
    # velocidade máxima) em vez de listar cada sessão, senão a resposta
    # final estoura o orçamento de tokens e vem incompleta.
    if len(rows) > 15:
        por_placa: dict[str, dict] = {}
        for r in rows:
            p = por_placa.setdefault(r.placa, {
                "placa": r.placa, "apelido": r.apelido,
                "primeira": r.inicio, "ultima": r.fim,
                "vel_max": r.vel_max_sessao or 0, "qtd_passagens": 0,
            })
            p["primeira"] = min(p["primeira"], r.inicio)
            p["ultima"] = max(p["ultima"], r.fim)
            p["vel_max"] = max(p["vel_max"], r.vel_max_sessao or 0)
            p["qtd_passagens"] += 1
        base["resumido_por_placa"] = True
        base["veiculos"] = [
            {
                "placa": v["placa"], "apelido": v["apelido"],
                "primeira_passagem": v["primeira"].strftime("%d/%m %H:%M"),
                "ultima_passagem": v["ultima"].strftime("%d/%m %H:%M"),
                "vel_max_kmh": int(v["vel_max"]),
                "qtd_passagens": v["qtd_passagens"],
            }
            for v in por_placa.values()
        ]
        return base

    base["resumido_por_placa"] = False
    base["passagens"] = [
        {
            "placa": r.placa,
            "apelido": r.apelido,
            "inicio": r.inicio.strftime("%d/%m %H:%M"),
            "fim": r.fim.strftime("%d/%m %H:%M"),
            "vel_max_kmh": int(r.vel_max_sessao or 0),
            "endereco": r.endereco_ref,
            "motorista": r.motorista or None,
        }
        for r in rows
    ]
    return base


# ── Mapeamento ────────────────────────────────────────────────────────────────



# ── Cercas virtuais (Etapa 31) ──────────────────────────────────────────────

async def _cercas_veiculo(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))
    rows = (await db.execute(text("""
        SELECT c.nome, c.raio_m, c.ativo
        FROM   cerca_veiculos cv
        JOIN   cercas   c ON c.id = cv.cerca_id
        JOIN   vehicles v ON v.id = cv.vehicle_id
        WHERE  v.client_id              = :cid
          AND  REPLACE(v.placa,' ','') = :placa
        ORDER BY c.nome
    """), {"cid": client_id, "placa": placa})).fetchall()

    return {
        "tipo": "cercas_veiculo",
        "placa": placa,
        "cercas": [{"nome": r.nome, "raio_m": r.raio_m, "ativo": r.ativo} for r in rows],
    }


async def _eventos_cerca_periodo(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa      = _norm(args["placa"]) if args.get("placa") else None
    cerca_nome = args.get("cerca_nome")
    dias       = int(args.get("dias", 7))

    condicoes = ["v.client_id = :cid", "ce.criado_em >= NOW() - CAST(:dias AS INT) * INTERVAL '1 day'"]
    params: dict = {"cid": client_id, "dias": dias}
    if placa:
        condicoes.append("REPLACE(v.placa,' ','') = :placa")
        params["placa"] = placa
    if cerca_nome:
        condicoes.append("c.nome ILIKE :cerca_nome")
        params["cerca_nome"] = f"%{cerca_nome}%"

    rows = (await db.execute(text(f"""
        SELECT v.placa, c.nome AS cerca_nome, ce.tipo, ce.criado_em
        FROM   cerca_eventos ce
        JOIN   cercas   c ON c.id = ce.cerca_id
        JOIN   vehicles v ON v.id = ce.vehicle_id
        WHERE  {' AND '.join(condicoes)}
        ORDER  BY ce.criado_em DESC
        LIMIT  50
    """), params)).fetchall()

    return {
        "tipo": "eventos_cerca_periodo",
        "periodo_dias": dias,
        "eventos": [
            {"placa": r.placa, "cerca": r.cerca_nome, "evento": r.tipo,
             "quando": r.criado_em.isoformat() if r.criado_em else None}
            for r in rows
        ],
    }


async def _veiculos_violaram_cerca(args: dict, db: AsyncSession, client_id: int) -> dict:
    cerca_nome = args.get("cerca_nome", "")
    dias       = int(args.get("dias", 7))

    rows = (await db.execute(text("""
        SELECT DISTINCT v.placa, COALESCE(NULLIF(v.apelido,''), v.placa) AS apelido
        FROM   cerca_eventos ce
        JOIN   cercas   c ON c.id = ce.cerca_id
        JOIN   vehicles v ON v.id = ce.vehicle_id
        WHERE  v.client_id  = :cid
          AND  c.nome ILIKE :cerca_nome
          AND  ce.criado_em >= NOW() - CAST(:dias AS INT) * INTERVAL '1 day'
        ORDER  BY v.placa
    """), {"cid": client_id, "cerca_nome": f"%{cerca_nome}%", "dias": dias})).fetchall()

    return {
        "tipo": "veiculos_violaram_cerca",
        "cerca_nome": cerca_nome,
        "periodo_dias": dias,
        "veiculos": [{"placa": r.placa, "apelido": r.apelido} for r in rows],
    }


async def _veiculo_dentro_cerca_agora(args: dict, db: AsyncSession, client_id: int) -> dict:
    placa = _norm(args.get("placa", ""))

    rows = (await db.execute(text("""
        SELECT DISTINCT ON (c.id) c.nome, ce.tipo
        FROM   cerca_veiculos cv
        JOIN   cercas   c ON c.id = cv.cerca_id AND c.ativo = true
        JOIN   vehicles v ON v.id = cv.vehicle_id
        LEFT JOIN cerca_eventos ce
               ON ce.cerca_id = c.id AND ce.vehicle_id = cv.vehicle_id
        WHERE  v.client_id              = :cid
          AND  REPLACE(v.placa,' ','') = :placa
        ORDER  BY c.id, ce.criado_em DESC
    """), {"cid": client_id, "placa": placa})).fetchall()

    return {
        "tipo": "veiculo_dentro_cerca_agora",
        "placa": placa,
        "status_por_cerca": [
            {"cerca": r.nome, "dentro": r.tipo == "entrada"} for r in rows
        ],
    }


_HANDLERS = {
    "ranking_km_periodo":        _ranking_km,
    "ranking_ociosidade_periodo": _ranking_ociosidade,
    "ranking_excessos_periodo":  _ranking_excessos,
    "km_veiculo_periodo":        _km_veiculo_periodo,
    "veiculos_sem_uso":          _veiculos_sem_uso,
    "tempo_movimento_veiculo":   _tempo_movimento_veiculo,
    "velocidade_maxima_periodo": _velocidade_maxima,
    "resumo_frota_ontem":        _resumo_frota_ontem,
    "historico_km_veiculo_dia":   _historico_km_veiculo_dia,
    "resumo_diario_veiculo":      _resumo_diario_veiculo,
    "conducao_agressiva_frota":   _conducao_agressiva_frota,
    "desempenho_frota_periodo":   _desempenho_frota_periodo,
    "ocorrencias_veiculo":              _ocorrencias_veiculo,
    "paradas_veiculo_dia":              _paradas_veiculo_dia,
    "origem_destino_veiculo":           _origem_destino_veiculo,
    "ranking_velocidade_maxima_frota":  _ranking_velocidade_maxima_frota,
    "emergencias_frota":                _emergencias_frota,
    "horario_operacao_veiculo":         _horario_operacao_veiculo,
    "bateria_baixa_frota":              _bateria_baixa_frota,
    "buscar_veiculos_avancado":         _buscar_veiculos_avancado,
    "cercas_veiculo":                   _cercas_veiculo,
    "eventos_cerca_periodo":            _eventos_cerca_periodo,
    "veiculos_violaram_cerca":          _veiculos_violaram_cerca,
    "veiculo_dentro_cerca_agora":       _veiculo_dentro_cerca_agora,
}
