import asyncio
import logging
from datetime import datetime, date, time, timedelta
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import select, func, delete, update

from config import settings
from models.client import Client
from models.weso_log import WesoErrorLog
from .crypto_service import decrypt_key
from models.vehicle import Vehicle, VehicleCurrentStatus
from models.position import Position, VehicleDailySummary
from .weso_client import get_ultima_posicao, get_posicoes_veiculo, extrair_placa, is_redundante, ontem
from models.motorista import Motorista
from .context_builder import build_fleet_context
from .ocorrencia_service import detectar_ocorrencias_posicao

log = logging.getLogger("sync")

_engine = create_async_engine(settings.database_url, pool_size=5)
_Session = async_sessionmaker(_engine, class_=AsyncSession, expire_on_commit=False)


# ── Sync: última posição de todos os clientes (roda a cada 5min) ──────────────

async def sync_ultima_posicao_todos():
    async with _Session() as db:
        result = await db.execute(
            select(Client).where(Client.ativo == True, Client.weso_key.isnot(None))
        )
        clientes = result.scalars().all()

    for cliente in clientes:
        try:
            raw_key = decrypt_key(cliente.weso_key)
            await sync_ultima_posicao_cliente(cliente.id, raw_key, cliente.nome)
        except Exception as e:
            msg_e = f"{type(e).__name__}: {e}" if str(e) else type(e).__name__
            log.error(f"Erro sync última posição cliente {cliente.nome}: {msg_e}")
            async with _Session() as db:
                db.add(WesoErrorLog(client_id=cliente.id, tipo="sync_5min",
                    mensagem_erro=msg_e[:400]))
                await db.commit()


async def sync_ultima_posicao_cliente(client_id: int, weso_key: str, nome: str = ""):
    data = await get_ultima_posicao(weso_key)
    if data.get("HasError"):
        msg = data.get("Result", "Erro desconhecido")
        log.warning(f"WESO HasError para {nome}: {msg}")
        async with _Session() as db:
            db.add(WesoErrorLog(client_id=client_id, tipo="sync_5min",
                endpoint="/Posicao/UltimaPosicao", mensagem_erro=msg))
            await db.commit()
        return

    veiculos_weso = data.get("Result", [])
    async with _Session() as db:
        for v in veiculos_weso:
            raw_placa = v.get("placa", "")
            # Etapa 25: entradas RD são backup do mesmo veículo físico —
            # ignoradas no sync principal; check de consistência é job separado (1x/hora)
            if is_redundante(raw_placa):
                continue
            placa = extrair_placa(raw_placa)
            eqp_id = v.get("eqpId")

            # Upsert veículo
            result = await db.execute(
                select(Vehicle).where(Vehicle.client_id == client_id, Vehicle.placa == placa)
            )
            veiculo = result.scalar_one_or_none()
            if not veiculo:
                veiculo = Vehicle(client_id=client_id, placa=placa, eqp_id=eqp_id)
                db.add(veiculo)
                await db.flush()
                db.add(WesoErrorLog(client_id=client_id, tipo="novo_veiculo",
                    mensagem_erro=f"Novo veículo descoberto: {placa} (eqpId={eqp_id})", resolvido=True))
            else:
                if eqp_id and veiculo.eqp_id != eqp_id:
                    veiculo.eqp_id = eqp_id

            # Upsert motorista (etapa 28) — por nome (mot) ou por ID numérico (motId/RFID/iButton)
            mot_nome = v.get("mot")
            mot_id   = v.get("motId") or 0
            if mot_nome and mot_nome.strip():
                mot_nome = mot_nome.strip()
                r_mot = await db.execute(
                    select(Motorista).where(Motorista.client_id == client_id, Motorista.nome == mot_nome)
                )
                motorista = r_mot.scalar_one_or_none()
                if not motorista:
                    motorista = Motorista(client_id=client_id, nome=mot_nome,
                                         id_externo=mot_id if mot_id else None,
                                         ultima_vez_visto=datetime.now())
                    db.add(motorista)
                else:
                    motorista.ultima_vez_visto = datetime.now()
                    if mot_id and not motorista.id_externo:
                        motorista.id_externo = mot_id
            elif mot_id:
                # Só temos o ID numérico (RFID/iButton) — upsert por id_externo
                r_mot = await db.execute(
                    select(Motorista).where(Motorista.client_id == client_id, Motorista.id_externo == mot_id)
                )
                motorista = r_mot.scalar_one_or_none()
                if not motorista:
                    motorista = Motorista(client_id=client_id, nome=f"ID {mot_id}",
                                         id_externo=mot_id, ultima_vez_visto=datetime.now())
                    db.add(motorista)
                else:
                    motorista.ultima_vez_visto = datetime.now()

            # Upsert status atual
            status = await db.get(VehicleCurrentStatus, veiculo.id)
            vel = v.get("velocidade", 0)
            ignicao = v.get("ignicao", False)
            now = datetime.now()

            parado_desde = None
            if status:
                if vel == 0 and ignicao:
                    parado_desde = status.parado_desde or now
                if not ignicao:
                    parado_desde = status.parado_desde or now

            if not status:
                status = VehicleCurrentStatus(vehicle_id=veiculo.id)
                db.add(status)

            status.latitude = v.get("latitude")
            status.longitude = v.get("longitude")
            status.velocidade = vel
            status.ignicao = ignicao
            status.endereco = v.get("end")
            status.motorista = v.get("mot") or (f"ID {mot_id}" if mot_id else None)
            status.mot_id    = mot_id if mot_id else None
            status.bateria   = v.get("bateria")
            status.parado_desde  = parado_desde
            status.atualizado_em = now
            # Etapa 21: registra ultima_vez_visto no veículo
            veiculo.ultima_vez_visto = now

            # Etapa 30: ocorrencias via statusIds (bloqueio 15527)
            _sids = v.get('statusIds') or []
            _eid  = v.get('evento') or 0
            await detectar_ocorrencias_posicao(
                db, client_id, veiculo.id, placa, _eid, _sids,
                now, vel, v.get('end'), status.motorista,
                mot_id if mot_id else None,
                v.get('latitude'), v.get('longitude'),
            )

        await db.commit()
        await build_fleet_context(client_id, db)
    log.info(f"Sync última posição: {nome} — {len(veiculos_weso)} veículos")


