"""
Query Router — resolvers e helpers de extração usados pelo gateway.

Cascata L0/L1/L2a/L2b por regex removida em 2026-07-15 (causava colisão de
trigger — ex: "quantos veículos em Campinas" batia cego no gatilho de total
da frota, ignorando o qualificador). Roteamento agora é 100% decidido pelo
DeepSeek via function calling em services/llm/gateway.py — este módulo só
fornece: RESOLVERS (respostas 0-custo a partir do contexto já em cache,
usadas quando o DeepSeek escolhe uma dessas funções) e os helpers de
extração de placa/dias, usados como fallback quando o DeepSeek não passa
esses parâmetros explicitamente.
"""
import re
import logging
from sqlalchemy.ext.asyncio import AsyncSession


def _norm_pt(s: str) -> str:
    """Remove acentos para matching de triggers case-insensitive."""
    import unicodedata
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode("ascii").lower()


logger = logging.getLogger(__name__)

# ── Extração de entidades ─────────────────────────────────────────────────────

_PLACA_RE = re.compile(
    r'\b([A-Z]{3})[\-\s]?([0-9][A-Z0-9][0-9]{2})\b',
    re.IGNORECASE,
)

_DIAS_MAP = [
    (["ontem"],                                                      1),
    (["essa semana", "esta semana", "7 dias", "últimos 7"],          7),
    (["15 dias", "últimos 15"],                                     15),
    (["esse mês", "este mês", "30 dias", "últimos 30", "mês"],      30),
]


def _extrair_placa(pergunta: str, veiculos: list) -> str | None:
    m = _PLACA_RE.search(pergunta)
    if m:
        return (m.group(1) + m.group(2)).upper()
    p = pergunta.lower()
    for v in veiculos:
        apelido = (v.get("apelido") or "").strip().lower()
        if apelido and len(apelido) > 2 and apelido in p:
            return v["placa"]
    return None


def _extrair_dias(pergunta: str) -> int:
    p = pergunta.lower()
    for termos, dias in _DIAS_MAP:
        if any(t in p for t in termos):
            return dias
    m = re.search(r'(\d+)\s*dias?', p)
    if m:
        return min(int(m.group(1)), 90)
    return 7


# ── Helpers ───────────────────────────────────────────────────────────────────

def _fmt_min(minutos: int | None) -> str:
    if not minutos:
        return "0min"
    h, m = divmod(int(minutos), 60)
    return f"{h}h{m:02d}min" if h else f"{m}min"


def _nome_v(v: dict) -> str:
    apelido = (v.get("apelido") or "").strip()
    if apelido and apelido != v["placa"]:
        return f"{v['placa']} ({apelido})"
    return v["placa"]


def _get_veiculo(ctx: dict, placa: str) -> dict | None:
    if not placa:
        return None
    p = placa.upper().replace("-", "").replace(" ", "")
    for v in ctx.get("veiculos", []):
        if v["placa"].upper().replace("-", "").replace(" ", "") == p:
            return v
    return None


# ── Resolvers Layer 0 ────────────────────────────────────────────────────────

def _resolve_total_veiculos(ctx: dict, **_) -> str:
    t = ctx.get("resumo_frota", {}).get("total_veiculos", 0)
    return f"A frota possui {t} veículo{'s' if t != 1 else ''} cadastrado{'s' if t != 1 else ''}."


def _resolve_contagem_em_movimento(ctx: dict, **_) -> str:
    r = ctx.get("resumo_frota", {})
    n = r.get("em_movimento", 0)
    t = r.get("total_veiculos", 0)
    return f"{n} de {t} veículo{'s' if t != 1 else ''} em movimento agora."


def _resolve_contagem_parados(ctx: dict, **_) -> str:
    r = ctx.get("resumo_frota", {})
    on  = r.get("parados_motor_ligado", 0)
    off = r.get("parados_motor_desligado", 0)
    total = on + off
    partes = []
    if on:  partes.append(f"{on} com motor ligado")
    if off: partes.append(f"{off} com motor desligado")
    det = f" ({', '.join(partes)})" if partes else ""
    return f"{total} veículo{'s' if total != 1 else ''} parado{'s' if total != 1 else ''} agora{det}."


