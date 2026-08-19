from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, asc, desc
from pydantic import BaseModel
from typing import Optional
from datetime import date, datetime, timedelta, time as dt_time
import httpx

from passlib.context import CryptContext

from database import get_db
from models.client import Client
from models.client_user import ClientUser
from models.weso_log import WesoErrorLog
from models.motorista import Motorista
from models.vehicle import Vehicle
from models.chat import ChatSession
from config import settings
from routers.auth import get_current_admin
from services.crypto_service import encrypt_key, decrypt_key

router = APIRouter(prefix="/admin", tags=["admin"])
pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _senha_owner(nome: str) -> str:
    """Senha provisoria do owner: primeirapalavra(nome) em MINUSCULA + .DDMMYY

    🚨 O `.lower()` E A REGRA, decidida em 18/08. Antes a funcao copiava a caixa
    do nome cadastrado: "Interior Litoral" gerava `Interior.180826` e
    "interior litoral" gerava `interior.180826` -- a mesma empresa com senhas
    diferentes conforme quem digitou o cadastro. Quem recebia a senha por
    telefone errava a caixa e tomava 401, e a rota de login responde a mesma
    mensagem generica para tudo, entao nao havia como desconfiar.

    ⚠️ Vale tambem para o reset de `/auth/esqueci-senha`, que usa esta funcao.
    Senhas geradas ANTES desta data continuam com a caixa antiga -- elas estao
    hasheadas, nao ha como reescreve-las sem gerar senha nova.
    """
    primeira = nome.strip().split()[0].lower()
    return f"{primeira}.{date.today().strftime('%d%m%y')}"

# ── Schemas ───────────────────────────────────────────────────────────────────

class ClienteCreate(BaseModel):
    nome: str
    login: str
    weso_key: Optional[str] = None
    razao_social:  Optional[str] = None
    cnpj:          Optional[str] = None
    contato_nome:  Optional[str] = None
    contato_email: Optional[str] = None
    contato_tel:   Optional[str] = None
    observacoes:   Optional[str] = None
    ativo_desde:   Optional[date] = None
    prompt_perfil: Optional[str] = None
    plano_llm:     Optional[int] = None

class ClienteUpdate(BaseModel):
    nome:          Optional[str] = None
    login:         Optional[str] = None
    weso_key:      Optional[str] = None
    ativo:         Optional[bool] = None
    razao_social:  Optional[str] = None
    cnpj:          Optional[str] = None
    contato_nome:  Optional[str] = None
    contato_email: Optional[str] = None
    contato_tel:   Optional[str] = None
    observacoes:   Optional[str] = None
    ativo_desde:   Optional[date] = None
    prompt_perfil: Optional[str] = None
    plano_llm:     Optional[int] = None

class ValidarKeyInput(BaseModel):
    weso_key: str

class VeiculoUpdate(BaseModel):
    apelido: Optional[str] = None
    ativo: Optional[bool] = None