# ── Batch madrugada: histórico completo de ontem (roda às 03:00) ──────────────
# Modelo revisado 2026-07-02: consolidado de 5 disparos/dia (com sobreposição
# real entre eles para clientes grandes) para 2 janelas fixas + 1 vigilante,
# clientes processados em paralelo (ver _batch_para_data). Ver
# Movisat_canais/fpsl_weso/docs/fpsl/13_Status.md ou memória do projeto para o
# raciocínio completo.

async def batch_historico_ontem():
    log.info("Iniciando batch histórico de ontem")
    await _batch_para_data(ontem())


async def batch_historico_hoje_parcial():
    log.info("Iniciando batch de hoje (00:00 até agora)")
    await _batch_para_data(date.today())


async def vigilante_backfill(dias_atras: int = 2):
    """Varre os últimos N dias e preenche veículos sem cobertura completa.
    Seguro para rodar a qualquer hora: force=False garante que dias já cobertos
    (posições após 20h) são ignorados em < 1s por veículo."""
    log.info(f"Vigilante backfill: verificando últimos {dias_atras} dias")
    for n in range(1, dias_atras + 1):
        dia = date.today() - timedelta(days=n)
        log.info(f"Vigilante: processando {dia}")
        await _batch_para_data(dia, force=False)
    log.info("Vigilante backfill concluído")


# ── Canário: teste pontual de 1 veículo entre as janelas grandes ──────────────
# Motivo: entre batch_madrugada_3h/batch_tarde_15h/vigilante_21h há janelas de
# 12h+ sem nenhuma checagem do endpoint histórico (ConsultaVeiculo) da WESO —
# só descobrimos degradação na próxima janela grande, com a frota inteira.
# Roda 5x/dia (06/09/12/18/00h) para TODOS os clientes ativos, mesmo os que já
# têm erro — precisa continuar sondando durante a degradação pra detectar o
# momento da recuperação (ver bloco de backfill excepcional em
# _canario_um_cliente). Testa 1 veículo só, payload mínimo (última 1h, não o
# dia todo) — mesmo rate-limit de 62s dos jobs grandes.