def _resolve_motor_ligado_parado(ctx: dict, **_) -> str:
    n = ctx.get("resumo_frota", {}).get("parados_motor_ligado", 0)
    if n == 0:
        return "Nenhum veículo está parado com motor ligado no momento."
    vs = [v for v in ctx.get("veiculos", [])
          if v.get("agora", {}).get("status") == "parado com motor ligado"]
    placas = ", ".join(_nome_v(v) for v in vs[:10])
    suf = f" e mais {n - 10}" if n > 10 else ""
    return f"{n} veículo{'s' if n != 1 else ''} parado{'s' if n != 1 else ''} com motor ligado: {placas}{suf}."


def _resolve_lista_veiculos(ctx: dict, **_) -> str:
    vs = ctx.get("veiculos", [])
    if not vs:
        return "Nenhum veículo cadastrado na frota."
    linhas = [f"Frota — {len(vs)} veículo{'s' if len(vs) != 1 else ''}:"]
    for v in vs:
        status = v.get("agora", {}).get("status", "sem dados")
        linhas.append(f"• {_nome_v(v)} — {status}")
    return "\n".join(linhas)


def _resolve_lista_em_movimento(ctx: dict, **_) -> str:
    vs = [v for v in ctx.get("veiculos", [])
          if v.get("agora", {}).get("status") == "em movimento"]
    if not vs:
        return "Nenhum veículo em movimento no momento."
    linhas = [f"{len(vs)} em movimento:"]
    for v in vs:
        ag = v.get("agora", {})
        vel   = ag.get("velocidade_kmh", 0)
        local = ag.get("local", "")
        linhas.append(f"• {_nome_v(v)} — {vel} km/h | {local}")
    return "\n".join(linhas)


def _resolve_lista_parados(ctx: dict, **_) -> str:
    vs = [v for v in ctx.get("veiculos", [])
          if v.get("agora", {}).get("status", "").startswith("parado")]
    if not vs:
        return "Nenhum veículo parado no momento."
    linhas = [f"{len(vs)} parados:"]
    for v in vs[:15]:
        ag  = v.get("agora", {})
        pm  = ag.get("parado_ha_min")
        det = f" há {_fmt_min(pm)}" if pm else ""
        linhas.append(f"• {_nome_v(v)} — {ag.get('status', '')}{det}")
    if len(vs) > 15:
        linhas.append(f"... e mais {len(vs) - 15}")
    return "\n".join(linhas)


def _resolve_localizacao_veiculo(ctx: dict, placa: str = None, **_) -> str:
    v = _get_veiculo(ctx, placa)
    if not v:
        return f"Veículo {placa} não encontrado nesta frota." if placa else "Informe a placa do veículo."
    ag = v.get("agora", {})
    if not ag:
        return f"{_nome_v(v)} sem dados de posição no momento."
    local = ag.get("local", "desconhecido")
    pm    = ag.get("parado_ha_min")
    mot   = ag.get("motorista", "")
    upd   = ag.get("atualizado_em", "")
    status = ag.get("status", "")
    resp = f"{_nome_v(v)} está em: {local}"
    if pm:
        resp += f" — parado há {_fmt_min(pm)}"
    if status:
        resp += f" ({status})"
    if mot and mot not in ("não identificado", ""):
        resp += f" | Motorista: {mot}"
    if upd:
        resp += f" | Atualizado: {upd}"
    return resp


