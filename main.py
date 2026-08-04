from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from contextlib import asynccontextmanager
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import fcntl
import logging
import os

from database import engine, Base
from routers import auth, admin, weso, chat, usuarios, logs, acoes, histograma, client_usuarios, relatorios, ocorrencias, client_cercas, client_notificacoes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
# Suprimir URLs completas do httpx (contêm chaves WESO na query string)
logging.getLogger("httpx").setLevel(logging.WARNING)

scheduler = AsyncIOScheduler()
_scheduler_lock_fh = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _scheduler_lock_fh
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    # Com --workers 2 cada processo chama lifespan. O file lock garante
    # que apenas um worker sobe o scheduler, evitando jobs duplicados.
    is_scheduler_worker = False
    try:
        _fh = open("/tmp/movichat_scheduler.lock", "w")
        fcntl.flock(_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        _scheduler_lock_fh = _fh  # só atribui se o lock foi adquirido
        is_scheduler_worker = True
    except OSError:
        pass

    if is_scheduler_worker:
        from services.sync_service import (
            sync_ultima_posicao_todos, batch_historico_ontem,
            batch_historico_hoje_parcial,
            vigilante_backfill, cleanup_dados_antigos, canario_probe,
        )
        from services.cerca_service import verificar_cercas_diario
        # Modelo revisado 2026-07-02: 2 janelas fixas + 1 vigilante (era 5
        # disparos/dia, com sobreposição real pra clientes grandes tipo XOMV —
        # 112 veículos x 62s de rate-limit da WESO ~= quase 2h por passada).
        # Clientes agora processados em paralelo dentro de cada janela
        # (ver sync_service._batch_para_data), então cada janela some ~2h
        # (limitada pelo maior cliente), com 10h+ de folga até a próxima.
        scheduler.add_job(sync_ultima_posicao_todos,    "interval", minutes=5,  id="sync_5min")
        scheduler.add_job(batch_historico_ontem,        "cron", hour=3,  minute=0,  id="batch_madrugada_3h")
        scheduler.add_job(batch_historico_hoje_parcial, "cron", hour=15, minute=0,  id="batch_tarde_15h")
        scheduler.add_job(vigilante_backfill, "cron", hour=21, minute=0, id="vigilante_21h",
                          kwargs={"dias_atras": 3})
        scheduler.add_job(cleanup_dados_antigos, "cron", hour=6, minute=0, id="cleanup_diario")
        scheduler.add_job(verificar_cercas_diario, "cron", hour=5, minute=30, id="cercas_diario")
        # Canário (2026-07-03): checagem leve de 1 veículo/cliente nos horários
        # "vazios" entre as janelas grandes — ver docstring de canario_probe.
        scheduler.add_job(canario_probe, "cron", hour="0,6,9,12,18", minute=30, id="canario_probe")
        scheduler.start()
        logging.getLogger(__name__).info("Scheduler iniciado (pid=%s)", os.getpid())
    else:
        logging.getLogger(__name__).info("Scheduler já ativo em outro worker (pid=%s) — skipping", os.getpid())

    app.state.scheduler = scheduler

    yield

    if is_scheduler_worker:
        scheduler.shutdown()
        fcntl.flock(_scheduler_lock_fh.fileno(), fcntl.LOCK_UN)
        _scheduler_lock_fh.close()
    await engine.dispose()


app = FastAPI(title="MoviChat", version="1.0.0", lifespan=lifespan)

app.mount("/static", StaticFiles(directory="frontend/static"), name="static")

app.include_router(auth.router,  prefix="/api")
app.include_router(admin.router, prefix="/api")
app.include_router(weso.router,     prefix="/api")
app.include_router(chat.router,     prefix="/api")
app.include_router(usuarios.router,   prefix="/api")
app.include_router(logs.router,       prefix="/api")
app.include_router(acoes.router,            prefix="/api")
app.include_router(client_usuarios.router, prefix="/api")
app.include_router(relatorios.router,       prefix="/api")
app.include_router(histograma.router,   prefix="/api")
app.include_router(ocorrencias.router, prefix="/api")
app.include_router(client_cercas.router, prefix="/api")
app.include_router(client_notificacoes.router, prefix="/api")


@app.get("/")
async def root():
    return FileResponse("frontend/login.html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

@app.get("/painel")
async def painel():
    return FileResponse("frontend/painel.html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

@app.get("/admin/")
async def admin_index():
    return FileResponse("frontend/admin/index.html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

@app.get("/admin/clientes")
async def admin_clientes():
    return FileResponse("frontend/admin/clientes.html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

@app.get("/admin/consumo")
async def admin_consumo():
    return FileResponse("frontend/admin/consumo.html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

@app.get("/admin/usuarios")
async def admin_usuarios():
    return FileResponse("frontend/admin/usuarios.html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

@app.get("/admin/logs")
async def admin_logs():
    return FileResponse("frontend/admin/logs.html", headers={"Cache-Control": "no-store, no-cache, must-revalidate"})

@app.get("/health")
async def health():
    return {"status": "ok", "scheduler": scheduler.running or _scheduler_lock_fh is None}