@router.get("/stats")
async def stats_gerais(_=Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    from models.position import Position
    from models.client_user import ClientUser
    empresas = (await db.execute(select(func.count()).where(Client.ativo==True, Client.id!=1))).scalar()
    veiculos = (await db.execute(select(func.count()).where(Vehicle.ativo==True, Vehicle.is_redundant==False))).scalar()
    posicoes = (await db.execute(select(func.count(Position.id)))).scalar()
    usuarios = (await db.execute(select(func.count()).where(ClientUser.ativo==True))).scalar()
    erros    = (await db.execute(select(func.count()).where(WesoErrorLog.resolvido==False))).scalar()
    return {
        "empresas": empresas, "veiculos": veiculos,
        "posicoes": posicoes,  "usuarios": usuarios,
        "erros_weso": erros,
    }


@router.get("/badges")
async def badges(_=Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    """Retorna contagens de badges em uma unica chamada."""
    erros = (await db.execute(select(func.count()).where(WesoErrorLog.resolvido==False))).scalar()
    return {"erros_weso": erros or 0}


# ── Clientes ──────────────────────────────────────────────────────────────────

@router.get("/clientes")
async def listar_clientes(
    busca:   Optional[str]  = Query(None),
    ativo:   Optional[bool] = Query(None),
    order:   str            = Query("nome"),
    direcao: str            = Query("asc"),
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    q = select(Client)
    if busca:
        q = q.where(Client.nome.ilike(f"%{busca}%") | Client.login.ilike(f"%{busca}%"))
    if ativo is not None:
        q = q.where(Client.ativo == ativo)

    col_map = {"nome": Client.nome, "login": Client.login, "id": Client.id, "criado_em": Client.criado_em}
    col = col_map.get(order, Client.nome)
    q = q.order_by(asc(col) if direcao == "asc" else desc(col))

    result = await db.execute(q)
    clientes = result.scalars().all()
    out = []
    for c in clientes:
        veic = await db.execute(select(func.count()).where(Vehicle.client_id == c.id, Vehicle.ativo == True))
        out.append({
            "id": c.id, "nome": c.nome, "login": c.login,
            "ativo": c.ativo, "tem_key": bool(c.weso_key),
            "veiculos": veic.scalar(),
            "criado_em": c.criado_em.isoformat() if c.criado_em else None,
            "prompt_perfil": c.prompt_perfil or "",
            "plano_llm": c.plano_llm if c.plano_llm is not None else 2,
        })
    return out


@router.post("/clientes", status_code=status.HTTP_201_CREATED)
async def criar_cliente(
    body: ClienteCreate,
    background_tasks: BackgroundTasks,
    batch: bool = Query(False, description="Iniciar backfill histórico (30 dias) após criação"),
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    if not body.nome or not body.nome.strip():
        raise HTTPException(status_code=422, detail="Nome nao pode ser vazio")
    if not body.login or not body.login.strip():
        raise HTTPException(status_code=422, detail="Login nao pode ser vazio")
    body.nome  = body.nome.strip()
    body.login = body.login.strip().lower()
    existe_client = await db.execute(select(Client).where(Client.login == body.login))
    if existe_client.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Login já cadastrado")
    existe_user = await db.execute(select(ClientUser).where(ClientUser.login == body.login))
    if existe_user.scalar_one_or_none():
        raise HTTPException(status_code=409, detail="Login já em uso por outro usuário")
    weso_key_enc = encrypt_key(body.weso_key) if body.weso_key else None
    cliente = Client(
        nome=body.nome, login=body.login,
        weso_key=weso_key_enc,
        razao_social=body.razao_social, cnpj=body.cnpj,
        contato_nome=body.contato_nome, contato_email=body.contato_email,
        contato_tel=body.contato_tel, observacoes=body.observacoes,
        ativo_desde=body.ativo_desde,
    )
    db.add(cliente)
    await db.flush()

    senha_prov = _senha_owner(body.nome)
    owner = ClientUser(
        client_id=cliente.id,
        nome=body.nome,
        login=body.login,
        senha_hash=pwd_ctx.hash(senha_prov),
        is_owner=True,
    )
    db.add(owner)
    await db.commit()
    await db.refresh(cliente)

    if batch and weso_key_enc:
        from services.sync_service import onboarding_batch
        background_tasks.add_task(onboarding_batch, cliente.id)

    return {
        "id": cliente.id,
        "nome": cliente.nome,
        "login": cliente.login,
        "owner_login": body.login,
        "owner_senha_provisoria": senha_prov,
        "batch_iniciado": batch and bool(weso_key_enc),
    }


@router.put("/clientes/{client_id}")
async def editar_cliente(
    client_id: int, body: ClienteUpdate,
    _=Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    c = await db.get(Client, client_id)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    if body.nome         is not None: c.nome          = body.nome
    if body.login        is not None: c.login         = body.login
    if body.weso_key     is not None: c.weso_key      = encrypt_key(body.weso_key) if body.weso_key else None
    if body.ativo        is not None: c.ativo         = body.ativo
    if body.razao_social is not None: c.razao_social  = body.razao_social
    if body.cnpj         is not None: c.cnpj          = body.cnpj
    if body.contato_nome is not None: c.contato_nome  = body.contato_nome
    if body.contato_email is not None: c.contato_email = body.contato_email
    if body.contato_tel  is not None: c.contato_tel   = body.contato_tel
    if body.observacoes  is not None: c.observacoes   = body.observacoes
    if body.ativo_desde  is not None: c.ativo_desde   = body.ativo_desde
    if body.prompt_perfil is not None: c.prompt_perfil = body.prompt_perfil or None
    if body.plano_llm    is not None: c.plano_llm     = body.plano_llm
    await db.commit()
    return {"ok": True}


@router.post("/clientes/validar-key")
async def validar_weso_key(
    body: ValidarKeyInput,
    _=Depends(get_current_admin),
):
    if not body.weso_key or not body.weso_key.strip():
        raise HTTPException(status_code=400, detail="Informe a KEY WESO antes de validar")
    body.weso_key = body.weso_key.strip()
    url = f"{settings.weso_base_url}/Posicao/UltimaPosicao"
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(url, params={"key": body.weso_key})
        data = resp.json()
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Erro ao contatar WESO: {str(e)}")
    if data.get("HasError"):
        raise HTTPException(status_code=400, detail=f"KEY inválida: {data.get('Result')}")
    veiculos = data.get("Result", [])
    placas = []
    for v in veiculos:
        raw = v.get("placa", "")
        placa = raw.split("(")[-1].rstrip(")") if "(" in raw else raw.strip()
        placas.append(placa)
    return {"valida": True, "total_veiculos": len(veiculos), "placas": placas[:20]}


# ── Veículos do cliente ───────────────────────────────────────────────────────

@router.get("/clientes/{client_id}/veiculos")
async def listar_veiculos(
    client_id: int,
    busca: Optional[str] = Query(None),
    ativo: Optional[bool] = Query(None),
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    c = await db.get(Client, client_id)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    q = select(Vehicle).where(Vehicle.client_id == client_id)
    if busca: q = q.where(Vehicle.placa.ilike(f"%{busca}%") | Vehicle.apelido.ilike(f"%{busca}%"))
    if ativo is not None: q = q.where(Vehicle.ativo == ativo)
    q = q.order_by(Vehicle.placa)
    result = await db.execute(q)
    return [{"id": v.id, "placa": v.placa, "apelido": v.apelido, "eqp_id": v.eqp_id, "ativo": v.ativo}
            for v in result.scalars().all()]


@router.get("/veiculos/{veiculo_id}/posicoes")
async def posicoes_veiculo(
    veiculo_id: int,
    limite: int = Query(50),
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    from models.position import Position
    result = await db.execute(
        select(Position)
        .where(Position.vehicle_id == veiculo_id)
        .order_by(Position.coletado_em.desc())
        .limit(limite)
    )
    posicoes = result.scalars().all()
    return [
        {
            "coletado_em": p.coletado_em.strftime("%d/%m %H:%M") if p.coletado_em else None,
            "velocidade": p.velocidade, "ignicao": p.ignicao,
            "endereco": p.endereco, "tipo_evento": p.tipo_evento,
        }
        for p in posicoes
    ]


@router.put("/veiculos/{veiculo_id}")
async def editar_veiculo(
    veiculo_id: int, body: VeiculoUpdate,
    _=Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    v = await db.get(Vehicle, veiculo_id)
    if not v:
        raise HTTPException(status_code=404, detail="Veículo não encontrado")
    if body.apelido is not None: v.apelido = body.apelido
    if body.ativo   is not None: v.ativo   = body.ativo
    await db.commit()
    return {"ok": True}


# ── Consumo ───────────────────────────────────────────────────────────────────

# Limite de uso global (todos os clientes somados) — decidido em 2026-07-15
# junto com a migração pro pipeline único DeepSeek, que subiu o custo por
# mensagem (~11-22k tokens vs ~3-5k antes). Não bloqueia o chat — é só
# visibilidade (toast no admin + card em consumo.html). 1.100.000/dia * 30 =
# 33.000.000/mês é a mesma conta feita com o usuário, não são limites
# independentes.
LIMITE_DIARIO_TOKENS  = 1_100_000
LIMITE_MENSAL_TOKENS  = 33_000_000


@router.get("/consumo/limite")
async def consumo_limite(
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """Consumo global de tokens hoje e no mês corrente, contra os limites
    configurados acima. Usado pro toast de aviso no admin e pelo card em
    consumo.html — puramente informativo, não bloqueia nenhuma chamada."""
    hoje = date.today()
    inicio_mes = hoje.replace(day=1)

    hoje_result = await db.execute(
        select(func.sum(ChatSession.tokens_usados))
        .where(func.date(ChatSession.criado_em) == hoje)
    )
    tokens_hoje = hoje_result.scalar() or 0

    mes_result = await db.execute(
        select(func.sum(ChatSession.tokens_usados))
        .where(ChatSession.criado_em >= inicio_mes)
    )
    tokens_mes = mes_result.scalar() or 0

    return {
        "hoje": {
            "tokens": tokens_hoje,
            "limite": LIMITE_DIARIO_TOKENS,
            "pct": round(tokens_hoje / LIMITE_DIARIO_TOKENS * 100, 1),
            "atingiu_limite": tokens_hoje >= LIMITE_DIARIO_TOKENS,
        },
        "mes": {
            "tokens": tokens_mes,
            "limite": LIMITE_MENSAL_TOKENS,
            "pct": round(tokens_mes / LIMITE_MENSAL_TOKENS * 100, 1),
        },
    }


@router.get("/consumo")
async def consumo_geral(
    order:   str = Query("mensagens"),
    direcao: str = Query("desc"),
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Client).where(Client.ativo == True))
    clientes = result.scalars().all()
    dados = []
    for c in clientes:
        msgs = await db.execute(
            select(func.count(), func.sum(ChatSession.tokens_usados))
            .where(ChatSession.client_id == c.id)
        )
        total_msgs, total_tokens = msgs.one()
        dados.append({"client_id": c.id, "nome": c.nome,
                       "mensagens": total_msgs or 0, "tokens": total_tokens or 0})

    reverse = (direcao == "desc")
    dados.sort(key=lambda x: x.get(order, 0), reverse=reverse)
    return dados


@router.get("/consumo/{client_id}")
async def consumo_cliente(
    client_id: int,
    _=Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    c = await db.get(Client, client_id)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")
    result = await db.execute(
        select(ChatSession).where(ChatSession.client_id == client_id)
        .order_by(ChatSession.criado_em.desc()).limit(100)
    )
    sessoes = result.scalars().all()
    temas: dict = {}
    for s in sessoes:
        t = s.tema or "outros"
        temas[t] = temas.get(t, 0) + 1
    return {
        "cliente": {"id": c.id, "nome": c.nome},
        "total_mensagens": len(sessoes),
        "total_tokens": sum(s.tokens_usados for s in sessoes),
        "temas": temas,
        "ultimas_mensagens": [
            {"pergunta": s.pergunta[:80], "tema": s.tema, "tokens": s.tokens_usados,
             "criado_em": s.criado_em.isoformat() if s.criado_em else None}
            for s in sessoes[:10]
        ],
    }


# ── Batch / Vigilante manual ─────────────────────────────────────────────────

@router.post("/batch/historico")
async def rodar_batch_historico(
    background_tasks: BackgroundTasks,
    data_str: Optional[str] = Query(None, description="Data YYYY-MM-DD (padrão: ontem)"),
    client_id: Optional[int] = Query(None, description="Restringir a um cliente (omitir = todos)"),
    force: bool = Query(True, description="Ignorar cobertura existente e re-buscar WESO"),
    _=Depends(get_current_admin),
):
    """Dispara coleta histórica de posições para uma data.
    force=True (padrão) ignora dados existentes e re-busca tudo na WESO.
    Roda em background — retorna imediatamente."""
    from datetime import date as _date
    from services.sync_service import _batch_para_data as _bpd
    if data_str:
        try:
            target = _date.fromisoformat(data_str)
        except ValueError:
            raise HTTPException(400, "Formato de data inválido. Use YYYY-MM-DD")
    else:
        from services.weso_client import ontem
        target = ontem()
    background_tasks.add_task(_bpd, target, "00:00:00", "23:59:59", force, client_id)
    return {
        "ok": True, "data": str(target),
        "client_id": client_id, "force": force,
        "mensagem": "Batch iniciado em background",
    }


@router.post("/batch/vigilante")
async def rodar_vigilante(
    background_tasks: BackgroundTasks,
    dias_atras: int = Query(2, description="Quantos dias para trás verificar (padrão 2, máx 30)"),
    _=Depends(get_current_admin),
):
    """Varre os últimos N dias e preenche gaps de veículos sem cobertura completa.
    Usa force=False — dias já cobertos são ignorados rapidamente."""
    if dias_atras < 1 or dias_atras > 30:
        raise HTTPException(400, "dias_atras deve ser entre 1 e 30")
    from services.sync_service import vigilante_backfill
    background_tasks.add_task(vigilante_backfill, dias_atras)
    return {
        "ok": True,
        "dias_atras": dias_atras,
        "mensagem": f"Vigilante iniciado: verificando últimos {dias_atras} dias em background",
    }


# ── Export ────────────────────────────────────────────────────────────────────

@router.get("/clientes/template")
async def template_importacao(_=Depends(get_current_admin)):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    from io import BytesIO
    wb = Workbook()
    ws = wb.active
    ws.title = "Clientes"
    colunas = ["Nome*", "Razão Social", "CNPJ", "Login*",
               "KEY WESO", "Contato Nome", "Contato Email", "Contato Tel", "Observações"]
    for i, col in enumerate(colunas, 1):
        c = ws.cell(row=1, column=i, value=col)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="00AEEF")
        c.alignment = Alignment(horizontal="center")
        ws.column_dimensions[c.column_letter].width = max(len(col) + 4, 14)
    # Linha de exemplo
    ws.append(["Empresa Exemplo", "Empresa Exemplo Ltda", "00.000.000/0001-00",
               "empresa_ex", "",
               "João Silva", "[email protected]", "(11) 99999-9999", "Cliente teste"])
    for cell in ws[2]:
        cell.font = Font(color="888888", italic=True)
    ws.cell(row=2, column=1).value = "← Substitua com dados reais. Campos com * são obrigatórios. Senha do owner é gerada automaticamente."
    buf = BytesIO(); wb.save(buf); buf.seek(0)
    return StreamingResponse(buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=modelo_clientes.xlsx"})


@router.post("/clientes/importar")
async def importar_clientes(
    file: UploadFile = File(...),
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    from openpyxl import load_workbook
    from io import BytesIO
    content = await file.read()
    wb = load_workbook(BytesIO(content), data_only=True)
    ws = wb.active
    importados = 0
    erros = []
    credenciais = []
    for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if not any(row):
            continue
        nome, razao, cnpj, login, key, c_nome, c_email, c_tel, obs = (list(row) + [None]*9)[:9]
        if not nome or not login:
            erros.append({"linha": row_num, "motivo": "Campos obrigatórios: Nome, Login"})
            continue
        nome = str(nome).strip(); login = str(login).strip().lower()
        existe_c = await db.execute(select(Client).where(Client.login == login))
        if existe_c.scalar_one_or_none():
            erros.append({"linha": row_num, "motivo": f"Login '{login}' já cadastrado (cliente)"})
            continue
        existe_u = await db.execute(select(ClientUser).where(ClientUser.login == login))
        if existe_u.scalar_one_or_none():
            erros.append({"linha": row_num, "motivo": f"Login '{login}' já em uso (usuário)"})
            continue
        weso_key_enc = None
        if key:
            key = str(key).strip()
            try:
                async with httpx.AsyncClient(timeout=10) as hx:
                    r = await hx.get(f"{settings.weso_base_url}/Posicao/UltimaPosicao", params={"key": key})
                data = r.json()
                if data.get("HasError"):
                    erros.append({"linha": row_num, "motivo": f"KEY WESO inválida: {data.get('Result')}"})
                    continue
                weso_key_enc = encrypt_key(key)
            except Exception as e:
                erros.append({"linha": row_num, "motivo": f"Erro ao validar KEY: {str(e)[:80]}"})
                continue
        c = Client(nome=nome, login=login,
                   weso_key=weso_key_enc,
                   razao_social=str(razao) if razao else None,
                   cnpj=str(cnpj) if cnpj else None,
                   contato_nome=str(c_nome) if c_nome else None,
                   contato_email=str(c_email) if c_email else None,
                   contato_tel=str(c_tel) if c_tel else None,
                   observacoes=str(obs) if obs else None)
        db.add(c)
        await db.flush()
        senha_prov = _senha_owner(nome)
        owner = ClientUser(
            client_id=c.id, nome=nome, login=login,
            senha_hash=pwd_ctx.hash(senha_prov), is_owner=True,
        )
        db.add(owner)
        credenciais.append({"nome": nome, "login": login, "senha_provisoria": senha_prov})
        importados += 1
    await db.commit()
    return {"importados": importados, "erros": erros,
            "total_linhas": importados + len(erros),
            "credenciais": credenciais}


@router.get("/exportar/clientes")
async def exportar_clientes(
    formato: str = Query("xlsx"),
    busca:   Optional[str]  = Query(None),
    ativo:   Optional[bool] = Query(None),
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    from services.export_service import exportar_xlsx, exportar_pdf
    q = select(Client)
    if busca: q = q.where(Client.nome.ilike(f"%{busca}%") | Client.login.ilike(f"%{busca}%"))
    if ativo is not None: q = q.where(Client.ativo == ativo)
    q = q.order_by(Client.nome)
    result = await db.execute(q)
    clientes = result.scalars().all()

    colunas = ["ID", "Nome", "Login", "Veículos", "KEY WESO", "Status", "Criado em"]
    linhas = []
    for c in clientes:
        v = await db.execute(select(func.count()).where(Vehicle.client_id == c.id, Vehicle.ativo == True))
        linhas.append([c.id, c.nome, c.login, v.scalar(),
                        "Sim" if c.weso_key else "Não",
                        "Ativo" if c.ativo else "Inativo",
                        c.criado_em.strftime("%d/%m/%Y") if c.criado_em else ""])

    if formato == "pdf":
        buf = exportar_pdf("Clientes MoviChat", colunas, linhas)
        return StreamingResponse(buf, media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=clientes.pdf"})

    buf = exportar_xlsx("Clientes", colunas, linhas)
    return StreamingResponse(buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=clientes.xlsx"})


@router.get("/exportar/consumo")
async def exportar_consumo(
    formato: str = Query("xlsx"),
    _=Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    from services.export_service import exportar_xlsx, exportar_pdf
    result = await db.execute(select(Client).where(Client.ativo == True).order_by(Client.nome))
    clientes = result.scalars().all()

    colunas = ["Cliente", "Mensagens", "Tokens"]
    linhas = []
    for c in clientes:
        m = await db.execute(
            select(func.count(), func.sum(ChatSession.tokens_usados))
            .where(ChatSession.client_id == c.id))
        total_msgs, total_tokens = m.one()
        linhas.append([c.nome, total_msgs or 0, total_tokens or 0])

    if formato == "pdf":
        buf = exportar_pdf("Consumo MoviChat", colunas, linhas)
        return StreamingResponse(buf, media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=consumo.pdf"})

    buf = exportar_xlsx("Consumo", colunas, linhas)
    return StreamingResponse(buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=consumo.xlsx"})


@router.get("/exportar/logs")
async def exportar_logs(
    formato:   str            = Query("xlsx"),
    client_id: Optional[int]  = Query(None),
    resolvido: Optional[bool] = Query(None),
    _=Depends(get_current_admin), db: AsyncSession = Depends(get_db),
):
    from services.export_service import exportar_xlsx, exportar_pdf
    from models.weso_log import WesoErrorLog
    q = select(WesoErrorLog)
    if client_id: q = q.where(WesoErrorLog.client_id == client_id)
    if resolvido is not None: q = q.where(WesoErrorLog.resolvido == resolvido)
    q = q.order_by(WesoErrorLog.criado_em.desc()).limit(500)
    result = await db.execute(q)
    logs = result.scalars().all()

    nomes: dict = {}
    colunas = ["Data/Hora", "Cliente", "Tipo", "Erro", "Status"]
    linhas = []
    for l in logs:
        if l.client_id not in nomes:
            c = await db.get(Client, l.client_id)
            nomes[l.client_id] = c.nome if c else "—"
        linhas.append([
            l.criado_em.strftime("%d/%m/%Y %H:%M") if l.criado_em else "",
            nomes[l.client_id], l.tipo or "—",
            (l.mensagem_erro or "")[:120],
            "Resolvido" if l.resolvido else "Pendente",
        ])

    if formato == "pdf":
        buf = exportar_pdf("Logs WESO", colunas, linhas)
        return StreamingResponse(buf, media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=logs.pdf"})

    buf = exportar_xlsx("Logs WESO", colunas, linhas)
    return StreamingResponse(buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=logs.xlsx"})


# ── Gestão de motoristas (renomear RFID/iButton IDs) ─────────────────────────

class MotoristaUpdate(BaseModel):
    nome: str

@router.get("/clientes/{client_id}/motoristas")
async def admin_listar_motoristas(
    client_id: int,
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Motorista).where(Motorista.client_id == client_id).order_by(Motorista.nome)
    )
    return [
        {"id": m.id, "nome": m.nome, "id_externo": m.id_externo,
         "rfid_pendente": m.nome.startswith("ID ") and m.id_externo is not None,
         "ativo": m.ativo,
         "ultima_vez_visto": m.ultima_vez_visto.isoformat() if m.ultima_vez_visto else None}
        for m in result.scalars().all()
    ]


@router.put("/motoristas/{motorista_id}")
async def admin_renomear_motorista(
    motorista_id: int, body: MotoristaUpdate,
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    """Renomeia um motorista detectado por RFID/iButton."""
    m = await db.get(Motorista, motorista_id)
    if not m:
        raise HTTPException(404, "Motorista nao encontrado")
    nome = body.nome.strip()
    if not nome:
        raise HTTPException(400, "Nome nao pode ser vazio")
    m.nome = nome
    await db.commit()
    return {"ok": True, "nome": m.nome}


# ── Status dos Subs ───────────────────────────────────────────────────────────

@router.get("/subs/status")
async def status_subs(_=Depends(get_current_admin), db: AsyncSession = Depends(get_db)):
    """Retorna saúde de cada Sub: KEY, owner, veículos, posições 24h, erros 24h."""
    from models.position import Position
    from models.client_user import ClientUser

    # Postgres session = America/Sao_Paulo → func.now() e datetime.now() são ambos BRT
    brt_agora = datetime.now()
    h24_brt   = brt_agora - timedelta(hours=24)

    result = await db.execute(select(Client).where(Client.id != 1).order_by(Client.nome))
    clientes = result.scalars().all()

    subs = []
    for c in clientes:
        key_ok = bool(c.weso_key)

        owner_r = await db.execute(
            select(func.count()).select_from(ClientUser).where(
                ClientUser.client_id == c.id,
                ClientUser.is_owner == True,
                ClientUser.ativo == True,
            )
        )
        owner_ok = (owner_r.scalar() or 0) > 0

        veic_r = await db.execute(
            select(func.count()).where(Vehicle.client_id == c.id, Vehicle.ativo == True)
        )
        veiculos = veic_r.scalar() or 0

        ultimo_r = await db.execute(
            select(func.max(Position.coletado_em))
            .join(Vehicle, Position.vehicle_id == Vehicle.id)
            .where(Vehicle.client_id == c.id)
        )
        ultimo_sync = ultimo_r.scalar()

        pos_r = await db.execute(
            select(func.count(Position.id))
            .join(Vehicle, Position.vehicle_id == Vehicle.id)
            .where(Vehicle.client_id == c.id, Position.coletado_em >= h24_brt)
        )
        posicoes_recentes = pos_r.scalar() or 0

        erros_r = await db.execute(
            select(func.count()).where(
                WesoErrorLog.client_id == c.id,
                WesoErrorLog.resolvido == False,
                WesoErrorLog.criado_em >= h24_brt,
            )
        )
        erros_recentes = erros_r.scalar() or 0

        # Limiar de degradação — recalibrado 2026-07-15 (autorizado pelo
        # usuário). O valor de 10 (2026-07-03) tinha virado "estado normal":
        # olhando os últimos 10 dias reais, Moto Help variou 20-242 erros/dia
        # e XOMV 12-203 — a instabilidade crônica da WESO já documentada faz
        # praticamente todo dia passar de 10. 150 fica acima da faixa "ruim
        # mas normal" da maioria dos dias observados, sinalizando só quando
        # está pior que o já-ruim de costume. Ainda é um número fixo (não
        # proporcional ao tamanho da frota nem média móvel) — se o padrão da
        # WESO mudar de novo, este valor pode precisar de nova recalibração.
        LIMIAR_DEGRADADO = 150

        if not c.ativo:
            status_val = "INATIVO"
        elif not key_ok or not owner_ok or veiculos == 0:
            status_val = "PENDENTE"
        elif posicoes_recentes > 0 and erros_recentes <= LIMIAR_DEGRADADO:
            status_val = "LIVE"        # dados recentes, taxa de erro normal
        elif posicoes_recentes > 0:
            status_val = "DEGRADADO"   # dados ainda chegando, mas com erros acima do limiar
        elif erros_recentes > 0:
            status_val = "PROBLEMA"    # sem dados + erros ativos
        else:
            status_val = "ATENCAO"     # sem dados, sem erros (WESO fora ou cliente ocioso)

        subs.append({
            "id": c.id, "nome": c.nome, "ativo": c.ativo,
            "key_ok": key_ok, "owner_ok": owner_ok,
            "veiculos": veiculos,
            "posicoes_recentes": posicoes_recentes,
            "erros_recentes": erros_recentes,
            "ultimo_sync": ultimo_sync.isoformat() if ultimo_sync else None,
            "status": status_val,
        })

    return subs


# ── Scheduler status ──────────────────────────────────────────────────────────

@router.get("/scheduler/status")
async def status_scheduler(request: Request, _=Depends(get_current_admin)):
    """Retorna estado dos jobs do APScheduler."""
    scheduler = getattr(request.app.state, "scheduler", None)
    if not scheduler or not scheduler.running:
        return {"running": False, "jobs": []}

    NOMES = {
        "sync_5min":         "Sync 5min (UltimaPosicao)",
        "batch_madrugada_3h":"Batch Histórico de Ontem (03h BRT)",
        "batch_tarde_15h":   "Batch Histórico de Hoje (15h BRT)",
        "vigilante_21h":     "Vigilante Backfill (21h BRT)",
        "cleanup_diario":    "Cleanup Dados (06h BRT)",
        "canario_probe":     "Canário Probe (00/06/09/12/18h BRT)",
    }

    jobs = []
    for job in scheduler.get_jobs():
        jobs.append({
            "id":       job.id,
            "nome":     NOMES.get(job.id, job.id),
            "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
            "trigger":  str(job.trigger),
        })

    return {"running": True, "jobs": jobs}


# ── Consumo IA por provider ───────────────────────────────────────────────────

@router.get("/consumo-ia/{client_id}")
async def consumo_ia_cliente(
    client_id: int,
    dias: int = Query(30, ge=1, le=365),
    _=Depends(get_current_admin),
    db: AsyncSession = Depends(get_db),
):
    c = await db.get(Client, client_id)
    if not c:
        raise HTTPException(status_code=404, detail="Cliente não encontrado")

    desde = datetime.now() - timedelta(days=dias)
    result = await db.execute(
        select(ChatSession)
        .where(ChatSession.client_id == client_id, ChatSession.criado_em >= desde)
        .order_by(ChatSession.criado_em.desc())
    )
    sessoes = result.scalars().all()

    por_provider: dict = {}
    por_dia: dict = {}
    por_funcao: dict = {}
    for s in sessoes:
        prov  = s.provider_usado or "desconhecido"
        tok   = s.tokens_usados or 0
        if prov not in por_provider:
            por_provider[prov] = {"queries": 0, "tokens": 0}
        por_provider[prov]["queries"] += 1
        por_provider[prov]["tokens"]  += tok

        dia = s.criado_em.strftime("%Y-%m-%d") if s.criado_em else "desconhecido"
        if dia not in por_dia:
            por_dia[dia] = {"queries": 0, "tokens": 0}
        por_dia[dia]["queries"] += 1
        por_dia[dia]["tokens"]  += tok

        # funcao_usada só existe pra queries roteadas por tool-call (pipeline
        # DeepSeek único, ver MOVICHAT.md); resolvers 0-custo e respostas sem
        # tool ficam em "sem_ferramenta" -- não é erro, é resposta direta.
        func = s.funcao_usada or "sem_ferramenta"
        if func not in por_funcao:
            por_funcao[func] = {"queries": 0, "tokens": 0}
        por_funcao[func]["queries"] += 1
        por_funcao[func]["tokens"]  += tok

    return {
        "cliente": {"id": c.id, "nome": c.nome, "plano_llm": c.plano_llm or 2},
        "periodo_dias": dias,
        "por_provider": por_provider,
        "por_dia": [
            {"data": k, **v}
            for k, v in sorted(por_dia.items(), reverse=True)
        ],
        "por_funcao": [
            {"funcao": k, **v}
            for k, v in sorted(por_funcao.items(), key=lambda x: x[1]["queries"], reverse=True)
        ],
        "totais": {
            "queries": len(sessoes),
            "tokens": sum(s.tokens_usados or 0 for s in sessoes),
        },
    }
