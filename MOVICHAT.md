# MoviChat — Documentação de Referência

> Atualizado em: 15/07/2026
> Fonte de verdade: VPS 212.85.17.184 — nenhum código local.

---

## O que é

MoviChat é uma plataforma SaaS de gestão de frotas com IA. Cada empresa contratante
(cliente) acessa um painel web próprio que consolida dados de rastreamento (via API WESO),
permite consultas em linguagem natural (DeepSeek com function calling), e exibe histogramas, eventos e
relatórios — tudo isolado por `client_id`.

---

## Acesso

| Item | Valor |
|------|-------|
| URL pública | http://212.85.17.184:8003 |
| SSH operacional | `ssh vps` → claude@212.85.17.184 |
| SSH root | `ssh vps-root` → só com autorização explícita |
| Projeto na VPS | `/home/claude/IA_agente_Movichat/` |
| Admin web | http://212.85.17.184:8003/admin/ |
| Login admin | `admin` / **[senha no .env — rotacionar, circulou]** |

---

## Stack

| Camada | Tecnologia |
|--------|-----------|
| Backend | FastAPI (Python 3.12) · uvicorn 2 workers · porta 8002 |
| Proxy | Nginx → 8003 externo para 8002 interno |
| Processo | **Supervisor** (`ia-agente-movichat`, autostart=true, autorestart=true) |
| Banco | PostgreSQL · database `ia_agente_movichat` · user `ia_movichat` |
| ORM | SQLAlchemy async + Alembic (migration head: `e5f6a7b8c9d0`) |
| LLM | DeepSeek `deepseek-v4-flash` (thinking desligado) — único provider ativo (`LLM_PROVIDER=deepseek`, `LLM_STRATEGY=single`), function calling em todo pedido |
| LLM desligado | Groq — código/abstração preservados (`_PROVIDERS`, `RoutingStrategy.FALLBACK`) pra reativar como fallback via `.env` sem mudar código, se necessário |
| Rastreamento | API WESO `http://apirota.wesotecnologia.com.br` |
| Design | Slate Pro · Inter font · Bootstrap Icons 1.11.3 |

---

## Arquitetura: MoviChat Matriz

O **Matriz** é a instância única que roda na VPS e serve **todos** os clientes.
Não existe deploy por empresa — um único processo FastAPI atende tudo, isolado
por `client_id` no banco e no token JWT.

```
Internet
   │
   ▼
Nginx :8003  ──────────────────────────────────────┐
   │                                               │
   ▼                                               │
FastAPI :8002 (2 workers)                          │
   │                                               │
   ├── /               → login.html                │
   ├── /painel         → painel.html  ◄── PAINEL   │
   ├── /admin/         → admin/       ◄── ADMIN    │
   ├── /api/auth/*     → JWT (admin | client)      │
   ├── /api/admin/*    → gestão de clientes        │
   ├── /api/client/*   → dados isolados por JWT    │
   └── /static/*       → CSS, JS, imagens          │
                                                   │
PostgreSQL (mesmo host)                            │
   ├── clients          (empresas contratantes)    │
   ├── client_users     (usuários por empresa)     │
   ├── vehicles         (veículos por empresa)     │
   ├── positions        (histórico WESO, 761k+)    │
   ├── vehicle_current_status  (última posição)    │
   ├── vehicle_daily_summary   (resumo diário)     │
   ├── fleet_context_cache     (contexto LLM)      │
   ├── ocorrencias      (eventos/alertas, 162k+)   │
   ├── motoristas       (RFID/iButton)             │
   ├── chat_sessions    (histórico de chat)        │
   ├── weso_error_logs  (erros de sync)            │
   └── fleet_live_query (controle consultas WESO)  │
                                                   │
Scheduler (APScheduler — dentro do FastAPI)        │
   ├── */5 min      → UltimaPosicao WESO → vehicle_current_status + fleet_context_cache
   ├── 00:00 BRT    → Batch noturno: ConsultaVeiculo de ontem (00h–23h)
   ├── 12:00 BRT    → Batch parcial: ConsultaVeiculo de hoje (00h–12h)
   ├── 20:00 BRT    → Batch tarde: ConsultaVeiculo de hoje (09h–20h)
   ├── */3h +30min  → Vigilante curto: preenche gaps dos últimos 2 dias
   ├── 10:00 BRT    → Vigilante longo: preenche gaps dos últimos 3 dias
   └── 06:00 BRT    → Cleanup: positions 12m, weso_error_logs 90d, chat_sessions 12m
```