def _resolve_status_veiculo(ctx: dict, placa: str = None, **_) -> str:
    v = _get_veiculo(ctx, placa)
    if not v:
        return f"Veículo {placa} não encontrado nesta frota." if placa else "Informe a placa do veículo."
    ag = v.get("agora", {})
    if not ag:
        return f"{_nome_v(v)} sem dados de status."
    linhas = [f"Status de {_nome_v(v)}:"]
    linhas.append(f"• Situação: {ag.get('status', 'desconhecida')}")
    linhas.append(f"• Local: {ag.get('local', 'desconhecido')}")
    if ag.get("velocidade_kmh"):
        linhas.append(f"• Velocidade: {ag['velocidade_kmh']} km/h")
    mot = ag.get("motorista", "não identificado")
    linhas.append(f"• Motorista: {mot}")
    if ag.get("bateria_v"):
        linhas.append(f"• Bateria: {ag['bateria_v']}V")
    if ag.get("parado_ha_min"):
        linhas.append(f"• Parado há: {_fmt_min(ag['parado_ha_min'])}")
    if ag.get("atualizado_em"):
        linhas.append(f"• Atualizado: {ag['atualizado_em']}")
    ontem = v.get("ontem", {})
    if ontem.get("km_rodados"):
        linhas.append(f"• Ontem: {ontem['km_rodados']} km")
    return "\n".join(linhas)


def _resolve_km_ontem_veiculo(ctx: dict, placa: str = None, **_) -> str:
    v = _get_veiculo(ctx, placa)
    if not v:
        return f"Veículo {placa} não encontrado." if placa else "Informe a placa."
    ontem = v.get("ontem", {})
    km = ontem.get("km_rodados")
    if km is None:
        return f"{_nome_v(v)} não tem dados de ontem registrados."
    resp = f"{_nome_v(v)} rodou {km} km ontem"
    tempo = ontem.get("tempo_movimento", "")
    if tempo:
        resp += f" (em movimento por {tempo})"
    exc = ontem.get("excessos_velocidade", 0)
    if exc:
        resp += f" — {exc} excesso{'s' if exc != 1 else ''} de velocidade"
    return resp + "."


def _resolve_velocidade_veiculo(ctx: dict, placa: str = None, **_) -> str:
    v = _get_veiculo(ctx, placa)
    if not v:
        return f"Veículo {placa} não encontrado." if placa else "Informe a placa."
    ag  = v.get("agora", {})
    vel = ag.get("velocidade_kmh", 0)
    if not ag:
        return f"{_nome_v(v)} sem dados de velocidade."
    if vel == 0:
        return f"{_nome_v(v)} está parado ({ag.get('status', '')})."
    return f"{_nome_v(v)} está a {vel} km/h ({ag.get('status', '')})."


def _resolve_bateria_veiculo(ctx: dict, placa: str = None, **_) -> str:
    v = _get_veiculo(ctx, placa)
    if not v:
        return f"Veículo {placa} não encontrado." if placa else "Informe a placa."
    bat = v.get("agora", {}).get("bateria_v")
    if bat is None:
        return f"{_nome_v(v)} não possui leitura de bateria disponível."
    if bat < 12.0:
        alerta = " — abaixo do normal, verifique!"
    elif bat >= 12.4:
        alerta = " — OK"
    else:
        alerta = " — atenção"
    return f"Bateria de {_nome_v(v)}: {bat}V{alerta}."


def _resolve_tempo_parado_veiculo(ctx: dict, placa: str = None, **_) -> str:
    v = _get_veiculo(ctx, placa)
    if not v:
        return f"Veículo {placa} não encontrado." if placa else "Informe a placa."
    ag = v.get("agora", {})
    pm = ag.get("parado_ha_min")
    if not pm:
        status = ag.get("status", "")
        if "movimento" in status:
            return f"{_nome_v(v)} está em movimento no momento."
        return f"{_nome_v(v)} sem dados de tempo parado."
    return f"{_nome_v(v)} está parado há {_fmt_min(pm)} ({ag.get('status', '')})."


def _resolve_excessos_ontem_veiculo(ctx: dict, placa: str = None, **_) -> str:
    v = _get_veiculo(ctx, placa)
    if not v:
        return f"Veículo {placa} não encontrado." if placa else "Informe a placa."
    ontem = v.get("ontem", {})
    exc = ontem.get("excessos_velocidade")
    if exc is None:
        return f"{_nome_v(v)} sem dados de ontem."
    if exc == 0:
        return f"{_nome_v(v)} não teve excessos de velocidade ontem."
    return f"{_nome_v(v)} teve {exc} excesso{'s' if exc != 1 else ''} de velocidade ontem."


