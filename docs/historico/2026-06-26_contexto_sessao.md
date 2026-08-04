> ARQUIVADO em 2026-07-29. Documento de 26/06, obsoleto desde a auditoria de 15/07.
> Credenciais que estavam aqui em texto puro foram removidas — as senhas expostas
> precisam ser ROTACIONADAS (o arquivo circulou). Estado atual: MOVICHAT.md.

# MoviChat — Contexto para Próxima Sessão

> Gerado em: 26/06/2026 (atualizado 19:50h) — leia antes de qualquer ação.

> ⚠️ **DESATUALIZADO (achado na auditoria de 2026-07-15) — não usar como referência de estado atual.**
> Este arquivo ficou parado em 26/06/2026: mostra Moto Help/XOMV como "pausados" (estão ativos desde então),
> descreve a cascata L0/L1/L2a/L2b (removida em 15/07/2026) e Alembic head desatualizado.
> **Fonte de verdade atual é `MOVICHAT.md`** — ler esse arquivo antes de qualquer ação, não este.
> Conteúdo abaixo preservado só como registro histórico da sessão de 26/06.

---

## Identidade do projeto

**MoviChat** é uma plataforma SaaS B2B de gestão de frotas com IA, rodando em VPS única.
Não há Harmonit neste projeto. WESO envia telemetria diretamente; os dados ficam no PostgreSQL local.
Um único FastAPI serve todos os clientes (multi-tenant por `client_id`).

---

## Acesso

| Item | Valor |
|------|-------|
| SSH claude | `ssh vps` → claude@212.85.17.184 |
| SSH root | `ssh vps-root` → root@212.85.17.184 (**só com autorização explícita do usuário**) |
| Projeto VPS | `/home/claude/IA_agente_Movichat/` |
| URL pública | http://212.85.17.184:8003 |
| Admin web | http://212.85.17.184:8003/admin/ · login `admin` / **[REMOVIDO 2026-07-29 — rotacionar]** |
| XOMV (owner) | login `xomv` / **[REMOVIDO 2026-07-29 — rotacionar]** |
| Damasco (owner) | login `damascopenna` / **[REMOVIDO 2026-07-29 — rotacionar]** (cliente **inativo** no DB) |
| DB | `ia_agente_movichat` / user `ia_movichat` / senha **[REMOVIDO 2026-07-29 — ler do .env]** |
| Venv | `/home/claude/IA_agente_Movichat/venv/` |
| Processo | Supervisor `ia-agente-movichat` (autostart=true) |
| Restart | `ssh vps-root "supervisorctl restart ia-agente-movichat"` |

---

## Stack atual (26/06/2026)

- FastAPI porta 8002 · Nginx 8003→8002 · 2 uvicorn workers via Supervisor
- PostgreSQL local · SQLAlchemy async · Alembic (HEAD: `d4e5f6a7b8c9`)
- LLM principal: Groq `openai/gpt-oss-20b` (A1 aplicado 26/06) · DeepSeek `deepseek-chat` para L2a/L2b
- Scheduler: APScheduler rodando em **apenas 1 worker** (file lock `/tmp/movichat_scheduler.lock`)
- Logs com timestamp desde 26/06/2026 · httpx setLevel(WARNING) — chaves WESO suprimidas nos logs

---

## Clientes no banco (26/06/2026)

| ID | Nome | Ativo | Veículos | Plano LLM | Observação |
|----|------|-------|----------|-----------|------------|
| 2 | Moto Help | **pausado** | 77 | 3 (DeepSeek) | desativado pelo admin p/ fim de semana |
| 3 | XOMV | **pausado** | 109 | 3 (DeepSeek) | desativado pelo admin p/ fim de semana |
| 5 | Teste Audit Editado | não | 0 | — | cliente de teste |
| 6 | Damasco Penna | não | 17 | — | — |
| 7 | REMOVERDE | não | 0 | — | sem WESO key — aguardando credencial |

> **Para reativar no início da semana:** `UPDATE clients SET ativo = true WHERE id IN (2, 3);`
> Ou via painel admin → botão ▶ ao lado de cada cliente.

---

## Arquitetura LLM — Cascade Router 4 camadas

```
Pergunta
  │
  ▼ L0  db-direct       — trigger exato (best-match por trigger mais longo) → 0 tokens
  ▼ L1  groq-sql        — só plano_llm == 2 · Groq extrai params → query_executor
  ▼ L2a deepseek-groq   — só plano_llm == 3 · DeepSeek fn-calling → SQL → Groq formata
         (A2: segunda chamada usa Groq, label = "deepseek-groq". Se fn em _RESOLVERS → "deepseek-function")
  ▼ L2b deepseek        — DeepSeek livre com system prompt → ~5k-9k tokens
```