---

## Arquitetura LLM — pipeline único DeepSeek + tool calling (desde 15/07/2026)

**A cascata antiga de 4 camadas (L0 regex → L1 Groq-SQL → L2a DeepSeek-função → L2b DeepSeek/Groq livre) foi removida.** Motivo: o L0 casava por substring de trigger sem entender qualificadores — "quantos veículos **em Campinas**" batia cego no gatilho de "quantos veículos" e ignorava a cidade, retornando o total da frota. E quando nada no catálogo fixo casava, a pergunta caía no L2b, que tinha acesso só a um snapshot estático (posição atual + resumo de ontem) sem nenhuma ferramenta — por isso perguntas como "teve algum veículo em São Paulo?" voltavam "não há dados de localização", mesmo o histórico completo existindo em `positions`. Ver auditoria de 15/07/2026 (client Tessile) que motivou a mudança.

Pipeline atual — toda pergunta segue o mesmo caminho:

```
Pergunta do usuário
       │
       ▼
System prompt = MAPA DA BASE (schema_map.py, estático) + instruções + dados do cliente + bloco VEÍCULOS
       │
       ▼
DeepSeek decide: chamar uma ferramenta do catálogo OU responder direto
       │
       ├── ferramenta tipo "resolver" (ex-L0: total_veiculos, lista_veiculos, localizacao_veiculo...)
       │     → resposta pronta a partir do contexto já em cache, 0 SQL extra → provider "deepseek-function"
       │
       ├── ferramenta tipo SQL (ex-L1/L2: rankings, buscar_veiculos_avancado...)
       │     → query_executor roda o SQL param-bound → resultado volta pro DeepSeek formatar
       │     → provider "deepseek-sql"
       │     (loop de até 3 rodadas — o DeepSeek pode refinar e chamar outra ferramenta
       │      se o primeiro resultado não bastar, ex: pediu "hoje" e quer estreitar pra "agora")
       │
       └── nenhuma ferramenta chamada → resposta livre a partir do mapa/contexto → provider "deepseek"
```

**`clients.plano_llm` não tem mais efeito no roteamento** — a coluna continua existindo no banco mas é ignorada; todo cliente recebe o catálogo completo como ferramentas.