async def canario_probe():
    async with _Session() as db:
        result = await db.execute(
            select(Client).where(Client.ativo == True, Client.weso_key.isnot(None))
        )
        clientes = result.scalars().all()

    await asyncio.gather(*[_canario_um_cliente(c) for c in clientes])
    log.info("Canário probe concluído")


async def _canario_um_cliente(cliente: Client):
    # Janela de lookback = maior intervalo entre disparos do canário (00→06h).
    # Não pula mais se já tem erro ativo (2026-07-03): precisa continuar
    # sondando MESMO durante degradação, senão nunca detecta o momento da
    # recuperação — que é o gatilho do backfill excepcional abaixo.
    JANELA_LOOKBACK_H = 6

    async with _Session() as db:
        erro_r = await db.execute(
            select(func.min(WesoErrorLog.criado_em)).where(
                WesoErrorLog.client_id == cliente.id,
                WesoErrorLog.resolvido == False,
                WesoErrorLog.criado_em >= datetime.now() - timedelta(hours=JANELA_LOOKBACK_H),
            )
        )
        inicio_degradacao = erro_r.scalar()  # None = sem erro ativo recente

        veiculo_r = await db.execute(
            select(Vehicle).where(Vehicle.client_id == cliente.id, Vehicle.ativo == True).limit(1)
        )
        veiculo = veiculo_r.scalar_one_or_none()
        if not veiculo:
            return

    try:
        raw_key = decrypt_key(cliente.weso_key)
        agora = datetime.now()
        hora_inicial = (agora - timedelta(hours=1)).strftime("%H:%M:%S")
        hora_final = agora.strftime("%H:%M:%S")
        data = await get_posicoes_veiculo(
            raw_key, veiculo.placa, date.today(), hora_inicial, hora_final, client_id=cliente.id
        )
        if data.get("HasError"):
            raise RuntimeError(data.get("Result", "Erro desconhecido"))
        msg, resolvido = f"OK - {veiculo.placa}", True
        log.info(f"Canário OK: {cliente.nome} ({veiculo.placa})")
    except Exception as e:
        msg = (f"{type(e).__name__}: {e}" if str(e) else type(e).__name__)[:400]
        resolvido = False
        log.warning(f"Canário FALHOU: {cliente.nome} ({veiculo.placa}): {msg}")

    async with _Session() as db:
        db.add(WesoErrorLog(client_id=cliente.id, tipo="canario",
            endpoint="/Posicao/ConsultaVeiculo", mensagem_erro=msg, resolvido=resolvido))
        await db.commit()

    # Recuperação excepcional (2026-07-03): canário teve êxito E o cliente
    # estava com erro ativo há pouco → WESO provavelmente acabou de voltar.
    # Dispara backfill do período perdido (desde o início do erro) na hora,
    # em vez de esperar a próxima janela grande (03h/15h) ou o vigilante (21h).
    # Se o backfill falhar, não faz nada especial — _sync_historico_um_cliente
    # já absorve o erro sozinho (grava em weso_error_logs, não propaga
    # exceção) — a regra normal do canário segue intacta, sem efeito cascata.
    if resolvido and inicio_degradacao:
        hora_ini_rec = inicio_degradacao.strftime("%H:%M:%S")
        hora_fim_rec = datetime.now().strftime("%H:%M:%S")
        log.info(
            f"Canário: {cliente.nome} recuperou — backfill excepcional "
            f"{hora_ini_rec}–{hora_fim_rec}"
        )
        await _sync_historico_um_cliente(
            cliente, date.today(), hora_ini_rec, hora_fim_rec, force=True
        )
        async with _Session() as db:
            await db.execute(
                update(WesoErrorLog)
                .where(
                    WesoErrorLog.client_id == cliente.id,
                    WesoErrorLog.resolvido == False,
                    WesoErrorLog.criado_em >= datetime.now() - timedelta(hours=JANELA_LOOKBACK_H),
                )
                .values(resolvido=True)
            )
            await db.commit()