**Regras de roteamento (query_router.py):**
- `plano_llm == 1` → só L0
- `plano_llm == 2` → L0 → L1 (Groq SQL)
- `plano_llm == 3` → L0 → L2a (DeepSeek fn) → L2b (DeepSeek livre)
- `_SKIP_L2A`: keywords de análise/sugestão/custo/causalidade → pula L2a, vai direto L2b

**Labels em `chat_sessions.provider_usado`:**
- `db-direct` = L0 resolver
- `groq-sql` = L1 Groq SQL (plano 2 only)
- `deepseek-function` = L2a, function em _RESOLVERS (sem SQL, sem Groq extra)
- `deepseek-groq` = L2a, function via SQL + Groq formata (**novo desde A2**)
- `deepseek` = L2b livre
- `groq` = gateway Groq direto (Moto Help, ctx < 12k, perguntas conversacionais)

**Groq bypass (gateway.py):** contextos > 12.000 chars → DeepSeek direto (L2b).
XOMV (109 veículos, ~12.5k chars) sempre bypassa Groq no gateway.
Moto Help (77 veículos) fica abaixo — usa Groq no gateway para conversacionais.

### Estado do catálogo (26/06/2026 — pós Audit 2)
- `services/query_catalog.py`: **35 entradas** · L0=16 · L1=19 · **~325 triggers** (Audit 2 adicionou aliases)
- `services/query_executor.py`: **19 handlers** SQL param-bound (`_HANDLERS` dict)
- `services/query_router.py`: normalização `_norm_pt()`, best-match L0, despacho por camada
- **Novos triggers (26/06):** `ranking_km_periodo` +andou menos/mais · `ranking_ociosidade_periodo` +tempo de ociosidade · `localizacao_veiculo` +ultima posição de

---

## ⚠️ REGRA DE TIMEZONE — lei do projeto, nunca violar

**Postgres session = `America/Sao_Paulo` → `func.now()` e `datetime.now()` são ambos BRT naive.**

| Campo / Situação | Timezone | Como comparar |
|-----------------|----------|----------------|
| `positions.coletado_em` | BRT naive (WESO envia BRT) | `datetime.now()` |
| `vehicle_current_status.atualizado_em` | BRT naive | `datetime.now()` |
| `vehicle_current_status.parado_desde` | BRT naive | `datetime.now()` |
| `motorista.ultima_vez_visto` | BRT naive | `datetime.now()` |
| `chat_sessions.criado_em` | BRT naive (Postgres `func.now()`) | `datetime.now()` |
| `weso_error_logs.criado_em` | BRT naive (Postgres `func.now()`) | `datetime.now()` |
| `fleet_context_cache.atualizado_em` | BRT naive | `datetime.now()` |
| JWT `exp` | **UTC obrigatório** (RFC 7519) | `datetime.utcnow()` — **única exceção** |
| `cleanup_dados_antigos()` linhas 441-442 | UTC (margem de 3h já embutida) | manter como está |

**Nunca aplicar offsets sobre dados já armazenados como BRT.**
**Nunca usar `utcnow()` para comparar com dados do banco (exceto JWT).**

Todo arquivo novo que toca timestamp deve ser validado contra essa tabela antes de fechar.

---

## O que foi feito em 26/06/2026 (sessão completa)

### Correções de cascade LLM (query_router.py + query_catalog.py)
1. **Fix 1** — `plano_llm >= 2` → `== 2`: plano 3 não usa mais Groq no L1
2. **Fix 2** — `_SKIP_L2A` expandido: análise, sugestão, custo, causalidade → vão direto ao L2b
3. **Fix 3** — Descriptions do catálogo mais precisas (`motor_ligado_parado`, `ranking_ociosidade_periodo`, `contagem_parados`)
4. **Fix 4** — L0 best-match: trigger mais longo vence (ex: "em movimento" não ativa `total_veiculos`)

### Correções de timezone
5. **acoes.py** — `_brt()` não subtrai mais 3h; `parado_min` usa `datetime.now()`
6. **chat.py:66** — `agora = datetime.now()` (cooldown de consulta ao vivo)
7. **admin.py:670-672** — `brt_agora = datetime.now()`; removida `h24_utc` (era baseada em comentário errado); `WesoErrorLog.criado_em >= h24_brt`
8. **admin.py:786** — `desde = datetime.now() - timedelta(days=dias)`
9. **histograma.py** — removido `BRT_OFFSET`; janela de query corrigida (era `+3h` assumindo UTC); display de eventos sem offset