def _resolve_motoristas_agora(ctx: dict, **_) -> str:
    total = ctx.get("motoristas", {}).get("total_cadastrados", 0)
    ativos = ctx.get("motoristas", {}).get("ativos_agora", [])
    # Nomes "ID XXXXX" são identificador interno (RFID sem nome real
    # cadastrado na WESO) — não expor ao cliente como se fosse nome de
    # pessoa. Mesma regra já aplicada no system prompt (gateway.py); achado
    # na auditoria de 2026-07-15 que este resolver vazava o ID bruto.
    com_nome = [m for m in ativos if not str(m.get("nome", "")).startswith("ID ")]
    sem_nome = len(ativos) - len(com_nome)
    if not com_nome:
        if sem_nome:
            # Não citar fornecedor de dados ao cliente (regra de conduta, ver
            # schema_map). A validação de 29/07 pegou "cadastrado na WESO"
            # chegando na resposta 5 vezes — e não era o modelo, era este texto.
            return f"{sem_nome} condutor{'es' if sem_nome != 1 else ''} com crachá detectado agora, sem nome associado. ({total} cadastrado{'s' if total != 1 else ''} no total)"
        return f"Nenhum motorista identificado no momento. ({total} cadastrado{'s' if total != 1 else ''})"
    linhas = [f"{len(com_nome)} motorista{'s' if len(com_nome) != 1 else ''} identificado{'s' if len(com_nome) != 1 else ''} agora:"]
    for m in com_nome[:10]:
        linhas.append(f"• {m['nome']} → {m['placa']} ({m.get('status', '')})")
    if sem_nome:
        linhas.append(f"(+ {sem_nome} com crachá detectado, sem nome associado)")
    return "\n".join(linhas)


def _resolve_motorista_veiculo(ctx: dict, placa: str = None, **_) -> str:
    v = _get_veiculo(ctx, placa)
    if not v:
        return f"Veículo {placa} não encontrado." if placa else "Informe a placa."
    mot = v.get("agora", {}).get("motorista", "")
    if mot in ("não identificado", "", None):
        return f"Nenhum motorista identificado no {_nome_v(v)} no momento."
    if mot.startswith("ID "):
        return f"{_nome_v(v)} está com um condutor de crachá detectado, sem nome associado."
    return f"{_nome_v(v)} está sendo conduzido por {mot}."


# ── Mapeamento função → resolver ──────────────────────────────────────────────
# Público — importado por services/llm/gateway.py pra resolver instantâneo
# (0 tokens extras) quando o DeepSeek escolhe uma dessas ferramentas.

RESOLVERS: dict = {
    "total_veiculos":          _resolve_total_veiculos,
    "contagem_em_movimento":   _resolve_contagem_em_movimento,
    "contagem_parados":        _resolve_contagem_parados,
    "motor_ligado_parado":     _resolve_motor_ligado_parado,
    "lista_veiculos":          _resolve_lista_veiculos,
    "lista_em_movimento":      _resolve_lista_em_movimento,
    "lista_parados":           _resolve_lista_parados,
    "localizacao_veiculo":     _resolve_localizacao_veiculo,
    "status_veiculo":          _resolve_status_veiculo,
    "km_ontem_veiculo":        _resolve_km_ontem_veiculo,
    "velocidade_veiculo":      _resolve_velocidade_veiculo,
    "bateria_veiculo":         _resolve_bateria_veiculo,
    "tempo_parado_veiculo":    _resolve_tempo_parado_veiculo,
    "excessos_ontem_veiculo":  _resolve_excessos_ontem_veiculo,
    "motoristas_agora":        _resolve_motoristas_agora,
    "motorista_veiculo":       _resolve_motorista_veiculo,
}