async def _batch_para_data(
    dia: date,
    hora_inicial: str = "00:00:00",
    hora_final: str = "23:59:59",
    force: bool = False,
    client_id_filtro: Optional[int] = None,
):
    async with _Session() as db:
        q = select(Client).where(Client.ativo == True, Client.weso_key.isnot(None))
        if client_id_filtro:
            q = q.where(Client.id == client_id_filtro)
        result = await db.execute(q)
        clientes = result.scalars().all()

    # Clientes em paralelo: o rate-limit de 62s da WESO é por client_id (ver
    # weso_client._rate_limit_wait), então clientes diferentes não competem
    # entre si — rodar em série só desperdiçava tempo de parede sem necessidade.
    # Tempo total passa a ser limitado pelo maior cliente, não pela soma de todos.
    await asyncio.gather(*[
        _sync_historico_um_cliente(cliente, dia, hora_inicial, hora_final, force)
        for cliente in clientes
    ])

    log.info(f"Batch para {dia} concluído (force={force})")


async def _sync_historico_um_cliente(
    cliente: Client, dia: date, hora_inicial: str, hora_final: str, force: bool,
):
    try:
        raw_key = decrypt_key(cliente.weso_key)
        await _sync_historico_cliente(
            cliente.id, raw_key, dia,
            hora_inicial=hora_inicial, hora_final=hora_final, force=force,
        )
    except Exception as e:
        log.error(f"Erro batch histórico {cliente.nome}: {e}")
        async with _Session() as db:
            db.add(WesoErrorLog(client_id=cliente.id, tipo="batch_noturno",
                mensagem_erro=str(e)[:400]))
            await db.commit()


async def _sync_historico_cliente(
    client_id: int,
    weso_key: str,
    dia: date,
    hora_inicial: str = "00:00:00",
    hora_final: str = "23:59:59",
    force: bool = False,
):
    async with _Session() as db:
        result = await db.execute(
            select(Vehicle).where(Vehicle.client_id == client_id, Vehicle.ativo == True)
        )
        veiculos = result.scalars().all()

    inicio_dia = datetime.combine(dia, datetime.min.time())
    fim_dia    = datetime.combine(dia + timedelta(days=1), datetime.min.time())
    # Dia considerado "completo" se houver dados após 20:00 BRT
    cutoff_completo = datetime.combine(dia, time(20, 0, 0))

    for veiculo in veiculos:
        try:
            if not force:
                async with _Session() as db_chk:
                    ultima_result = await db_chk.execute(
                        select(func.max(Position.coletado_em)).where(
                            Position.vehicle_id == veiculo.id,
                            Position.coletado_em >= inicio_dia,
                            Position.coletado_em < fim_dia,
                        )
                    )
                    ultima_pos = ultima_result.scalar()

                if ultima_pos and ultima_pos >= cutoff_completo:
                    # Dia bem coberto — apenas recalcula summary
                    async with _Session() as db_rc:
                        await _calcular_summary(veiculo.id, dia, db_rc)
                    log.info(f"Summary recalculado (dia coberto): {veiculo.placa} {dia}")
                    continue

            # Sem cobertura completa ou force=True: busca na WESO
            data = await get_posicoes_veiculo(
                weso_key, veiculo.placa, dia,
                hora_inicial=hora_inicial, hora_final=hora_final, client_id=client_id,
            )
            if data.get("HasError") or not data.get("Result"):
                continue
            await _salvar_posicoes(veiculo.id, data["Result"], dia, client_id=client_id, placa=veiculo.placa)
        except Exception as e:
            log.error(f"Erro histórico veículo {veiculo.placa}: {type(e).__name__}: {e}", exc_info=True)
            async with _Session() as db_err:
                db_err.add(WesoErrorLog(
                    client_id=client_id, tipo="batch_veiculo",
                    mensagem_erro=f"{veiculo.placa}: {type(e).__name__}: {str(e)[:350]}",
                ))
                await db_err.commit()