### Infraestrutura
10. **main.py** — scheduler com file lock: só 1 worker sobe APScheduler (era 2 disparando tudo em dobro)
11. **main.py** — `logging.basicConfig` com timestamp nos logs de aplicação

### Descobertas / fechamentos
- **T3 M1 Onboarding** — fechado: `POST /admin/clientes?batch=true` já faz tudo
- **L2 `clients.senha_hash`** — campo não existe no model `Client` (já removido)
- **Comentário errado em admin.py** — "weso_error_logs é UTC" estava errado; Postgres é BRT
- **Scheduler double-firing** — confirmado e corrigido: log mostra "Scheduler já ativo em outro worker — skipping"

### Audit 1 — Limpeza (26/06/2026)
- `ocorrencias.py` — BRT_OFFSET removido (bug idêntico ao histograma.py)
- `deepseek_client.py` — deletado do VPS (deprecated, zero imports)
- `notificacao_email/notificacao_email/` — deletado do VPS (pasta pip duplicada)
- `backup_db.sh` mantido — crítico (cron 03:30, backups diários 21MB, 7-day retention)
- `usuarios.py` mantido — AdminUser management, distinto de ClientUser (client_usuarios.py)
- 40 sessions com `provider_usado = NULL` — dados históricos, não recuperáveis

### Audit 2 — Qualidade LLM (26/06/2026)
- A2 confirmado deployado (linha 559 query_router.py: retorna "deepseek-groq")
- `deepseek-groq` ainda não aparece em sessions — normal, sem sessões pós-restart 18:28
- 34 sessões L2b analisadas: 8 conversacionais, 18 pré-fix, 8 com gaps de trigger identificados
- **Triggers adicionados:** `ranking_km_periodo` +andou menos/mais · `ranking_ociosidade_periodo` +tempo de ociosidade · `localizacao_veiculo` +ultima posição de

### Audit 3 — Integridade de Dados (26/06/2026)
- `utcnow()` sweep: apenas `auth.py` (JWT, correto) e `sync_service.py` cleanup (intencional)
- `vehicle_daily_summary`: 112-125 veículos por dia histórico · hoje=13 (batch tarde às 20:00 completa)
- **Chaves WESO expostas nos logs** — CORRIGIDO: `logging.getLogger("httpx").setLevel(logging.WARNING)` em main.py
- WESO timeouts: ~50-98% dos syncs falhando por ReadTimeout — problema externo (API WESO instável)
- Scheduler: 1 worker ativo, todos os 7 jobs registrados, executando corretamente

---

## Pendências — ordem de prioridade

### 🔴 Imediato (próxima sessão)

**Reativar clientes após fim de semana**
```sql
UPDATE clients SET ativo = true WHERE id IN (2, 3);
```
Ou via painel admin → botão ▶. Verificar que sync retoma: `tail -f /var/log/ia-agente-movichat-err.log`.

---

### 🟡 Bloqueadas externamente (aguardando input do usuário)

**E4 — Email diário de resumo**
- Módulo `notificacao_email/` completo (Resend + SMTP, templates prontos)
- Bloqueado: aguarda `MAILER_API_KEY` no `.env` da VPS
- Provider: `resend` · from: `noreply@movisat.com.br`
- Quando chegar a key: adicionar ao `.env` e testar com `POST /api/chat/resumo-email`

**HTTPS + Certbot**
- Bloqueado: aguarda domínio DNS apontando para `212.85.17.184`
- Quando DNS estiver pronto: `ssh vps-root "certbot --nginx -d <domínio>"`

**REMOVERDE (cliente 7) — sem WESO key**
- Cliente criado mas sem credencial WESO → sync nunca roda
- Quando o cliente fornecer a key: colar no painel admin → drawer do cliente → campo KEY

---

### 🟢 Prontas para fazer (sem bloqueio externo)

**Validar `deepseek-groq` em produção**
- Label novo desde A2 — ainda não apareceu em `chat_sessions.provider_usado`
- Verificar após reativar clientes: perguntas como "ranking de km essa semana" (Moto Help) devem gerar `deepseek-groq`
- Query: `SELECT provider_usado, COUNT(*) FROM chat_sessions WHERE criado_em > now() - interval '1h' GROUP BY 1;`

