from datetime import date, datetime, timedelta
from collections import defaultdict
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from models.client import Client
from models.vehicle import Vehicle, VehicleCurrentStatus
from models.position import Position, VehicleDailySummary
from models.chat import FleetContextCache
from models.motorista import Motorista
from services.localizacao import (
    calcular_frescor,
    ultima_bateria_conhecida,
    ultimo_endereco_conhecido,
)


def _bateria_util(bateria_status, ultima) -> float | None:
    """Tensão utilizável, ou None. Zero no status atual não é bateria zerada:
    é ausência de leitura (a WESO não manda o campo no UltimaPosicao). Cai no
    último valor positivo do histórico; se não houver, None — melhor a IA não
    ter o dado do que ter 0V e sugerir manutenção para a frota toda."""
    if bateria_status:
        valor = float(bateria_status)
        if valor > 0:
            return valor
    if ultima:
        return ultima[0]
    return None


def _status_label(ignicao: bool | None, velocidade: int | None, parado_desde) -> str:
    if ignicao and velocidade and velocidade > 0:
        return "em movimento"
    if ignicao and (velocidade == 0 or velocidade is None):
        return "parado com motor ligado"
    return "parado com motor desligado"


async def build_fleet_context(client_id: int, db: AsyncSession) -> dict:
    cliente = await db.get(Client, client_id)
    if not cliente:
        return {}

    veiculos_result = await db.execute(
        select(Vehicle).where(Vehicle.client_id == client_id, Vehicle.ativo == True)
    )
    veiculos = veiculos_result.scalars().all()

    hoje = date.today()
    ontem = hoje - timedelta(days=1)

    total = len(veiculos)
    vehicle_ids = [v.id for v in veiculos]

    # ── Histórico de motoristas por veículo (idCartao de ontem) ──────────────
    # Pré-computado antes do loop para evitar N+1
    ontem_inicio = datetime.combine(ontem, datetime.min.time())
    hoje_inicio  = datetime.combine(hoje,  datetime.min.time())
    mot_ids_por_veiculo: dict[int, set] = defaultdict(set)
    mot_nome_map: dict[int, str] = {}

    if vehicle_ids:
        mot_hist_result = await db.execute(
            select(Position.vehicle_id, Position.mot_id).distinct()
            .where(
                Position.vehicle_id.in_(vehicle_ids),
                Position.mot_id.isnot(None),
                Position.coletado_em >= ontem_inicio,
                Position.coletado_em < hoje_inicio,
            )
        )
        for vid, mid in mot_hist_result:
            mot_ids_por_veiculo[vid].add(mid)

        todos_mot_ids = {mid for s in mot_ids_por_veiculo.values() for mid in s}
        if todos_mot_ids:
            mot_rows = await db.execute(
                select(Motorista.id_externo, Motorista.nome)
                .where(
                    Motorista.client_id == client_id,
                    Motorista.id_externo.in_(list(todos_mot_ids)),
                )
            )
            for ext_id, nome in mot_rows:
                mot_nome_map[ext_id] = nome

    # ── Batch fetch: status e resumo de todos os veículos em 2 queries ───────
    status_map: dict[int, VehicleCurrentStatus] = {}
    resumo_map: dict[int, VehicleDailySummary] = {}
    if vehicle_ids:
        st_result = await db.execute(
            select(VehicleCurrentStatus).where(VehicleCurrentStatus.vehicle_id.in_(vehicle_ids))
        )
        status_map = {s.vehicle_id: s for s in st_result.scalars().all()}

        rs_result = await db.execute(
            select(VehicleDailySummary).where(
                VehicleDailySummary.vehicle_id.in_(vehicle_ids),
                VehicleDailySummary.data == ontem,
            )
        )
        resumo_map = {r.vehicle_id: r for r in rs_result.scalars().all()}

    # ── Endereço atual: fonte única ───────────────────────────────────────────
    # vehicle_current_status.endereco vem SEMPRE vazio da WESO (campo `end` do
    # UltimaPosicao). Antes daqui saía "desconhecido" pra 100% da frota e a IA
    # lia isso como ausência de localização. O painel (routers/acoes.py) já caía
    # em positions; agora os dois usam o mesmo helper. Ver services/localizacao.
    endereco_map = await ultimo_endereco_conhecido(db, vehicle_ids) if vehicle_ids else {}
    # Mesma história para a bateria: o status atual vem 0.00 para toda a frota
    # (a WESO não devolve o campo no UltimaPosicao). Zero ali não é bateria
    # descarregada, é ausência de leitura — e a IA respondia "todos com 0V,
    # recomendo verificar". Achado na validação de 29/07.
    bateria_map = await ultima_bateria_conhecida(db, vehicle_ids) if vehicle_ids else {}

    # ── Loop de veículos ──────────────────────────────────────────────────────
    em_movimento = 0
    parado_motor_on = 0
    parado_motor_off = 0
    lista_veiculos = []

    for v in veiculos:
        status_row = status_map.get(v.id)
        resumo = resumo_map.get(v.id)

        agora = {}
        if status_row:
            status = _status_label(status_row.ignicao, status_row.velocidade, status_row.parado_desde)
            if status == "em movimento":
                em_movimento += 1
            elif status == "parado com motor ligado":
                parado_motor_on += 1
            else:
                parado_motor_off += 1

            parado_min = None
            if status_row.parado_desde:
                parado_min = int((datetime.now() - status_row.parado_desde).total_seconds() / 60)

            # Endereço: status (sempre vazio hoje) -> último ping com endereço.
            # A hora vai junto: um endereço de horas atrás não pode ser
            # apresentado como se fosse a posição de agora.
            local = (status_row.endereco or "").strip()
            local_em = None
            if not local:
                achado = endereco_map.get(v.id)
                if achado:
                    local, dt_local = achado[0], achado[1]
                    local_em = dt_local.strftime("%d/%m %H:%M") if dt_local else None

            agora = {
                "status": status,
                "velocidade_kmh": status_row.velocidade or 0,
                "local": local or None,
                "local_visto_em": local_em,
                "ignicao": status_row.ignicao,
                "motorista": status_row.motorista or "não identificado",
                "bateria_v": _bateria_util(status_row.bateria, bateria_map.get(v.id)),
                "parado_ha_min": parado_min,
                "atualizado_em": status_row.atualizado_em.strftime("%H:%M") if status_row.atualizado_em else None,
            }
        else:
            parado_motor_off += 1

        ontem_dados = {}
        if resumo:
            ontem_dados = {
                "km_rodados": float(resumo.km_rodados or 0),
                "tempo_movimento": f"{(resumo.tempo_movimento_min or 0) // 60}h{(resumo.tempo_movimento_min or 0) % 60:02d}",
                "tempo_parado": f"{(resumo.tempo_parado_min or 0) // 60}h{(resumo.tempo_parado_min or 0) % 60:02d}",
                "max_velocidade_kmh": resumo.max_velocidade or 0,
                "excessos_velocidade": resumo.qtd_excesso_vel or 0,
                "primeira_ignicao": str(resumo.primeira_ignicao) if resumo.primeira_ignicao else None,
                "ultima_ignicao_desligada": str(resumo.ultima_ignicao_deslig) if resumo.ultima_ignicao_deslig else None,
                "local_inicio": resumo.endereco_inicio,
                "local_fim": resumo.endereco_fim,
            }

        mids = mot_ids_por_veiculo.get(v.id, set())
        motoristas_ontem = [mot_nome_map.get(mid, f"ID {mid}") for mid in mids]
        if motoristas_ontem:
            ontem_dados["motoristas"] = motoristas_ontem

        lista_veiculos.append({
            "placa": v.placa,
            "apelido": v.apelido or v.placa,
            "agora": agora,
            "ontem": ontem_dados,
        })

    # ── Motoristas ────────────────────────────────────────────────────────────
    motoristas_result = await db.execute(
        select(Motorista)
        .where(Motorista.client_id == client_id, Motorista.ativo == True)
        .order_by(Motorista.ultima_vez_visto.desc())
    )
    motoristas = motoristas_result.scalars().all()

    ativos_agora = [
        {
            "nome": v["agora"]["motorista"],
            "placa": v["placa"],
            "status": v["agora"].get("status", ""),
        }
        for v in lista_veiculos
        if v.get("agora", {}).get("motorista") not in ("não identificado", None, "")
    ]

    # Até quando o histórico detalhado está completo. Sem isto a IA trata
    # "ainda não sincronizado" como "não aconteceu" — o dia de hoje só entra
    # na janela das 15h, então antes disso um "por onde passou hoje" devolvia
    # ausência falsa para a frota inteira.
    frescor = await calcular_frescor(db, client_id)

    contexto = {
        "empresa": cliente.nome,
        "data_referencia": hoje.strftime("%d/%m/%Y"),
        "frescor": {
            "completo_ate": frescor["completo_ate"].strftime("%d/%m/%Y"),
            "hoje_carregado": frescor["hoje_carregado"],
            "hoje_ate": frescor["hoje_ate"].strftime("%H:%M") if frescor["hoje_ate"] else None,
        },
        "prompt_perfil": cliente.prompt_perfil or "",
        "plano_llm": cliente.plano_llm if cliente.plano_llm is not None else 2,
        "resumo_frota": {
            "total_veiculos": total,
            "em_movimento": em_movimento,
            "parados_motor_ligado": parado_motor_on,
            "parados_motor_desligado": parado_motor_off,
            "motoristas_identificados": len(ativos_agora),
        },
        "motoristas": {
            "total_cadastrados": len(motoristas),
            "ativos_agora": ativos_agora,
        },
        "veiculos": lista_veiculos,
    }

    cache = await db.get(FleetContextCache, client_id)
    if cache:
        cache.contexto_json = contexto
        cache.atualizado_em = datetime.now()
    else:
        db.add(FleetContextCache(client_id=client_id, contexto_json=contexto))
    await db.commit()

    return contexto


async def get_context_from_cache(client_id: int, db: AsyncSession) -> dict:
    cache = await db.get(FleetContextCache, client_id)
    if cache:
        return cache.contexto_json
    return await build_fleet_context(client_id, db)