async def _salvar_posicoes(vehicle_id: int, posicoes: list, dia: date, client_id: int = 0, placa: str = ''):
    async with _Session() as db:
        novos = 0
        for p in posicoes:
            try:
                dt_str = f"{p.get('data', '')} {p.get('hora', '')}"
                coletado = datetime.strptime(dt_str, "%d/%m/%Y %H:%M:%S")
            except Exception:
                continue

            existe = await db.execute(
                select(Position).where(
                    Position.vehicle_id == vehicle_id,
                    Position.coletado_em == coletado,
                )
            )
            if existe.scalar_one_or_none():
                continue

            # idCartao do ConsultaVeiculo pode ser hex string — converte para int ou descarta
            _cartao_raw = p.get("idCartao")
            try:
                mot_id_val = int(_cartao_raw) if _cartao_raw else None
            except (ValueError, TypeError):
                mot_id_val = None
            db.add(Position(
                vehicle_id=vehicle_id,
                latitude=p.get("latitude"),
                longitude=p.get("longitude"),
                velocidade=p.get("velocidade"),
                ignicao=p.get("ignicao"),
                endereco=p.get("end"),
                motorista=p.get("mot"),
                tipo_evento=p.get("tipoEvento"),
                id_evento=p.get("idEvento"),
                odometro=p.get("odometro"),
                horimetro=p.get("horimetro"),
                bateria=p.get("bat"),
                rpm=p.get("rpm"),
                mot_id=mot_id_val,
                coletado_em=coletado,
            ))
            novos += 1
            # Etapa 30: ocorrencias de condução agressiva / emergência
            if client_id and p.get('idEvento'):
                await detectar_ocorrencias_posicao(
                    db, client_id, vehicle_id, placa,
                    p.get('idEvento'), p.get('cercas') or [],
                    coletado, p.get('velocidade'), p.get('end'),
                    p.get('mot'), mot_id_val,
                    p.get('latitude'), p.get('longitude'),
                )

        await db.commit()
        # Recalcula sempre: garante que novos campos (tempo_ocioso, desligado) sejam populados
        await _calcular_summary(vehicle_id, dia, db)
        log.info(f"Veículo {vehicle_id}: {novos} pos. novas para {dia}")


async def _calcular_summary(vehicle_id: int, dia: date, db: AsyncSession):
    result = await db.execute(
        select(Position).where(
            Position.vehicle_id == vehicle_id,
            Position.coletado_em >= datetime.combine(dia, datetime.min.time()),
            Position.coletado_em < datetime.combine(dia + timedelta(days=1), datetime.min.time()),
        ).order_by(Position.coletado_em)
    )
    posicoes = result.scalars().all()
    if not posicoes:
        return

    km = 0.0
    mov_min = 0
    ocioso_min = 0
    deslig_min = 0
    max_vel = 0
    excessos = 0
    igns = 0
    primeira_ign = None
    ultima_ign_off = None
    linha = []

    prev_time = None
    for p in posicoes:
        if p.velocidade and p.velocidade > max_vel:
            max_vel = p.velocidade
        if p.velocidade and p.velocidade > 80:
            excessos += 1
        if prev_time:
            delta = int((p.coletado_em - prev_time).total_seconds() / 60)
            vel = p.velocidade or 0
            ign = p.ignicao or False
            if vel > 0:
                mov_min += delta
                km += (vel * delta / 60)
            elif ign:
                ocioso_min += delta   # parado com motor — custa combustível
            else:
                deslig_min += delta   # veículo desligado
        if p.tipo_evento == "Ignição Ligada":
            igns += 1
            if not primeira_ign:
                primeira_ign = p.coletado_em.time()
            linha.append({"hora": p.coletado_em.strftime("%H:%M"), "evento": "Ignição ligada", "local": p.endereco or ""})
        if p.tipo_evento == "Ignição Desligada":
            ultima_ign_off = p.coletado_em.time()
            linha.append({"hora": p.coletado_em.strftime("%H:%M"), "evento": "Ignição desligada", "local": p.endereco or ""})
        if p.velocidade and p.velocidade > 80:
            linha.append({"hora": p.coletado_em.strftime("%H:%M"), "evento": f"Velocidade {p.velocidade}km/h", "local": p.endereco or ""})
        prev_time = p.coletado_em

    summary_result = await db.execute(
        select(VehicleDailySummary).where(
            VehicleDailySummary.vehicle_id == vehicle_id,
            VehicleDailySummary.data == dia,
        )
    )
    summary = summary_result.scalar_one_or_none()
    if not summary:
        summary = VehicleDailySummary(vehicle_id=vehicle_id, data=dia)
        db.add(summary)

    summary.km_rodados = round(km, 2)
    summary.tempo_movimento_min = mov_min
    summary.tempo_ocioso_min    = ocioso_min
    summary.tempo_desligado_min = deslig_min
    summary.tempo_parado_min    = ocioso_min + deslig_min  # compat
    summary.max_velocidade = max_vel
    summary.qtd_excesso_vel = excessos
    summary.qtd_ignicao_ligada = igns
    summary.primeira_ignicao = primeira_ign
    summary.ultima_ignicao_deslig = ultima_ign_off
    summary.endereco_inicio = posicoes[0].endereco if posicoes else None
    summary.endereco_fim = posicoes[-1].endereco if posicoes else None
    summary.linha_do_tempo = linha[:50]
    await db.commit()