**Bug potencial no admin UI — ativo pode ser enviado como false ao editar**
- O `PUT /api/admin/clientes/{id}` no admin.py só altera `ativo` se vier no body
- O `salvarCliente()` em `clientes.html` NÃO envia `ativo` no update — ok, não deve alterar
- Mas o `toggleAtivo()` envia `{ ativo: !ativo }` — funciona corretamente
- **A verificar:** como todos os clientes ficaram com `ativo=false` ao mesmo tempo (admin desativou intencionalmente via toggleAtivo para o fim de semana — confirmado pelo usuário)
- Sem ação necessária, mas documentar o padrão "pausar p/ fim de semana"

**Limpeza de código morto**
- `clients.login` — existe no model `Client` e na tabela, mas login real é feito via `client_users`. Campo pode ser depreciado (baixa prioridade, sem impacto funcional)
- `/client/ocorrencias/*` vs `/client/eventos/*` — verificar se há duplicidade de rotas (1 sessão, rápido)

---

### ⚪ Baixa prioridade / Adiado

**Alertas push — Web Push**
- Notificações de emergência em tempo real
- Stack não definida — avaliar quando houver demanda de cliente

**Cercas virtuais (Etapa 31)**
- Adiado indefinidamente

**Retry em timeouts WESO**
- `weso_client.py` tem timeout de 45s mas WESO pode levar 30–90s
- ~50% dos syncs falham por ReadTimeout em dias ruins
- Mitigação atual: vigilante_backfill recupera dados perdidos
- Melhoria possível: 1 retry automático com backoff de 30s (baixo impacto, não urgente)

---

## Dados históricos disponíveis no banco

- `positions`: 761k+ linhas · lat/lon, velocidade, ignição, endereço, motorista, tipo_evento, odômetro, RPM
- `vehicle_daily_summary`: 1.984+ linhas · resumo por veículo/dia (km, tempos, velocidades, endereços)
- `ocorrencias`: 162k+ linhas · tipos: `conducao_agressiva`, `emergencia`, `motorista`, `bloqueio`, `rastreador`

---

## Armadilhas críticas — nunca esquecer

| Armadilha | Regra |
|-----------|-------|
| Editar HTML/JS | **Nunca** via heredoc SSH — corrompe template literals. Sempre scp local→VPS |
| SCP de .py | **Sempre** via PowerShell (não Git Bash — trunca CRLF) |
| Reiniciar serviço | `ssh vps-root "supervisorctl restart ia-agente-movichat"` |
| Timestamps | Ver tabela de timezone acima. `utcnow()` só para JWT `exp` |
| BRT_OFFSET em histograma/ocorrencias | **Removido** — `coletado_em` é BRT naive, não aplicar offset |
| Chaves WESO nos logs | httpx em WARNING — não logar URLs com `key=`. Não reverter. |
| Senha com `$` | bcrypt hash começa com `$2b$` — psql interpreta `$2` como placeholder. Usar Python+passlib |
| `ENCRYPTION_KEY` | Nome correto no `.env` (não `FERNET_KEY`) |
| Motoristas WESO | `motId` chega, `mot` (nome) não. `nome='ID XXXXX'` é o comportamento correto |
| Groq bypass | Contextos > 12.000 chars → DeepSeek direto (XOMV sempre bypassa) |
| Scheduler | File lock em `/tmp/movichat_scheduler.lock` — só 1 worker sobe APScheduler |
| SSH root | Só com autorização **explícita** do usuário. Retornar a `ssh vps` após uso |

---

## Workflow de deploy

```powershell
# .py: editar local → scp via PowerShell → restart
scp -i "$env:USERPROFILE\.ssh\id_ed25519_vps" "C:\code\movichat\arquivo.py" "claude@212.85.17.184:/home/claude/IA_agente_Movichat/routers/arquivo.py"
ssh vps-root "supervisorctl restart ia-agente-movichat"

# .html/.js: scp sem restart
scp -i "$env:USERPROFILE\.ssh\id_ed25519_vps" "C:\code\movichat\painel.html" "claude@212.85.17.184:/home/claude/IA_agente_Movichat/frontend/painel.html"
```

---

## Documentação disponível (local C:\code\movichat\)

| Arquivo | Conteúdo |
|---------|---------|
| `MOVICHAT.md` | Referência principal: stack, arquitetura, clientes, armadilhas |
| `CONTEXTO_PROXIMA_SESSAO.md` | Este arquivo |
| `Guia_MoviChat_Matriz.md` | Guia administrativo: scheduler, segurança, troubleshooting |
| `Guia_Novos_Sub.md` | Checklist de onboarding de novo cliente |
| `Guia_Diretorio.md` | Manual do usuário final |
| `Guia_API_WESO.md` | Referência da API WESO: campos, armadilhas, comportamentos |