**Ferramenta de busca flexível (`buscar_veiculos_avancado`):** generaliza a antiga `busca_veiculos_por_endereco` (que só aceitava 1 rua + 1 data) pra aceitar local (rua/bairro/**cidade**) + intervalo de datas + velocidade mínima, todos opcionais e combináveis. Cobre "quem esteve em Campinas essa semana", "quem ultrapassou 120km/h hoje", "quem passou pela Faria Lima entre ontem e hoje" — casos que antes caíam em ferramenta errada ou não tinham ferramenta nenhuma. As descrições das ferramentas de contagem/lista simples (`total_veiculos`, `lista_veiculos`, `localizacao_veiculo`) foram reforçadas explicitamente pra não serem escolhidas quando a pergunta cita um local — esse é o tipo de colisão mais provável (achado no teste de regressão).

**Achados do teste de regressão (guardar pra não reintroduzir):**
- `max_tokens` baixo (300) numa rodada "não-final" do loop de tool-calling corta respostas tabulares no meio — a resposta final de verdade geralmente sai logo depois de 1 tool call, não necessariamente na última rodada possível. `max_tokens` agora é generoso (`max(params.max_tokens, 900)`) em **toda** rodada; só `tools`/`tool_choice` mudam (desabilitados na última rodada, força texto).
- Desabilitar `tools` no meio do loop (achando que a próxima resposta seria só texto) faz o DeepSeek tentar emitir sintaxe de tool-call mesmo assim, e os tokens especiais vazam como texto puro na resposta — por isso `tools` fica habilitado em toda rodada exceto a última.
- `LLMParams.max_tokens` default subiu de 512 → 900 (o DeepSeek agora formata a resposta final ele mesmo, sem Groq — precisa do mesmo respiro que o formatador antigo tinha).

**Custo — atenção:** tokens por mensagem subiram de ~3-5k (médio antes, com Groq absorvendo parte do volume) para ~11-12k (medido no teste de regressão pós-mudança) — o mapa da base + catálogo completo + bloco VEÍCULOS completo vão em toda chamada, e perguntas que envolvem SQL fazem 2 chamadas ao DeepSeek (seleção + formatação). Preço real (`deepseek-v4-flash`, checado em 15/07/2026): $0,14/1M tokens de entrada (cache miss) / $0,0028/1M (cache hit) / $0,28/1M de saída — no pior caso (sem cache), ~$0,0017-0,002/mensagem. Não há mais fallback pra Groq absorvendo parte do custo. Ainda não há limite diário de uso configurado — ver Pendências.

**Migração de modelo (15/07/2026):** a DeepSeek desativa os nomes `deepseek-chat` e `deepseek-reasoner` em **2026-07-24 15:59 UTC**. Código migrado pra `model="deepseek-v4-flash"` + `extra_body={"thinking": {"type": "disabled"}}` (reproduz o comportamento não-pensante do `deepseek-chat` antigo — thinking ligado aumentaria custo/latência à toa pra consultas objetivas de frota) em `services/llm/gateway.py` e `services/llm/providers/deepseek.py`. Testado com a mesma regressão de 7 perguntas antes de considerar pronto — resultado equivalente ao `deepseek-chat`. **Não reverter pro nome antigo** mesmo que pareça "mais estável" — ele para de funcionar de vez após a data acima.

**Arquivos chave:**
- `services/llm/schema_map.py` — mapa estático da base (tabelas, campos, o que existe/não existe), injetado no topo do system prompt em toda chamada
- `services/query_catalog.py` — catálogo de ferramentas (function calling), sem mais L0/L1/L2 como conceito de roteamento — `layer` e `triggers` viraram metadado histórico, não usados
- `services/query_executor.py` — SQL handlers param-bound por ferramenta
- `services/query_router.py` — só `RESOLVERS` (respostas 0-custo a partir do contexto) + helpers de extração de placa/dias (fallback)
- `services/llm/gateway.py` — pipeline único: monta prompt, chama DeepSeek com tools, executa a ferramenta escolhida, loop de até 3 rodadas
- `services/context_builder.py` — monta `fleet_context_cache` (snapshot JSON da frota — ainda usado pro bloco VEÍCULOS do prompt)
- `models/chat.py` — `chat_sessions.funcao_usada` (nova coluna, migration `e5f6a7b8c9d0`) registra qual ferramenta respondeu cada mensagem, base pro medidor de consumo por item do catálogo (ainda não construído — ver Pendências)

---

## MoviChat Sub (por empresa)

Cada empresa contratante é um **Sub** — uma fatia isolada do Matriz.
Não há instalação separada. O Sub existe como dados no banco + KEY WESO cadastrada.

### O que um Sub tem

| Item | Descrição |
|------|-----------|
| `client_id` | Identificador único no banco |
| KEY WESO | Credencial de rastreamento (Fernet-criptografada com `ENCRYPTION_KEY`) |
| Veículos | Importados automaticamente via UltimaPosicao |
| Usuários | Mínimo 1 owner + N operadores (tabela `client_users`) |
| Painel | Mesmo painel.html, dados filtrados pelo JWT |
| Chat IA | Contexto isolado — o LLM nunca mistura dados entre Subs |
| Ocorrências | Eventos WESO filtrados por `client_id` |
| Relatórios | Exportação XLSX/PDF dos dados do próprio Sub |

### Ciclo de vida de um Sub

```
Admin cria cliente → cola KEY WESO → sistema auto-cria owner + senha provisória
       ↓
Scheduler sincroniza posições a cada 5 min + batch noturno
       ↓
Owner troca senha provisória e cria usuários operadores pelo painel (Minha Conta)
       ↓
Operadores acessam /painel → dashboard, veículos, eventos, relatórios, chat
       ↓
(opcional) Admin desativa cliente → ativo=false → acesso bloqueado
```

---

## Clientes ativos (25/06/2026)

| ID | Nome | Ativo | Veículos | Login owner | Observação |
|----|------|-------|----------|-------------|------------|
| 1 | Administrador | não | — | — | sem usuário Sub |
| 2 | Moto Help | **sim** | 77 | motohelp | — |
| 3 | XOMV | **sim** | 109 | xomv | maior frota; contexto ~12.5k chars → bypass Groq → DeepSeek |
| 5 | Teste Audit Editado | não | 0 | — | cliente de teste; inativo |
| 6 | Damasco Penna | não | 17 | damascopenna | inativo no DB |
| 7 | REMOVERDE | sim | 0 | removerde | sem WESO key — aguardando credencial |

> Senhas não documentadas aqui por segurança. Senha provisória segue regra
> `primeirapalavra.DDMMYY`, **sempre em minúscula** desde 18/08 (antes copiava
> a caixa do nome cadastrado). Ver `Guia_Novos_Sub.md`.
> Para resetar, usar `PUT /api/admin/clientes/{id}/usuarios/{uid}` com novo `senha`.

---

## Estrutura de arquivos na VPS

```
/home/claude/IA_agente_Movichat/
│
├── main.py                     ← FastAPI app: routers + scheduler + mounts
├── config.py                   ← Settings (lê .env via pydantic-settings)
├── database.py                 ← Engine async + get_db dependency
├── .env                        ← secrets (DB, JWT_SECRET, ENCRYPTION_KEY, GROQ_KEY, DEEPSEEK_KEY)
├── requirements.txt
├── alembic.ini
│
├── alembic/versions/           ← 7 migrations aplicadas
│   ├── cf03502eb8dc_initial.py
│   ├── 2b5b59123891_admin_users_weso_logs_live_query.py
│   ├── d762fc609b8e_etapas_18_21_client_fields.py
│   ├── a9f3e1b2c4d5_etapas_25_27_28.py
│   ├── b2c3d4e5f6a7_etapa24_client_users.py
│   ├── c1d2e3f4a5b6_etapa28_motid_rfid.py
│   └── d4e5f6a7b8c9_etapa30_ocorrencias.py  ← HEAD
│
├── models/
│   ├── client.py               ← Client (empresa)
│   ├── client_user.py          ← ClientUser (pessoa, login, is_owner)
│   ├── admin_user.py           ← AdminUser
│   ├── vehicle.py              ← Vehicle + VehicleCurrentStatus
│   ├── motorista.py            ← Motorista (RFID/iButton auto-registrado)
│   ├── position.py             ← Position + VehicleDailySummary
│   ├── chat.py                 ← ChatSession + FleetContextCache
│   ├── ocorrencia.py           ← Ocorrencia (eventos WESO)
│   ├── weso_log.py             ← WesoErrorLog
│   └── live_query.py           ← FleetLiveQuery
│
├── routers/
│   ├── auth.py                 ← POST /api/auth/login → JWT (tipo: admin | client)
│   ├── admin.py                ← CRUD clientes, sync manual, consumo, exportação
│   ├── usuarios.py             ← gestão admin_users
│   ├── client_usuarios.py      ← GET/POST/PUT/DELETE /api/client/usuarios
│   ├── acoes.py                ← ações rápidas: placas, posição, motoristas
│   ├── histograma.py           ← GET /api/client/histograma?placa=&data= (BRT)
│   ├── ocorrencias.py          ← /api/client/eventos (admin não tem tela própria — ver Armadilhas)
│   ├── relatorios.py           ← 5 relatórios + export XLSX/PDF
│   ├── chat.py                 ← POST /api/chat/mensagem → LLM gateway
│   ├── logs.py                 ← logs de erros WESO
│   └── weso.py                 ← POST /api/weso/validar-key
│
├── services/
│   ├── sync_service.py         ← batch noturno/parcial + sync 5min + auto-registro motoristas
│   ├── weso_client.py          ← HTTP WESO, extrair_placa, is_redundante
│   ├── context_builder.py      ← monta fleet_context_cache para o LLM
│   ├── ocorrencia_service.py   ← detecta e salva ocorrências WESO
│   ├── crypto_service.py       ← Fernet encrypt/decrypt KEY WESO (usa ENCRYPTION_KEY)
│   ├── export_service.py       ← gera XLSX e PDF
│   ├── query_catalog.py        ← catálogo de ferramentas (function calling) — `layer`/`triggers` são metadado histórico, não roteiam mais nada
│   ├── query_executor.py       ← handlers SQL param-bound por ferramenta
│   ├── query_router.py         ← RESOLVERS (respostas 0-custo) + helpers de extração (fallback)
│   └── llm/
│       ├── gateway.py          ← pipeline único: monta prompt, chama DeepSeek c/ tools, executa ferramenta, loop até 3 rodadas
│       ├── schema_map.py       ← mapa estático da base injetado no system prompt
│       ├── params.py           ← parâmetros de geração (max_tokens default 900)
│       └── providers/
│           ├── base.py
│           ├── groq.py         ← desligado (LLM_PROVIDER=deepseek) — código preservado pra fallback futuro
│           └── deepseek.py     ← único provider ativo
│
└── frontend/
    ├── login.html              ← tela de login (redireciona por tipo JWT)
    ├── painel.html             ← PAINEL PRINCIPAL (dashboard, veículos, eventos, MoviChat IA, etc.)
    ├── static/
    │   ├── css/theme.css       ← design Slate Pro (variáveis CSS, componentes)
    │   ├── js/app.js           ← api(), auth helpers, toast, sidebar toggle
    │   └── img/movisat_logo.png
    └── admin/
        ├── index.html          ← admin dashboard
        ├── clientes.html       ← CRUD clientes + drawer veículos + importação XLSX
        ├── consumo.html        ← métricas de uso por cliente
        ├── logs.html           ← erros WESO
        └── usuarios.html       ← gestão admin_users
```

---

## Painel (painel.html) — seções ativas

| Seção | Rota API principal | Descrição |
|-------|--------------------|-----------|
| Dashboard | `/api/client/acoes/ultima-posicao` | Tabela resumo da frota em tempo real |
| Veículos | `/api/client/acoes/ultima-posicao` | Cards ou lista; drawer com histograma 24h por placa |
| Motoristas | `/api/client/acoes/motoristas` | Lista de motoristas RFID/iButton |
| Eventos | `/api/client/eventos` | Ocorrências WESO (alertas, críticos, info) |
| Relatórios | `/api/client/relatorios/*` | Resumo frota, excesso velocidade, ociosidade (XLSX/PDF) |
| MoviChat IA | `/api/chat/mensagem` | Chat com DeepSeek (function calling automático) sobre dados da frota |
| Minha Conta | `/api/client/usuarios` | Perfil + gestão de usuários da empresa |

---

## Workflow de edição (sem código local)

Todo o código está **exclusivamente na VPS**. Para editar:

```bash
# 1. Baixar o arquivo para editar
scp -i ~/.ssh/id_ed25519_vps claude@212.85.17.184:/home/claude/IA_agente_Movichat/frontend/painel.html C:\code\movichat\painel.html

# 2. Editar localmente com as ferramentas do Claude Code

# 3. Enviar de volta — SEMPRE via PowerShell (Git Bash trunca arquivos CRLF)
# No PowerShell:
scp -i "$env:USERPROFILE\.ssh\id_ed25519_vps" "C:\code\movichat\painel.html" "claude@212.85.17.184:/home/claude/IA_agente_Movichat/frontend/painel.html"

# Para .py: reiniciar o serviço após o scp
ssh vps-root "supervisorctl restart ia-agente-movichat"

# Verificar que o arquivo chegou completo
ssh vps "wc -l ~/IA_agente_Movichat/routers/arquivo.py"
```

> NUNCA editar JS/HTML via heredoc SSH — causa corrupção de template literals.
> NUNCA usar scp via Git Bash/Bash para .py — trunca arquivos com CRLF. Usar PowerShell.

---

## APIs admin relevantes

| Endpoint | Descrição |
|----------|-----------|
| `POST /api/admin/batch/historico?data_str=YYYY-MM-DD&client_id=N&force=true` | Re-sync manual de uma data específica |
| `POST /api/admin/batch/vigilante?dias_atras=N` | Vigilante manual (1–30 dias) |
| `POST /api/admin/sync/{client_id}` | Sync imediato de posições para um cliente |
| `GET /api/admin/subs/status` | Saúde de cada Sub: KEY, owner, veículos, pos24h, erros24h, status LIVE/ATENCAO/PENDENTE/PROBLEMA/INATIVO |
| `GET /api/admin/scheduler/status` | Jobs do APScheduler: nome, próximo run, trigger |
| `PUT /api/admin/clientes/{id}/usuarios/{uid}` | Editar usuário de um Sub (nome, login, senha) |

## Regras do sync WESO

- `sync_5min`: dia considerado **completo** se tiver posições após 20h BRT — só então o batch noturno pula o WESO
- Erros por veículo logados em `weso_error_logs` com tipo `batch_veiculo` (placa + erro)
- `idCartao` do `ConsultaVeiculo` pode ser hex string — convertido para `None` antes do INSERT
- Vigilante automático cobre quedas de até **3 dias** sem intervenção manual
- **Rate limit de 62s entre chamadas WESO é por `client_id`, criado dinamicamente** (`_rate_locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)` em `weso_client.py`) — não é uma lista fixa de clientes conhecidos. Todo `client_id` novo ganha seu próprio lock na primeira chamada, automaticamente.
- **Todo job de sync (`sync_5min`, os 2 batches diários, vigilante, `canario_probe`) seleciona clientes via `WHERE ativo=True AND weso_key IS NOT NULL` a cada execução** (`sync_service.py`) — não há lista fixa nem cache. Um Sub novo entra no ciclo de sync automaticamente assim que `ativo=True` e `weso_key` estiverem setados, sem precisar reiniciar o serviço nem tocar em código.

## Pendências

| # | Item | Status |
|---|------|--------|
| M1 | Onboarding em 1 chamada | ✅ Fechado — `POST /admin/clientes?batch=true` já faz tudo |
| E4 | Email diário de resumo (`/api/chat/resumo-email`) | 🚫 **Encerrado 18/08 por decisão do usuário** — *"ignore demandas de e-mail, ele não dispara nada ainda"*. Não reabrir |
| 12 | HTTPS + Certbot | ✅ Fechado — `https://movichat.movisat.com.br` ativo desde 2026-07-02 |
| 31 | Cercas virtuais | ⏳ **PENDENTE, reconfirmado em 18/08.** Modal de criação (endereço+raio) e aba Notificações fechados em 2026-07-15 e testados ponta a ponta. **Falta o mapa** — o desenho visual da cerca. O botão existe no `painel.html`, desabilitado |
| 33 | `idCartao` em positions — validação/documentação | ✅ **Fechado — conferido em 18/08, já estava pronto.** Conversão `try/int()` com fallback `None` em `services/sync_service.py:405-409`; documentado no `Guia_API_WESO.md` em três lugares (tabela de campos, nota de comportamento e armadilha W3). O item seguia aberto sem ter mais o que fazer |
| 34 | Alertas push (Web Push) | Pendente — sem direcionamento ainda |
| 38 | Limite diário/mensal de uso DeepSeek (toast informativo, 1.100.000/dia e 33.000.000/mês) | ✅ Fechado 2026-07-15 — `admin.py` + `admin/index.html`/`consumo.html` |
| 39 | Medidor de consumo por item do catálogo (dashboard usando `chat_sessions.funcao_usada`) | ✅ Fechado 2026-07-15 — seção "Por função do catálogo" em `admin/consumo.html`, testada ponta a ponta com mensagem real (bateria_baixa_frota persistiu e apareceu no dashboard) |
| 40 | Rotina semanal de snapshots/sugestão de relatório a partir do que o cliente mais pergunta | ⏳ **PENDENTE, reconfirmado em 18/08.** O item 39, de que dependia, está fechado desde 15/07 — não há mais bloqueio técnico |
| 41 | **Interior Litoral (client_id 9)** — Sub criado em 18/08, status `PENDENTE` | ⏳ **Aguarda a chave WESO do cliente.** Ativar com `scripts/ativar_interiorlitoral.py`, que valida a chave contra a WESO **antes** de gravar. Cadastro já completo com os dados da WESO (cliente 9950) |

---

## API WESO — referência de campos

Ver **[Guia_API_WESO.md](Guia_API_WESO.md)** para documentação completa dos dois endpoints (`UltimaPosicao` e `ConsultaVeiculo`): campos capturados, campos ignorados, armadilhas e comportamentos confirmados em produção.

---

## Armadilhas conhecidas

- **`clients.senha_hash` não usada**: coluna existe mas nullable/vazia — auth usa `client_users.senha_hash`. Para trocar senha de owner: `PUT /api/admin/clientes/{id}/usuarios/{owner_id}`.
- **`POST /admin/clientes` auto-cria owner**: criar cliente também cria `ClientUser` owner com `is_owner=True` e senha provisória `primeirapalavra.DDMMYY` (minúscula desde 18/08). Resposta inclui `owner_senha_provisoria`.
- **Scheduler timezone**: APScheduler usa **BRT (UTC-3)**, não UTC. `hour=0` = meia-noite BRT.
- **Senha com `$` no psql**: bcrypt hash começa com `$2b$` — usar Python+passlib via stdin ou API.
- **asyncpg + hash bcrypt**: asyncpg interpreta `$2` como placeholder — usar psql direto para INSERTs de senha.
- **WESO `"end"` field**: sempre vazio em UltimaPosicao — usar tabela `positions` como fallback.
- **BRT vs UTC em `coletado_em`**: posições armazenadas com timestamp BRT como naive datetime — não converter sem migração.
- **Heredoc HTML/JS via SSH**: corrompe template literals — sempre scp local→VPS.
- **`idCartao` hex no ConsultaVeiculo**: campo `mot_id` é INTEGER — converter com `try/int()` antes do INSERT.
- **`decrypt_key` falha explícita**: se `ENCRYPTION_KEY` mudar, sync do Sub falha com ValueError — não há fallback silencioso.
- **Timestamps BRT**: `context_builder.py` e `sync_service.py` usam `datetime.now()` (BRT local). Postgres session = `America/Sao_Paulo`. Usar `datetime.utcnow()` causaria timestamps ~3h no futuro.
- **WESO KEY nos logs**: `httpx` logava URLs completas com `?key=<KEY>`. Suprimido via `logging.getLogger("httpx").setLevel(logging.WARNING)` em `main.py` — não reverter.
- **Motoristas WESO**: API WESO envia `motId` (número) mas NÃO `mot` (nome). O sync cria `nome='ID XXXXX'`. Nomes reais não chegam via API — limitação do WESO. O gateway filtra entradas `'ID XXXXX'` do system prompt.
- **Groq bypass (XOMV)**: contexto com 109 veículos ≈ 12.500 chars > limiar de 12.000 → todas as queries XOMV vão direto ao DeepSeek (sem passar por Groq).
- **`ENCRYPTION_KEY`**: nome correto no `.env` (não `FERNET_KEY` como aparece em alguns guias antigos).
- **Admin não tem tela de Ocorrências/Eventos** (removida em 13/07/2026 — era `/admin/ocorrencias` + `/admin/eventos`, servida por `ocorrencias.html`, hoje deletada): fazia sentido pro cliente (frota própria), não pro admin — quem monitora API/sync no admin é o dashboard (`/admin/subs/status`, status DEGRADADO). A detecção de eventos (`ocorrencia_service.py`) e as rotas `/api/client/eventos/*` continuam intactas, servindo só `painel.html`.
- **Sem tema escuro**: `toggleTheme()`/`initTheme()` e o bloco `[data-theme="dark"]` foram removidos de `app.js`/`theme.css` em 13/07/2026 — todo o front (admin, painel, chat, login) é fixo em tema claro, igual já era o padrão do `painel.html`. Não reintroduzir um toggle sem alinhar com o usuário antes.
- **Front do admin usa Bootstrap Icons + Inter** desde 13/07/2026 (antes usava emoji Unicode cru e não carregava a fonte, mesmo a doc de Design já dizendo Slate Pro/Inter/Bootstrap Icons) — todas as páginas em `frontend/admin/*.html` agora carregam os mesmos CDNs que `painel.html`.
- **Loop de tool-calling do DeepSeek (`gateway.py::_run_tools`)**: `max_tokens` precisa ser generoso em TODA rodada, não só na última — a resposta final normalmente sai logo após 1 tool call, que não é necessariamente a última rodada possível. E `tools` precisa ficar habilitado em toda rodada menos a última — desabilitar cedo demais faz o DeepSeek vazar sintaxe de tool-call como texto puro na resposta. Ver seção Arquitetura LLM.
- **`clients.plano_llm` não tem mais efeito** desde 15/07/2026 — a coluna existe no banco mas nada em `gateway.py`/`query_router.py` lê ela pra rotear. Se reaparecer pergunta sobre "cliente no plano X", é só um valor morto no banco, não um controle de acesso ativo.
- **`chat.html` e a rota `GET /chat` foram removidos em 13/07/2026** — eram a interface original do cliente (pré-`painel.html`), superada por completo: `painel.html` tem reimplementação equivalente na aba "MoviChat IA" (`chatEnviar()`/`chatAcao()`), mais abas dedicadas pro resto (Veículos, Relatórios, Eventos) que o `chat.html` fazia tudo misturado numa página só. Confirmado antes de remover: zero links internos apontavam pra `/chat` (nem `login.html`, que já mandava cliente direto pra `/painel`); nenhuma API exclusiva ficou órfã (`routers/chat.py`, `/api/chat/mensagem` etc. continuam servindo o painel normalmente). Se reaparecer referência a `/chat` em algum lugar do código, é resquício — não recriar sem alinhar com o usuário.

---

## Banco de dados — conexão direta

```bash
# NUNCA senha em linha de comando. Script Python lendo DATABASE_URL do .env
# (padrao usado nas auditorias de 2026-07-29) ou ~/.pgpass com chmod 600.
```

> `psql -U ia_movichat` sem `-h 127.0.0.1` falha (peer auth).