# ── Onboarding batch: backfill histórico para um Sub recém-criado ────────────

async def onboarding_batch(client_id: int, dias_atras: int = 30):
    """Preenche os últimos N dias de histórico para um Sub recém-criado."""
    hoje = date.today()
    for n in range(dias_atras, -1, -1):
        dia = hoje - timedelta(days=n)
        try:
            await _batch_para_data(dia, "00:00:00", "23:59:59", force=False, client_id_filtro=client_id)
        except Exception as e:
            log.error(f"onboarding_batch client_id={client_id} dia={dia}: {e}")


# ── Cleanup de dados antigos (roda 1x/dia às 03h BRT) ────────────────────────

async def cleanup_dados_antigos():
    """
    Política de retenção:
      - positions:       12 meses (365 dias) — coletado_em é BRT naive
      - weso_error_logs: 90 dias             — criado_em é UTC
      - chat_sessions:   12 meses (365 dias) — criado_em é UTC
    vehicle_daily_summary não é deletado — é dado agregado e ocupa pouco espaço.
    fleet_live_query não é deletado — é 1 linha por cliente (rate-limit), não acumula.
    """
    from models.chat import ChatSession

    # BRT (nao UTC) -- confirmado empiricamente 2026-07-14: Postgres desta VPS
    # roda com timezone America/Sao_Paulo, entao func.now() grava BRT. A doc antiga
    # dizia UTC para chat_sessions/weso_error_logs -- estava desatualizada/incorreta.
    corte_12m = datetime.now() - timedelta(days=365)
    corte_90d = datetime.now() - timedelta(days=90)

    async with _Session() as db:
        # positions — coletado_em é BRT naive; recua 3h adicionais para não cortar dados válidos
        corte_pos = corte_12m - timedelta(hours=3)
        r_pos = await db.execute(
            delete(Position).where(Position.coletado_em < corte_pos)
        )
        # weso_error_logs — criado_em é UTC
        r_log = await db.execute(
            delete(WesoErrorLog).where(WesoErrorLog.criado_em < corte_90d)
        )
        # chat_sessions — criado_em é UTC
        r_chat = await db.execute(
            delete(ChatSession).where(ChatSession.criado_em < corte_12m)
        )
        await db.commit()

    log.info(
        f"cleanup: positions={r_pos.rowcount} deletadas | "
        f"weso_logs={r_log.rowcount} deletados | "
        f"chat={r_chat.rowcount} deletadas"
    )
