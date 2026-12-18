> **PROJETO PAUSADO E DESLIGADO em 17/12/2026, por ordem do Iago.** Servico `ia-agente-movichat` parado no supervisor (`autostart=false`, `autorestart=false`; conf original em `/root/ia-agente-movichat.conf.antes_2026-12-17`), site `movichat.movisat.com.br` fora de `/etc/nginx/sites-enabled` (o arquivo segue em `sites-available`), backup diario das 03:30 comentado no crontab (ultimo: `~/backups/movichat/movichat_20261217_0330.sql.gz`). Nada foi apagado: pasta, banco e backups continuam. Saldo da conta DeepSeek no dia: US$ 1,47. Para religar: voltar os dois `auto*` para `true`, `supervisorctl reread && supervisorctl update && supervisorctl start ia-agente-movichat`, recriar o link do site, `nginx -t && systemctl reload nginx`, e descomentar a linha do cron.

# MoviChat — Documento de Execução e Validação

> 🅿️ **PROJETO PAUSADO EM 2026-08-06. RETORNO PREVISTO APÓS 15/08/2026**
> — ou antes, se o usuário chamar.
>
> Decisão do usuário: **foco total no MoviZap**, que é o que precisa sair.
> Nada aqui foi apagado ou descontinuado. Esta doc segue valendo como estava.
>
> **O que fica congelado, e volta exatamente assim:**
>
> | Pendência | Gravidade |
> |---|---|
> | Compara a senha do admin do `.env` **sem hash** | 🔴 segurança |
> | **Zero teste em 8.816 linhas** | 🔴 e é a peça mais reaproveitada pelo MoviZap |
> | `motorista_veiculo` responde sobre "agora" quando a pergunta é "ontem" | 🟠 resposta errada com cara de certa |
> | Lixo `<｜｜DSML｜｜tool_calls>` no banco (~1%) | 🟡 |
>
> ⚠️ **Pausar o MoviChat NÃO pausa o `services/llm/`.** Essas 706 linhas
> (gateway + deepseek/groq + tool-calling) vão ser herdadas pelo MoviZap no
> passo 8 da sequência de 06/08. O que for para lá **nasce com teste** — é a
> mitigação escrita no escopo da Fase 1 do MoviZap.
>
> 🔑 **A chave DeepSeek continua exposta no GitHub** (commit `2e2e877`).
> Pausar o projeto não pausa a exposição, e a rotação segue pendente.
>
> Sequência e estado ao vivo: `Proximos_Passos.md` (MIOLO).

---

> **Orientação auto-dialética:** após cada etapa, validar.
> Sucesso → avançar. Gap ou erro → retrabalhar até aprovação. Nunca pular etapa.
> Este documento é vivo: atualizar status e observações a cada ciclo.

---

## Ambiente

| Item | Valor |
|------|-------|
| VPS | 212.85.17.184 |
| Acesso SSH | `ssh vps` (claude) · `ssh vps-root` (root) |
| Projeto VPS | `/home/claude/IA_agente_Movichat/` |
| Projeto local | `C:\code\movichat\` |
| URL teste | http://212.85.17.184:8003 |
| DB | `ia_agente_movichat` / user `ia_movichat` / senha **[ler do .env: DATABASE_URL]** |
| Venv | `/home/claude/IA_agente_Movichat/venv/` |
| Supervisor | `ia-agente-movichat` (autostart=true, autorestart=true) |
| DeepSeek Key | **[ler do .env: DEEPSEEK_API_KEY]** |
| Modelo DeepSeek | `deepseek-chat` |
| WESO Base URL | `http://apirota.wesotecnologia.com.br` |

---

## Status geral

| Etapa | Nome | Status |
|-------|------|--------|
| 1 | Dependências e estrutura | ✅ aprovado |
| 2 | Banco de dados | ✅ aprovado |
| 3 | Autenticação JWT | ✅ aprovado |
| 4 | Rotas admin | ✅ aprovado |
| 5 | Integração WESO | ✅ aprovado |
| 6 | Chat DeepSeek | ✅ aprovado |
| 7 | Frontend base | ✅ aprovado |
| 8 | Tela login | ✅ aprovado |
| 9 | MoviChat (chat) | ✅ aprovado |
| 10 | Painel admin | ✅ aprovado |
| 11 | Testes reais | ✅ aprovado (Groq/Llama ativo) |
| 12 | Deploy e segurança | ⬜ pendente |
| 13 | Mobile UX/UI completo | ✅ aprovado |
| 14 | Gestão de usuários admin | ✅ aprovado |
| 15 | Logs de erros por cliente | ✅ aprovado |
| 16 | Consulta ao vivo (1x/hora) | ✅ aprovado |
| 17 | Ações rápidas (sem IA) | ✅ aprovado |
| 18 | Cadastro completo de cliente | ✅ aprovado |
| 19 | Criptografia da KEY WESO | ✅ aprovado |
| 20 | Importação via planilha | ✅ aprovado |
| 21 | Base offline + veículos auto-registro | ✅ aprovado |
| 22 | Histograma do dia por placa | ✅ aprovado |
| 23 | Modais read-only admin (veículos/posições) | ✅ aprovado |
| 24 | Usuários por empresa (client_users) | ✅ aprovado |
| 25 | Veículos RD (redundantes) | ✅ aprovado |
| 26 | Chat UX: tela inicial + árvore relatórios | ✅ aprovado |
| 27 | Relatórios de gestão (sem IA) | ✅ aprovado |
| 28 | Motoristas (tracking e consultas IA híbrida) | ✅ aprovado |
| 29 | Deploy e segurança final | ✅ aprovado |
| 30 | Ocorrências (eventos WESO) | ✅ aprovado |
| 31 | Cercas virtuais | ⬜ pendente |
| 32 | Mapa de frota (Leaflet.js) | 🚫 cancelado |
| 33 | idCartao em positions | ⬜ pendente |
| 34 | Alertas push (ocorrências críticas) | ⬜ pendente |
| 35 | Testes DeepSeek | ✅ aprovado (deepseek-chat ativo em fallback) |
| 36 | LLM Gateway dual-provider | ✅ aprovado |
| 37 | Quick wins UX (spinner · datalist · dots) | ✅ aprovado |
| 38 | Dashboard KPI (cards tela inicial) | ✅ aprovado |

**Legenda:** ⬜ pendente · 🔄 em execução · ✅ aprovado · ❌ falhou · 🔒 bloqueado externamente

---

## Sugestões UX/UI — backlog priorizado

> Não são bugs — são melhorias de experiência. Ordenadas por impacto estimado.

### Alta prioridade

**UX-01 · Mapa de frota em tempo real**
A tela inicial do chat (e o admin) não tem mapa. Com 169 veículos com lat/lng atualizados a cada 5 min, um mapa Leaflet.js seria o diferencial mais percebido pelo cliente. Mostrar pins coloridos (verde=movimento, amarelo=parado+motor, cinza=desligado). Custo: somente frontend, zero API adicional.

**UX-02 · Notificação push de ocorrências críticas**
Hoje as ocorrências aparecem no widget ao abrir o chat. O cliente não sabe que ocorreu enquanto não entra no sistema. Integrar Web Push Notifications (service worker) ou WhatsApp via Twilio para alertas de emergência e bloqueio em tempo real.

**UX-03 · Painel do cliente: dashboard de resumo**
A tela inicial do chat mostra apenas 2 botões e um widget de frota. Adicionar cards visuais antes dos botões: km rodados hoje, tempo médio de ociosidade, quantidade de ocorrências críticas da semana. Dados já disponíveis, é só renderizar.

**UX-04 · Login: feedback de carregamento**
O botão "Entrando..." aparece mas não há spinner visual. Em conexões lentas, o usuário clica múltiplas vezes. Adicionar um spinner animado no botão e desabilitar o formulário completo durante a requisição.

**UX-05 · Histograma: auto-sugerir placa**
Na tela de histograma, o usuário digita a placa manualmente. Substituir por um `<datalist>` com as placas do cliente (carregado de `/api/client/acoes/placas`). Reduz erro de digitação e torna o recurso mais descobrível.

### Média prioridade

**UX-06 · Admin: gráfico de ocorrências por dia** — ❌ OBSOLETO (13/07/2026): `/admin/ocorrencias` foi removida (era duplicidade do `/client/eventos` do painel — ocorrências são operacional do cliente, não do admin). Se um gráfico de tendência fizer sentido, é no painel do cliente, não no admin.

**UX-07 · Chat: histórico de conversas persistente por sessão**
O histórico existe na API (`/api/chat/historico`) mas só carrega ao abrir o chat. Adicionar botão "Ver conversas anteriores" na tela inicial para o cliente revisar respostas sem precisar repetir perguntas.

**UX-08 · Admin: edição inline de apelido de veículo direto na tabela**
Hoje o apelido só é editável no drawer. Permitir clique na célula da tabela principal para edição inline (sem abrir drawer) para agilizar operações em massa.

**UX-09 · Motoristas: tela de gestão no chat (owner)**
O owner pode criar usuários mas não pode ver/nomear os motoristas RFID da própria empresa. Adicionar aba "Motoristas" na tela de perfil do chat para o owner nomear os IDs (ex: "ID 56820" → "João Silva").

**UX-10 · Relatórios: exportação direta da tela inicial**
Hoje exportar requer navegar pela árvore de 4 níveis. Adicionar botões de exportação rápida na tela inicial (ex: "📊 Resumo da frota de hoje — PDF") para os relatórios mais usados.

### Baixa prioridade

**UX-11 · Tema: cores nos chips de status da frota**
Os chips "em movimento / parados / desligados" na tela inicial usam apenas texto. Adicionar dot colorido animado (pulsando para "em movimento") para comunicação visual mais rápida.

**UX-12 · Admin: confirmação visual ao salvar configurações**
Ações como "salvar apelido", "criar usuário", "editar cliente" usam toast genérico. Adicionar highlight verde temporário na linha/card afetado para confirmar visualmente qual item foi salvo.

**UX-13 · Chat: sugestões contextuais após resposta**
Após uma resposta sobre velocidade, sugerir "Ver histograma do dia" ou "Ver excesso de velocidade". Já existe lógica de chips pós-ação, mas não está conectada às respostas do DeepSeek.

**UX-14 · Mobile: botão flutuante de nova consulta**
Em mobile, o chat ocupa toda a tela e o botão "Início" fica no header. Adicionar FAB (floating action button) "+" no canto inferior para abrir nova consulta sem rolar até o topo.

---

## Próxima sessão — contexto obrigatório

> **Leia isto antes de qualquer ação na próxima sessão.**

### O que está quebrado (aguarda aprovação para corrigir)
Os painéis **admin** e **cliente** têm bugs de JS ativos que impedem o funcionamento normal. Nada foi corrigido — esperando aprovação do usuário.

### Workflow correto a partir de agora
**Problema identificado:** todos os bugs de frontend foram causados por patches via heredoc SSH. A solução definitiva é:
1. Copiar os arquivos HTML/JS da VPS para `C:\code\movichat\frontend\` (via `scp -r vps:/home/claude/IA_agente_Movichat/frontend/ C:\code\movichat\`)
2. Editar localmente com as ferramentas (Edit/Write)
3. Sincronizar de volta com `scp` arquivo por arquivo
4. Nunca mais usar heredoc bash ou Python inline para gerar JS/HTML

### Credenciais de acesso
- **Admin:** login `admin` / senha **[no .env — rotacionar, circulou]** → http://212.85.17.184:8003/admin/
- **XOMV (owner):** login `xomv` / senha `xomv.020626`
- **MotoHelp:** login `motohelp` / senha `motohelp.020626`
- **XOMV op1:** login `xomv_op1` / senha `xomv_op1.020626`
- **SSH:** `ssh vps` (claude) · `ssh vps-root` (root)

---

## Inconformidades corrigidas — 08/06/2026

> Todos os grupos A, B, C, D corrigidos. Arquivos editados localmente e sincronizados via scp.

### Grupo A — ✅ chat.html corrigido

| # | Arquivo | Correção aplicada |
|---|---------|------------------|
| A1 | chat.html | `mostrarNivel3()` reescrita com scope toggle (Toda frota / Por placa) — SyntaxError eliminado |
| A2 | chat.html | Bloco `eventos-criticos` removido de `renderRelatorio()` (sync); movido para `acaoRapida()` como case async |
| A3 | chat.html | `verOcorrencias()` corrigida para `acaoRapida("eventos-criticos")`; `carregarOcorrencias()` usa `/client/eventos` |

### Grupo B — ✅ clientes.html corrigido

| # | Arquivo | Correção aplicada |
|---|---------|------------------|
| B1 | clientes.html | Null guard já existia — `}` órfão era o bug real (impedia `carregar()` de rodar) |
| B2 | clientes.html | Null guard adicionado em `syncCliente()` |
| B3 | clientes.html | `importar()` usa `fetch` direto — não afetado por api() null |
| B4 | clientes.html | Null guard adicionado em `salvarCliente()` |

### Grupo C — ✅ corrigido

| # | Arquivo | Correção aplicada |
|---|---------|------------------|
| C1 | app.js | `'\U0001f319 Escuro'` → `'🌙 Escuro'` (linhas 8 e 16) |
| C2 | chat.html | Botão duplicado substituído por "👤 Motoristas" (`acaoRapida('motoristas')`) |

### Grupo D — ✅ corrigido

| # | Arquivo | Correção aplicada |
|---|---------|------------------|
| D1 | clientes.html | 3 declarações duplicadas removidas (`checkMq`, `toggleSidebar`, `closeSidebar`) |
| D2 | — | `.chip-live`/`.chip-cached` já estavam no theme.css (linhas 281-282) — não precisou correção |
| D3 | chat.html | `setVh()` e seus calls removidos |
| D4 | chat.html | `/client/ocorrencias` → `/client/eventos` em `carregarOcorrencias()` |

### Bug extra corrigido (não mapeado)
| Arquivo | Bug | Correção |
|---------|-----|----------|
| clientes.html | `}` órfão na linha 663 → SyntaxError → `carregar()` nunca executava | `}` removido; `carregar()` e `carregarBadges()` movidos para após definição de `carregarBadges` |
| clientes.html | `editarUser()` recebia `JSON.stringify(u)` mas esperava ID | onclick alterado para passar `u.id` |
| chat.html | `motoristas` ausente de `ACAO_LABEL` e `renderTabelaAcao` | Adicionado suporte completo (colunas + row render) |

---

### Causa raiz sistêmica — por que tantos erros?

Todos os bugs de A1, A2, C1 e D1/D2 têm a mesma origem: **patches aplicados via scripts Python/heredoc SSH** que:
1. Usam `r"..."` (raw string Python) → escapes Unicode não são processados → JS recebe `\U0001f319`
2. Bash heredocs expandem `${var}` mesmo com aspas simples em alguns contextos → template literals JS viram strings vazias
3. Os scripts "remove + add" são parciais → resíduos ficam como código morto

**Solução definitiva proposta:** Manter todos os arquivos HTML/JS em `C:\code\movichat\frontend\` localmente, editar com ferramentas adequadas, e sincronizar via `scp` ou `rsync` ao invés de patches inline via SSH. Elimina a classe inteira desses bugs.

---

## Plano de fases — execução ordenada

> Ordem definida em 08/06/2026. Seguir sequência salvo bloqueio externo.

| Fase | Etapa | Nome | Status | Observação |
|------|-------|------|--------|-----------|
| 0 | — | Verificação de dados (batches + motoristas) | ✅ | Concluído |
| 1 | 37 | Quick wins UX (spinner · datalist · dots) | ✅ | Concluído |
| 2 | 38 | Dashboard KPI (cards tela inicial) | ✅ | Concluído |
| — | 32 | Mapa de frota (Leaflet.js) | 🚫 cancelado | MoviChat é assistente de consultas, não sistema de rastreamento |
| 3 | 33 | idCartao em positions | ⬜ | Enriquece histórico de motoristas |
| 4 | 31 | Cercas virtuais | ⬜ | Detecção via campo WESO (sem mapa — apenas alertas/ocorrências) |
| 5 | 34 | Alertas push | ⬜ | Feature proativa — maior complexidade |
| — | 35 | Testes DeepSeek | 🔒 | Quando DeepSeek tiver saldo: `LLM_STRATEGY=fallback` no .env |

---

## Próximas etapas técnicas sugeridas

> Etapas 37 e 38 concluídas. Etapa 32 cancelada (fora de escopo).

| Etapa | Descrição | Pré-requisito |
|-------|-----------|---------------|
| 33 | **idCartao em positions** — salvar `idCartao` do ConsultaVeiculo em `positions.mot_id` | — |
| 31 | **Cercas virtuais** — detectar violação de geofence via campo `cercas` do WESO (apenas alertas/ocorrências, sem mapa) | — |
| 34 | **Alertas push** — Web Push ou WhatsApp para ocorrências críticas | Etapa 30 ✅ |
| 35 | **Testes DeepSeek** — validar chat IA com dados reais | 🔒 aguarda saldo |

---

## Estado atual do sistema (08/06/2026 — 13:00 -03)

| Componente | Estado | Detalhe |
|------------|--------|---------|
| App FastAPI | ✅ rodando | porta 8002 · 2 workers uvicorn · pid 164612 |
| Nginx | ✅ ativo | 8003 → 8002 · ia_pages 60r/m burst=20 · ia_api 300r/m burst=60 |
| Scheduler | ✅ ativo | sync 5min · batch 00:00 · batch 12:00 |
| Alembic | ✅ head | `d4e5f6a7b8c9` (migrations completas) |
| URLs disponíveis | ✅ | http://212.85.17.184:8003 |
| Empresas | 3 | admin + MotoHelp + XOMV |
| Usuários | 3 | xomv (owner) · motohelp (owner) · xomv_op1 |
| Veículos ativos | 169 | XOMV=110 · MotoHelp=59 (RD excluídos) |
| Positions | 12.773 | XOMV com histórico 06-07/06 · MotoHelp sem batch (pré-existente) |
| Summaries | 46 | dados calculados (ocioso/mov/deslig) |
| Motoristas | 67 | XOMV: 67 via motId (RFID/iButton) · MotoHelp: 0 |
| Ocorrências | 33.620 | 13.007 crítico · restante aviso/info — detecção automática em andamento |
| Erros WESO | 1.108 | ReadTimeouts do batch em andamento (não bloqueia chat) |
| Chat sessions | 20 | testes reais realizados — Groq respondendo corretamente |
| Kernel | ✅ | 6.8.0-124-generic (atualizado) |
| SSH | ✅ hardened | PasswordAuthentication no · PermitRootLogin prohibit-password |
| Backup .env | ✅ | cron 03:00 diário → /root/backups/movichat/ (30 dias) |
| Supervisor | ✅ autostart | ia-agente-movichat autostart=true |
| LLM Gateway | ✅ | strategy=single · provider=groq · model=llama-3.1-8b-instant |
| Groq/Llama | ✅ | llama-3.1-8b-instant · via OpenAI SDK (base_url Groq) · GROQ_API_KEY ativa |
| DeepSeek | 🔒 | dormente — aguarda recarga de saldo (key cadastrada, strategy=fallback quando pronto) |
| atualizado_em | ✅ | campo visível no system prompt do LLM (adicionado 08/06) |

---

## Bloqueios externos

| Bloqueio | Status |
|---------|--------|
| KEY WESO — Moto Help | ✅ cadastrada (59 veículos) |
| KEY WESO — XOMV | ✅ cadastrada (110 veículos) |
| Saldo DeepSeek | ⏳ pendente recarga |

---

## APIs

### WESO
```
Base: http://apirota.wesotecnologia.com.br

GET /Posicao/UltimaPosicao?key={KEY}
  → Última posição de todos os veículos do cliente
  → Campos: placa, lat, lng, velocidade, ignicao, endereco, mot, eqpId, bateria

GET /Posicao/ConsultaVeiculo?placa={PLACA}&data={YYYY-MM-DD}&horaInicial={HH:mm:ss}&horaFinal={HH:mm:ss}&key={KEY}
  → Histórico de posições de um veículo num intervalo
  → Campos: idEvento, tipoEvento, data, hora, velocidade, lat, lng, endereco,
            ignicao, odometro, horimetro, rpm, bat, mot, idCartao, cercas, idref
  ⚠️  RATE LIMIT: mínimo 60 segundos entre requests por cliente

Resposta de erro: {"HasError": true, "Result": "mensagem"}
Resposta OK:      {"HasError": false, "Result": [...]}
```

### DeepSeek
```
POST https://api.deepseek.com/chat/completions
Authorization: Bearer {DEEPSEEK_API_KEY}
Content-Type: application/json

Body: {"model": "deepseek-v4-flash", "messages": [...], "stream": false}
SDK: openai (compatível, setar base_url="https://api.deepseek.com")
```

---

## Arquitetura de dados — 3 camadas

```
CAMADA 1 — Posições brutas (fonte da verdade)
  positions: tudo que vem da WESO, intacto

CAMADA 2 — Resumo diário por veículo (calculado 1x/dia às 01:00)
  vehicle_daily_summary: km, tempo, eventos, linha_do_tempo JSON

CAMADA 3 — Status atual + contexto DeepSeek (atualizado a cada 5 min)
  vehicle_current_status: última posição conhecida de cada veículo
  fleet_context_cache:    JSON pré-montado pronto para enviar ao DeepSeek
```

### Agenda de sync
```
00:00  Batch noturno → ConsultaVeiculo de ontem para todos (respeita 60s/veículo)
       + calcula vehicle_daily_summary ao salvar posições
12:00  Batch parcial → ConsultaVeiculo de hoje (00:00–12:00) para todos
*/5 *  UltimaPosicao → vehicle_current_status → fleet_context_cache
       (5 min por ciclo, 1 chamada por cliente — não viola rate limit da WESO)
```

> ⚠️ Sync RD (veículos redundantes): 1x/hora, independente do ciclo de 5min.
> Continuidade: primeira posição de hoje vs última posição de ontem — verificada no batch.

### Garantia Day-1
> Quando o cliente abrir o chat às 08:00, dados de ontem já disponíveis desde 01:00.
> Status atual atualizado há menos de 1 minuto.
> fleet_context_cache pré-montado: resposta do chat em < 2 segundos.

### Regra de identificação da API WESO
> **Único campo de autenticação: `key`** (um por cliente, representa toda a frota).
> `placa` é apenas filtro para ConsultaVeiculo — não é credencial.
> A KEY WESO é o único dado obrigatório para a integração funcionar.

---

## Banco de dados — Schema completo (estado atual)

> Migration head: `b2c3d4e5f6a7` · 12 tabelas · 5 migrations aplicadas

```sql
-- Clientes (tenants) — dados da empresa
CREATE TABLE clients (
  id            SERIAL PRIMARY KEY,
  nome          VARCHAR(100) NOT NULL,
  login         VARCHAR(50) UNIQUE,    -- legado, auth migrada para client_users
  senha_hash    TEXT,                  -- legado
  weso_key      TEXT,                  -- criptografada com Fernet
  ativo         BOOLEAN DEFAULT true,
  razao_social  VARCHAR(150),
  cnpj          VARCHAR(18),
  contato_nome  VARCHAR(100),
  contato_email VARCHAR(100),
  contato_tel   VARCHAR(20),
  observacoes   TEXT,
  ativo_desde   DATE,
  criado_em     TIMESTAMP DEFAULT now()
);

-- Usuários por empresa (Etapa 24)
CREATE TABLE client_users (
  id         SERIAL PRIMARY KEY,
  client_id  INT REFERENCES clients(id) ON DELETE CASCADE,
  nome       VARCHAR(100) NOT NULL,
  login      VARCHAR(50) UNIQUE NOT NULL,
  senha_hash TEXT NOT NULL,
  cpf        VARCHAR(14),
  telefone   VARCHAR(20),
  is_owner   BOOLEAN DEFAULT false,
  ativo      BOOLEAN DEFAULT true,
  criado_em  TIMESTAMP DEFAULT now()
);

-- Usuários admin
CREATE TABLE admin_users (
  id         SERIAL PRIMARY KEY,
  nome       VARCHAR(100) NOT NULL,
  login      VARCHAR(50) UNIQUE NOT NULL,
  senha_hash TEXT NOT NULL,
  ativo      BOOLEAN DEFAULT true,
  criado_em  TIMESTAMP DEFAULT now()
);

-- Veículos
CREATE TABLE vehicles (
  id               SERIAL PRIMARY KEY,
  client_id        INT REFERENCES clients(id) ON DELETE CASCADE,
  placa            VARCHAR(20) NOT NULL,
  apelido          VARCHAR(50),
  eqp_id           INT,
  ativo            BOOLEAN DEFAULT true,
  is_redundant     BOOLEAN DEFAULT false,   -- Etapa 25: dispositivo backup (RD)
  ultima_vez_visto TIMESTAMP,               -- Etapa 21
  UNIQUE(client_id, placa)
);

-- Motoristas auto-registrados (Etapa 28)
CREATE TABLE motoristas (
  id               SERIAL PRIMARY KEY,
  client_id        INT REFERENCES clients(id) ON DELETE CASCADE,
  nome             VARCHAR(100) NOT NULL,
  ultima_vez_visto TIMESTAMP,
  ativo            BOOLEAN DEFAULT true,
  UNIQUE(client_id, nome)
);

-- Posições brutas — Camada 1
CREATE TABLE positions (
  id          BIGSERIAL PRIMARY KEY,
  vehicle_id  INT REFERENCES vehicles(id) ON DELETE CASCADE,
  latitude    DECIMAL(10,7),
  longitude   DECIMAL(10,7),
  velocidade  INT,
  ignicao     BOOLEAN,
  endereco    TEXT,
  motorista   TEXT,
  tipo_evento VARCHAR(100),
  id_evento   INT,
  odometro    BIGINT,
  horimetro   BIGINT,
  bateria     DECIMAL(5,2),
  rpm         INT,
  coletado_em TIMESTAMP NOT NULL,
  created_at  TIMESTAMP DEFAULT now()
);

-- Resumo diário — Camada 2
CREATE TABLE vehicle_daily_summary (
  id                    SERIAL PRIMARY KEY,
  vehicle_id            INT REFERENCES vehicles(id) ON DELETE CASCADE,
  data                  DATE NOT NULL,
  km_rodados            DECIMAL(10,2) DEFAULT 0,
  tempo_movimento_min   INT DEFAULT 0,
  tempo_ocioso_min      INT DEFAULT 0,   -- Etapa 27: vel=0 e ign=true
  tempo_desligado_min   INT DEFAULT 0,   -- Etapa 27: ign=false
  tempo_parado_min      INT DEFAULT 0,   -- compat: ocioso+desligado
  max_velocidade        INT DEFAULT 0,
  qtd_excesso_vel       INT DEFAULT 0,
  qtd_ignicao_ligada    INT DEFAULT 0,
  primeira_ignicao      TIME,
  ultima_ignicao_deslig TIME,
  endereco_inicio       TEXT,
  endereco_fim          TEXT,
  linha_do_tempo        JSONB,
  criado_em             TIMESTAMP DEFAULT now(),
  UNIQUE(vehicle_id, data)
);

-- Status atual — Camada 3-A
CREATE TABLE vehicle_current_status (
  vehicle_id    INT PRIMARY KEY REFERENCES vehicles(id) ON DELETE CASCADE,
  latitude      DECIMAL(10,7),
  longitude     DECIMAL(10,7),
  velocidade    INT,
  ignicao       BOOLEAN,
  endereco      TEXT,
  motorista     TEXT,
  bateria       DECIMAL(5,2),
  parado_desde  TIMESTAMP,
  atualizado_em TIMESTAMP DEFAULT now()
);

-- Contexto DeepSeek pré-montado — Camada 3-B
CREATE TABLE fleet_context_cache (
  client_id     INT PRIMARY KEY REFERENCES clients(id) ON DELETE CASCADE,
  contexto_json JSONB NOT NULL,
  atualizado_em TIMESTAMP DEFAULT now()
);

-- Histórico de chat
CREATE TABLE chat_sessions (
  id            BIGSERIAL PRIMARY KEY,
  client_id     INT REFERENCES clients(id) ON DELETE CASCADE,
  pergunta      TEXT NOT NULL,
  resposta      TEXT,
  tokens_usados INT DEFAULT 0,
  tema          VARCHAR(50),
  criado_em     TIMESTAMP DEFAULT now()
);

-- Controle de consultas ao vivo (Etapa 16)
CREATE TABLE fleet_live_query (
  client_id       INT PRIMARY KEY REFERENCES clients(id) ON DELETE CASCADE,
  ultima_consulta TIMESTAMP,
  total_consultas INT DEFAULT 0
);

-- Log de erros WESO (Etapa 15)
CREATE TABLE weso_error_logs (
  id             SERIAL PRIMARY KEY,
  client_id      INT REFERENCES clients(id) ON DELETE CASCADE,
  tipo           VARCHAR(50),   -- sync_5min | batch_noturno | manual | novo_veiculo | inconsistencia_rd
  endpoint       VARCHAR(200),
  mensagem_erro  TEXT,
  resolvido      BOOLEAN DEFAULT false,
  criado_em      TIMESTAMP DEFAULT now()
);
```

---

## Estrutura de arquivos (estado atual na VPS)

```
/home/claude/IA_agente_Movichat/
├── main.py                      ← FastAPI app + routers + scheduler (APScheduler)
├── config.py                    ← Settings via .env
├── database.py                  ← Engine async + session factory
├── .env                         ← secrets: DB, SECRET_KEY, ENCRYPTION_KEY, DEEPSEEK_KEY
├── requirements.txt
├── alembic.ini
├── alembic/versions/
│   ├── cf03502eb8dc_initial.py
│   ├── 2b5b59123891_add_admin_users_weso_logs_live_query.py
│   ├── d762fc609b8e_etapas_18_21_client_fields_vehicle_seen.py
│   ├── a9f3e1b2c4d5_etapas_25_27_28.py    ← is_redundant, tempo_ocioso, motoristas
│   └── b2c3d4e5f6a7_etapa24_client_users.py ← HEAD
├── models/
│   ├── client.py               ← Client (empresa)
│   ├── client_user.py          ← ClientUser (pessoa) [Etapa 24]
│   ├── admin_user.py           ← AdminUser
│   ├── vehicle.py              ← Vehicle + VehicleCurrentStatus
│   ├── motorista.py            ← Motorista [Etapa 28]
│   ├── position.py             ← Position + VehicleDailySummary
│   ├── chat.py                 ← ChatSession + FleetContextCache
│   ├── weso_log.py             ← WesoErrorLog
│   └── live_query.py           ← FleetLiveQuery
├── routers/
│   ├── auth.py                 ← login (admin_users + client_users), JWT, dependencies
│   ├── admin.py                ← CRUD clientes, consumo, exportação, batch manual
│   ├── client_usuarios.py      ← gestão usuários por empresa [Etapa 24]
│   ├── relatorios.py           ← 5 relatórios de gestão + export [Etapa 27]
│   ├── acoes.py                ← ações rápidas + motoristas [Etapas 17, 28]
│   ├── histograma.py           ← histograma 24h por placa [Etapa 22]
│   ├── chat.py                 ← /mensagem + /historico + validação input
│   ├── logs.py                 ← logs de erros WESO
│   ├── usuarios.py             ← gestão admin_users
│   └── weso.py                 ← validar key
├── services/
│   ├── sync_service.py         ← batch noturno/parcial + sync 5min + auto-registro motoristas
│   ├── weso_client.py          ← HTTP WESO, extrair_placa, is_redundante
│   ├── context_builder.py      ← monta fleet_context_cache
│   ├── deepseek_client.py      ← chat completion
│   ├── crypto_service.py       ← Fernet encrypt/decrypt KEY WESO
│   └── export_service.py       ← xlsx + pdf
└── frontend/
    ├── static/
    │   ├── css/theme.css        ← paleta Movisat, sempre tema claro (dark removido 13/07/2026), media queries mobile
    │   ├── js/app.js            ← api(), auth, toast, sidebar
    │   └── img/movisat_logo.png
    ├── login.html
    ├── chat.html                ← tela inicial + árvore relatórios + chat [Etapa 26]
    └── admin/
        ├── index.html
        ├── clientes.html        ← CRUD + drawer veículos + importação xlsx
        ├── consumo.html
        ├── logs.html
        └── usuarios.html
```

---

---

# ETAPAS DE EXECUÇÃO

---

## ETAPA 1 — Dependências e estrutura
**Status:** ⬜ pendente

### Ações
- [ ] Criar requirements.txt
- [ ] Instalar pacotes no venv da VPS
- [ ] Criar estrutura de pastas na VPS
- [ ] Criar .env e .env.example
- [ ] Criar config.py e database.py
- [ ] Criar main.py base (FastAPI sem rotas)

### Validação
```bash
ssh vps "source /home/claude/IA_agente_Movichat/venv/bin/activate && python3 -c 'import fastapi, sqlalchemy, httpx, jose, openai; print(\"OK\")'"
# Esperado: OK
```

### Critério de sucesso
- Todos os imports sem erro
- `uvicorn main:app` sobe sem exceção
- GET / retorna `{"status": "ok"}`

### Critério de falha / retrabalho
- Import error → verificar pacote faltante, reinstalar
- Erro de conexão DB → verificar DATABASE_URL no .env

---

## ETAPA 2 — Banco de dados
**Status:** ⬜ pendente

### Ações
- [ ] Criar models SQLAlchemy (6 tabelas)
- [ ] Configurar Alembic
- [ ] Gerar migration inicial
- [ ] Rodar `alembic upgrade head`
- [ ] Inserir admin padrão (login: admin / senha: mudar após primeiro acesso)

### Validação
```bash
ssh vps "sudo -u postgres psql -d ia_agente_movichat -c '\dt'"
# Esperado: listar clients, vehicles, positions,
#           vehicle_daily_summary, vehicle_current_status,
#           fleet_context_cache, chat_sessions
```

### Critério de sucesso
- 7 tabelas criadas
- Índices criados
- Admin padrão inserido

### Critério de falha / retrabalho
- Tabela faltando → verificar model e reexecutar migration
- Erro de permissão → verificar grants do user ia_movichat

---

## ETAPA 3 — Autenticação JWT
**Status:** ⬜ pendente

### Ações
- [ ] POST /auth/login → valida login+senha, retorna JWT com tipo (admin/client)
- [ ] Dependency `get_current_admin` → valida token admin
- [ ] Dependency `get_current_client` → valida token client
- [ ] Token expira em 8h

### Validação
```bash
# Login admin
curl -X POST http://212.85.17.184:8003/auth/login \
  -H "Content-Type: application/json" \
  -d '{"login":"admin","senha":"admin123"}'
# Esperado: {"access_token":"...", "tipo":"admin"}

# Acesso negado sem token
curl http://212.85.17.184:8003/admin/clientes
# Esperado: 401 Unauthorized
```

### Critério de sucesso
- Token gerado com campos corretos
- Rotas protegidas retornam 401 sem token
- Token inválido retorna 403

### Critério de falha / retrabalho
- Token não gerado → verificar SECRET_KEY no .env
- Rota não protegida → adicionar dependency

---

## ETAPA 4 — Rotas admin
**Status:** ⬜ pendente

### Ações
- [ ] GET  /admin/clientes
- [ ] POST /admin/clientes
- [ ] PUT  /admin/clientes/{id}
- [ ] POST /admin/clientes/validar-key → chama WESO e retorna preview
- [ ] GET  /admin/consumo
- [ ] GET  /admin/consumo/{client_id}

### Validação
```bash
# Criar cliente de teste
curl -X POST http://212.85.17.184:8003/admin/clientes \
  -H "Authorization: Bearer {TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"nome":"Teste","login":"teste","senha":"teste123","weso_key":""}'
# Esperado: {"id": 1, "nome": "Teste", ...}

# Listar clientes
curl http://212.85.17.184:8003/admin/clientes \
  -H "Authorization: Bearer {TOKEN}"
# Esperado: lista com o cliente criado
```

### Critério de sucesso
- CRUD funcional
- Validar-key retorna veículos ou erro claro
- Consumo retorna métricas por cliente

### Critério de falha / retrabalho
- 500 em criação → verificar constraint do banco
- Validar-key timeout → verificar httpx timeout config

---

## ETAPA 5 — Integração WESO
**Status:** ⬜ pendente · 🔒 aguarda KEY para teste real

### Ações
- [ ] weso_client.py com métodos async
- [ ] Rate limit handler (60s por cliente, fila)
- [ ] sync_service.py: sync_ultima_posicao() para todos os clientes
- [ ] sync_service.py: sync_historico_ontem() — batch noturno
- [ ] context_builder.py: monta fleet_context_cache
- [ ] APScheduler: UltimaPosicao a cada 5min + batch 00:30 + summary 01:00
- [ ] Endpoint manual: POST /admin/sync/{client_id}

### Validação (com KEY real)
```bash
# Sync manual de um cliente
curl -X POST http://212.85.17.184:8003/admin/sync/1 \
  -H "Authorization: Bearer {TOKEN}"
# Esperado: {"sincronizados": 12, "veiculos": ["ABC-1234", ...]}

# Verificar posições no banco
ssh vps "sudo -u postgres psql -d ia_agente_movichat \
  -c 'SELECT count(*) FROM vehicle_current_status;'"
# Esperado: número > 0
```

### Critério de sucesso
- Veículos importados no banco
- vehicle_current_status populado
- fleet_context_cache gerado
- Rate limit respeitado (log mostra 60s entre requests)

### Critério de falha / retrabalho
- HasError true → verificar KEY WESO
- Rate limit violado → ajustar fila do scheduler

---

## ETAPA 6 — Chat DeepSeek
**Status:** 🔒 aguarda saldo DeepSeek

### Ações
- [ ] deepseek_client.py: chat_completion(contexto, pergunta, historico)
- [ ] POST /chat/mensagem → valida JWT client, busca contexto, chama DeepSeek, salva
- [ ] GET  /chat/historico → últimas 20 mensagens do cliente autenticado
- [ ] Classificador de tema (localização/velocidade/ignição/parado/outros)
- [ ] System prompt com isolamento por empresa

### System prompt base
```
Você é o assistente de frota da empresa {nome}.
Responda APENAS com os dados fornecidos abaixo.
Seja objetivo e direto. Não invente informações.
Se não souber, diga que não tem o dado disponível.
Não mencione outras empresas ou outros clientes.
```

### Validação
```bash
curl -X POST http://212.85.17.184:8003/chat/mensagem \
  -H "Authorization: Bearer {TOKEN_CLIENTE}" \
  -H "Content-Type: application/json" \
  -d '{"pergunta": "Quantos veículos estão em movimento agora?"}'
# Esperado: {"resposta": "...", "tokens": 120}
```

### Critério de sucesso
- Resposta coerente com dados do banco
- Resposta não contém dados de outros clientes
- Tokens registrados em chat_sessions
- Tema classificado corretamente

### Critério de falha / retrabalho
- 402 DeepSeek → recarregar saldo
- Resposta inventada → revisar system prompt e contexto
- Dados de outro cliente → revisar filtro client_id no context_builder

---

## ETAPA 7 — Frontend base
**Status:** ⬜ pendente

### Ações
- [ ] theme.css com variáveis CSS (claro + escuro)
- [ ] Toggle claro/escuro com localStorage
- [ ] Logo Movisat no header
- [ ] Header com gradiente Amarelo→Verde→Ciano
- [ ] Fonte base e componentes reutilizáveis

### Paleta
```css
--color-yellow:  #F5C500;
--color-green:   #8DC63F;
--color-blue:    #00AEEF;
--color-orange:  #F7941D;
--color-pink:    #D72B6E;
--color-red:     #BE1E2D;

/* Tema claro */
--bg-primary:    #ffffff;
--bg-secondary:  #f5f5f5;
--text-primary:  #1a1a1a;

/* Tema escuro */
--bg-primary:    #1a1a2e;
--bg-secondary:  #16213e;
--text-primary:  #e0e0e0;
```

### Validação
- Abrir no browser: http://212.85.17.184:8003/static/css/theme.css retorna 200
- Toggle muda o tema visualmente
- Logo aparece corretamente
- Responsivo em mobile (testar 375px)

### Critério de falha / retrabalho
- CSS não carrega → verificar static files no FastAPI
- Toggle não persiste → verificar localStorage

---

## ETAPA 8 — Tela de login
**Status:** ⬜ pendente

### Ações
- [ ] login.html: logo centralizada, card de login
- [ ] JS: POST /auth/login, salva token no localStorage
- [ ] Redireciona para /admin ou /chat conforme tipo do token
- [ ] Exibe erro se credenciais inválidas
- [ ] Toggle claro/escuro

### Validação
- Login admin → redireciona para /admin/clientes
- Login cliente → redireciona para /chat
- Senha errada → exibe "Login ou senha incorretos"
- Token salvo no localStorage

### Critério de falha / retrabalho
- Redirect errado → verificar decode do campo `tipo` no JWT
- Token não salvo → verificar key no localStorage

---

## ETAPA 9 — MoviChat (tela do cliente)
**Status:** ⬜ pendente

### Ações
- [ ] chat.html: header com nome da empresa + sair
- [ ] Tela inicial com 4 sugestões coloridas (clicáveis)
- [ ] Interface de chat (bolhas, scroll automático)
- [ ] Indicador de digitação (animação ...)
- [ ] Campo de texto + enviar (Enter ou botão)
- [ ] Carrega histórico das últimas 20 mensagens ao abrir
- [ ] Toggle claro/escuro

### Sugestões fixas (v1)
```
🔵 Onde estão meus veículos agora?
🟠 Algum veículo excedeu a velocidade?
🟢 Quais veículos estão com ignição ligada?
🟡 Veículos parados há mais de 1 hora?
```

### Validação
- Sugestão clica e envia a pergunta
- Bolhas aparecem corretamente (user direita, bot esquerda)
- Scroll vai para última mensagem
- Funciona em mobile

### Critério de falha / retrabalho
- Bolhas sobrepostas → ajustar CSS flex
- Scroll não funciona → ajustar overflow e scroll behavior

---

## ETAPA 10 — Painel admin
**Status:** ⬜ pendente

### Ações
- [ ] Layout com sidebar + área principal
- [ ] Sidebar: Clientes / Consumo / Logs
- [ ] Clientes: tabela + formulário com validação KEY WESO
- [ ] Preview de veículos após validação da KEY
- [ ] Botão Salvar habilitado só após validação OK
- [ ] Consumo: cards de totais + tabela por cliente + gráfico de temas
- [ ] Toggle claro/escuro

### Validação
- Colar KEY inválida → exibe erro em vermelho
- Colar KEY válida → exibe lista de veículos em verde
- Salvar cliente → aparece na tabela
- Consumo → exibe métricas (mesmo que zeradas no início)

### Critério de falha / retrabalho
- Botão salvar ativo sem validar → corrigir lógica JS
- Gráfico não renderiza → verificar dados JSON da API

---

## ETAPA 11 — Testes reais
**Status:** 🔄 WESO ✅ — aguarda saldo DeepSeek

### Checklist
- [x] Criar Moto Help com KEY WESO real (59 veículos únicos)
- [x] Criar XOMV com KEY WESO real (110 veículos)
- [x] Validar KEY → veículos importados automaticamente
- [x] Sync de 5 min funcionando → vehicle_current_status populado
- [x] Batch histórico manual disparado → positions populando
- [ ] Login como Moto Help no MoviChat ← aguarda saldo DeepSeek
- [ ] Fazer 5 perguntas variadas sobre a frota
- [ ] Verificar no admin: métricas de consumo da Moto Help
- [ ] Repetir para XOMV
- [ ] Verificar isolamento: Moto Help não vê dados da XOMV

### Critério de sucesso
- Respostas coerentes com dados reais
- Isolamento confirmado
- Métricas registradas corretamente

---

## ETAPA 12 — Deploy e segurança final
**Status:** ⬜ pendente

### Ações
- [ ] `supervisorctl start ia-agente-movichat`
- [ ] Confirmar acesso em http://212.85.17.184:8003
- [ ] Aplicar SSH hardening (PasswordAuthentication no)
- [ ] Rodar `apt upgrade` (49 pacotes de segurança)
- [ ] Teste em mobile
- [ ] Revisar logs de erro no supervisor

### Validação
```bash
ssh vps-root "supervisorctl status ia-agente-movichat"
# Esperado: RUNNING

curl http://212.85.17.184:8003/
# Esperado: página de login
```

---

---

## ETAPA 13 — Mobile UX/UI completo
**Status:** ✅ aprovado

### Diagnóstico
- CSS sem nenhuma media query → quebra total em mobile
- Sidebar admin: ocupa espaço fixo, sem collapse
- Tabelas: overflow horizontal sem controle
- Grid de métricas: colunas fixas em telas pequenas
- Modal: sem ajuste de largura para mobile
- Header: itens podem sobrepor em telas < 360px
- Formulários: grid 2 colunas quebra em mobile
- Chat: max-width 75% adequado, mas bubbles precisam de padding menor

### Ações
- [ ] Adicionar media queries completas no theme.css (breakpoints: 768px, 480px)
- [ ] Sidebar: hamburger menu em mobile, overlay ao abrir
- [ ] Header: compactar em mobile (logo menor, esconder texto)
- [ ] Tabelas: wrapper com overflow-x auto
- [ ] Métricas: grid 2 colunas em mobile, 1 coluna em < 480px
- [ ] Modal: full-width com margens em mobile
- [ ] Formulários: coluna única em mobile
- [ ] Chat: ajustar padding e tamanho de fonte em mobile
- [ ] Sugestões do chat: scroll horizontal em mobile
- [ ] Botões de ação: tamanho mínimo de toque 44px
- [ ] Login: padding reduzido em mobile

### Validação
```bash
curl -sI http://212.85.17.184:8003/
# Content-Type: text/html
# Verificar <meta viewport> presente em todas as páginas
```
Teste visual: abrir http://212.85.17.184:8003 em 375px (iPhone SE) e 768px (tablet)

### Critério de sucesso
- Nenhum elemento horizontalmente cortado em 375px
- Sidebar colapsa e abre via hamburger em mobile
- Formulários usáveis com teclado virtual aberto
- Botões com área de toque ≥ 44px

### Critério de falha / retrabalho
- Overflow horizontal → rever max-width e padding
- Sidebar não fecha → verificar JS toggle

---

## ETAPA 14 — Gestão de usuários admin
**Status:** ⬜ pendente

### Motivação
Admin único hardcoded no .env não escala. Precisamos de múltiplos usuários admin com controle pelo painel.

### Ações
**Backend:**
- [ ] Nova tabela `admin_users` (id, nome, login, senha_hash, ativo, criado_em)
- [ ] Migration para criar a tabela
- [ ] Migrar admin do .env para banco na primeira inicialização
- [ ] Atualizar `/api/auth/login` para checar `admin_users` além do .env
- [ ] GET  `/api/admin/usuarios` — lista admins
- [ ] POST `/api/admin/usuarios` — cria admin
- [ ] PUT  `/api/admin/usuarios/{id}` — edita (nome, senha, ativo)
- [ ] DELETE não permitido — apenas desativar (ativo=false)

**Frontend (admin/usuarios.html):**
- [ ] Nova página de usuários no painel admin
- [ ] Link "👤 Usuários" na sidebar
- [ ] Tabela com nome, login, status, ações
- [ ] Modal criar/editar usuário (nome, login, senha, confirmar senha)

### Validação
```bash
# Criar novo admin
curl -X POST http://212.85.17.184:8003/api/admin/usuarios \
  -H "Authorization: Bearer {TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{"nome":"Operador 1","login":"op1","senha":"op1senha"}'
# Esperado: 201 {"id":...}

# Login com novo admin
curl -X POST http://212.85.17.184:8003/api/auth/login \
  -d '{"login":"op1","senha":"op1senha"}'
# Esperado: token com tipo=admin
```

### Critério de sucesso
- Múltiplos admins funcionando simultaneamente
- Admin desativado não consegue logar
- Sem possibilidade de deletar o último admin ativo

---

## ETAPA 15 — Logs de erros por cliente (WESO)
**Status:** ⬜ pendente

### Motivação
Erros na API WESO precisam ser rastreáveis por cliente para diagnóstico e reprocessamento.

### Ações
**Backend:**
- [ ] Nova tabela `weso_error_logs`:
  ```sql
  id, client_id, tipo (sync_5min|batch_noturno|manual|validacao),
  endpoint, weso_key_preview (últimos 4 chars),
  http_status, mensagem_erro, payload_enviado, resolvido, criado_em
  ```
- [ ] Migration
- [ ] Registrar automaticamente no sync_service quando HasError=true ou exceção HTTP
- [ ] GET `/api/admin/logs` — lista erros (filtro por client_id, tipo, resolvido)
- [ ] PATCH `/api/admin/logs/{id}/resolver` — marca como resolvido
- [ ] GET `/api/admin/logs/cliente/{client_id}` — histórico do cliente

**Frontend (admin/logs.html):**
- [ ] Link "📋 Logs" na sidebar
- [ ] Filtros: cliente, tipo, apenas não resolvidos
- [ ] Tabela: data, cliente, tipo, erro, status
- [ ] Botão "Marcar resolvido" por linha
- [ ] Badge de contagem de erros não resolvidos na sidebar

### Validação
```bash
# Forçar erro: sync cliente com KEY inválida
# Verificar log gerado:
curl http://212.85.17.184:8003/api/admin/logs \
  -H "Authorization: Bearer {TOKEN}"
# Esperado: lista com o erro registrado
```

### Critério de sucesso
- Erro de API WESO sempre gera entrada no log
- Log mostra cliente, tipo de sync, mensagem de erro
- Admin consegue filtrar e marcar erros como resolvidos
- Sidebar mostra badge com erros pendentes

---

## ETAPA 16 — Consulta ao vivo (1x/hora por cliente)
**Status:** ⬜ pendente

### Motivação
D-1 garante dados de ontem, mas o cliente pode querer "onde estão agora?".
Para não violar o rate limit da WESO (60s/veículo) e não sobrecarregar,
limitar a 1 consulta ao vivo por cliente por hora.

### Arquitetura
```
Cliente pergunta: "onde estão agora?" / "localização atual" / "em movimento"
         ↓
Chat router detecta intenção de posição atual
         ↓
Verifica fleet_live_query: última consulta ao vivo deste cliente
         ↓
┌── < 1 hora ──────────────────────────────────────────────────┐
│ Usa vehicle_current_status (sync 5min)                        │
│ Informa: "dados de HH:MM (Xmin atrás)"                       │
└───────────────────────────────────────────────────────────────┘
         ↓
┌── ≥ 1 hora ou nunca ──────────────────────────────────────────┐
│ Chama WESO UltimaPosicao ao vivo                              │
│ Atualiza vehicle_current_status + fleet_context_cache         │
│ Atualiza fleet_live_query.ultima_consulta                     │
│ Responde com dados frescos                                    │
└───────────────────────────────────────────────────────────────┘
```

### Ações
**Backend:**
- [ ] Nova tabela `fleet_live_query`:
  ```sql
  client_id (PK FK), ultima_consulta TIMESTAMP, total_consultas INT
  ```
- [ ] Migration
- [ ] Detector de intenção em `deepseek_client.py`:
  palavras-chave: agora, atual, momento, onde estão, em movimento, localização
- [ ] Lógica no `/api/chat/mensagem`:
  1. Classificar se é consulta ao vivo
  2. Verificar última consulta do cliente
  3. Se ≥ 1h → chamar sync ao vivo, atualizar cache
  4. Se < 1h → usar cache, informar horário dos dados
- [ ] Resposta inclui metadado: `{"ao_vivo": true/false, "dados_de": "14:32"}`

**Frontend:**
- [ ] Indicador visual no chat: chip "🔴 Ao vivo" ou "📦 Dados de 14:32"
- [ ] Se bloqueado (< 1h): bolha bot explica quando pode consultar de novo

### Validação
```bash
# Primeira consulta ao vivo
POST /api/chat/mensagem {"pergunta": "onde estão meus veículos agora?"}
# Esperado: {"resposta":"...", "ao_vivo": true, "dados_de": "HH:MM"}

# Segunda consulta dentro de 1h
POST /api/chat/mensagem {"pergunta": "localização atual dos veículos"}
# Esperado: resposta com dados cached + "ao_vivo": false + "dados_de": "HH:MM"

# Verificar tabela fleet_live_query
ssh vps "sudo -u postgres psql -d ia_agente_movichat -c 'SELECT * FROM fleet_live_query;'"
```

### Critério de sucesso
- Primeira consulta ao vivo busca da WESO em tempo real
- Segunda consulta dentro de 1h usa cache e informa horário
- Rate limit nunca violado
- Log registrado em weso_error_logs se consulta ao vivo falhar

---

---

## Arquitetura de dados — fluxo consolidado

```
WESO API ──(1 min)──► sync_service.py
                           │
                           ├─ Placa nova? → INSERT vehicles (placa + eqp_id)
                           ├─ Placa existe? → UPDATE vehicle_current_status
                           └─ Reconstrói fleet_context_cache
                                    │
                                    ▼
                             PostgreSQL (base offline)
                             ├─ vehicles              ← read-only (vem da WESO)
                             ├─ vehicle_current_status ← read-only (vem da WESO)
                             ├─ positions             ← read-only (vem da WESO)
                             ├─ vehicle_daily_summary ← calculado pelo sistema
                             └─ fleet_context_cache   ← pré-montado para DeepSeek

Cliente pergunta
    │
    ├─ Ação Rápida? → consulta direto no banco → 0 tokens DeepSeek
    └─ Pergunta livre? → DeepSeek lê fleet_context_cache → responde
                         (DeepSeek NUNCA chama a WESO diretamente)
```

### Regras de integridade dos dados WESO
- Veículos, posições e status que vêm da WESO são **imutáveis pelo usuário**
- Admin pode editar apenas: `apelido` e `ativo` do veículo
- Qualquer outro campo é read-only — exibido em modal de consulta, sem formulário de edição

---

## ETAPA 17 — Ações rápidas (sem IA)
**Status:** ⬜ pendente

### Motivação
A maioria das consultas de frota são repetitivas e estruturadas.
Executá-las via DeepSeek desperdiça tokens e aumenta latência.
Ações rápidas consultam o banco diretamente — instantâneas e gratuitas.

### Ações
**Backend — novos endpoints (sem DeepSeek):**
- [ ] `GET /api/client/acoes/placas` → lista todos os veículos ativos do cliente (ordem alfabética), com status atual
- [ ] `GET /api/client/acoes/ultima-posicao` → última posição de cada veículo (ordem alfabética), campos: placa, apelido, local, velocidade, ignição, atualizado_em
- [ ] `GET /api/client/acoes/em-movimento` → veículos com ignição=true e velocidade>0
- [ ] `GET /api/client/acoes/parados` → veículos parados há mais de 1h (ignicao=true, velocidade=0)
- [ ] `GET /api/client/acoes/excesso-velocidade` → veículos que excederam velocidade hoje (via vehicle_daily_summary)
- [ ] `GET /api/client/acoes/bateria-baixa` → veículos com bateria < 12V

**Frontend — tela inicial MoviChat:**
- [ ] Seção "Ações Rápidas" abaixo das sugestões de IA
- [ ] 6 botões coloridos com as cores Movisat
- [ ] Resposta renderizada como tabela inline no chat (sem bolha de IA)
- [ ] Chip "⚡ Dados diretos" (distingue de resposta IA)
- [ ] Se nenhum dado disponível → mensagem clara sem chamar DeepSeek

### Validação
```bash
TOKEN_CLI=... # token de cliente com veículos no banco
curl http://127.0.0.1:8002/api/client/acoes/placas -H "Authorization: Bearer $TOKEN_CLI"
# Esperado: lista ordenada de veículos com status
curl http://127.0.0.1:8002/api/client/acoes/ultima-posicao -H "Authorization: Bearer $TOKEN_CLI"
# Esperado: array com placa, local, velocidade, ignicao
```

### Critério de sucesso
- Todos os 6 endpoints retornam 200 com dados estruturados
- Nenhum endpoint chama DeepSeek
- Frontend distingue visualmente resposta rápida de resposta IA

---

## ETAPA 18 — Cadastro completo de cliente
**Status:** ⬜ pendente

### Motivação
Cadastro atual tem apenas login/senha/KEY. Precisa de dados empresariais reais para identificação e gestão de múltiplos clientes.

### Campos novos na tabela `clients`
```sql
ALTER TABLE clients ADD COLUMN razao_social   VARCHAR(150);
ALTER TABLE clients ADD COLUMN cnpj           VARCHAR(18);   -- formato 00.000.000/0001-00
ALTER TABLE clients ADD COLUMN contato_nome   VARCHAR(100);
ALTER TABLE clients ADD COLUMN contato_email  VARCHAR(100);
ALTER TABLE clients ADD COLUMN contato_tel    VARCHAR(20);
ALTER TABLE clients ADD COLUMN observacoes    TEXT;
ALTER TABLE clients ADD COLUMN ativo_desde    DATE;
```

### Ações
- [ ] Migration com os novos campos
- [ ] Atualizar schemas Pydantic (ClienteCreate, ClienteUpdate)
- [ ] Atualizar modal de cadastro no frontend com todos os campos
- [ ] Validação de formato CNPJ (XX.XXX.XXX/XXXX-XX) no frontend
- [ ] Exibir dados completos na tabela de clientes (expandir colunas ou modal de detalhe)

### Validação
```bash
curl -X POST http://127.0.0.1:8002/api/admin/clientes \
  -d '{"nome":"Moto Help","login":"mh","senha":"x","cnpj":"00.000.000/0001-00","razao_social":"Moto Help Ltda","contato_email":"[email protected]"}'
# Esperado: 201 com todos os campos persistidos
```

---

## ETAPA 19 — Criptografia da KEY WESO
**Status:** ⬜ pendente

### Motivação
A KEY WESO é credencial de acesso a dados de terceiros. Guardar em plaintext expõe todas as frotas em caso de vazamento de banco.

### Arquitetura
```
.env: ENCRYPTION_KEY=<base64 de 32 bytes gerado na instalação>

Fluxo ao salvar:
  Admin cola KEY → sistema testa /UltimaPosicao?key=...
       ↓ sucesso
  Fernet.encrypt(KEY) → armazena texto cifrado no banco
  Exibe como: ••••••••••••••••

Fluxo ao usar (sync_service):
  Fernet.decrypt(client.weso_key) → usa KEY real para chamar WESO
```

### Ações
- [ ] Instalar `cryptography` no venv
- [ ] Adicionar `ENCRYPTION_KEY` ao `.env` (gerar na VPS: `python3 -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`)
- [ ] `services/crypto_service.py`: funções `encrypt_key(raw)` e `decrypt_key(encrypted)`
- [ ] Atualizar `admin.py`: criptografar ao salvar cliente com KEY
- [ ] Atualizar `sync_service.py`: descriptografar ao usar KEY
- [ ] Atualizar frontend: campo KEY como `type=password`, exibir `••••••••` após salvo
- [ ] Migration: sem alteração de schema (coluna já existe, só muda o conteúdo)

### Critério de sucesso
- KEY armazenada no banco não é legível em plaintext
- Sync continua funcionando normalmente após criptografia
- Admin não consegue ver a KEY original pela interface

### Critério de falha / retrabalho
- Sync falha após migrar → verificar se decrypt está correto
- ENCRYPTION_KEY perdida → impossível recuperar — backup obrigatório do .env

---

## ETAPA 20 — Importação via planilha
**Status:** ⬜ pendente

### Ações
**Backend:**
- [ ] `GET /api/admin/clientes/template` → gera e retorna `.xlsx` com colunas preenchidas de exemplo:
  `Nome | Razão Social | CNPJ | Login | Senha | KEY WESO | Contato Nome | Contato Email | Contato Tel`
- [ ] `POST /api/admin/clientes/importar` → recebe `.xlsx`, processa linha a linha:
  1. Valida campos obrigatórios (Nome, Login, Senha)
  2. Verifica login duplicado no banco
  3. Testa KEY WESO se informada
  4. Se KEY OK → criptografa e cria cliente
  5. Registra resultado por linha: sucesso ou motivo do erro
- [ ] Retorna relatório JSON: `{importados: N, erros: [{linha: X, motivo: "..."}]}`

**Frontend:**
- [ ] Botão "⬇ Baixar modelo" → chama template endpoint
- [ ] Botão "⬆ Importar planilha" → input file `.xlsx`
- [ ] Modal de resultado: tabela com status por linha
- [ ] Linhas com erro destacadas em vermelho com motivo

### Validação
```bash
# Download template
curl http://127.0.0.1:8002/api/admin/clientes/template -H "Authorization: Bearer $TOKEN"
# Esperado: arquivo .xlsx com colunas e linha de exemplo

# Upload com dados válidos
curl -X POST http://127.0.0.1:8002/api/admin/clientes/importar \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@clientes.xlsx"
# Esperado: {"importados": N, "erros": [...]}
```

### Critério de sucesso
- Template baixável com exemplo real preenchido
- Importação processa todas as linhas independentemente (não cancela em erro)
- Relatório identifica linha e motivo de cada falha

---

## ETAPA 21 — Base offline + auto-registro de veículos
**Status:** ⬜ pendente

### Motivação
Garantir que toda placa que aparece na resposta da WESO seja automaticamente registrada e mantida no banco, sem duplicação, sem intervenção manual.

### Lógica de auto-registro (já parcialmente implementada — revisar e solidificar)
```python
Para cada veículo retornado por UltimaPosicao:
  1. Extrai placa limpa: "APELIDO (PLACA)" → "PLACA"
  2. SELECT vehicle WHERE client_id=X AND placa=PLACA
  3. Não existe → INSERT vehicle(client_id, placa, eqp_id)
  4. Existe     → UPDATE vehicle SET eqp_id=... WHERE id=...
  5. Upsert vehicle_current_status com todos os campos da posição
  6. Calcula parado_desde: se vel=0 e ignição=true/false → registra quando começou
```

### Ações
- [ ] Revisar e solidificar lógica de upsert no `sync_service.py`
- [ ] Garantir que `eqp_id` seja sempre atualizado (WESO pode mudar)
- [ ] Adicionar campo `ultima_vez_visto` em `vehicles` (timestamp do último sync bem-sucedido)
- [ ] Log de novos veículos descobertos: registrar em `weso_error_logs` com tipo `novo_veiculo` para rastreabilidade
- [ ] Migration para `ultima_vez_visto`

### Critério de sucesso
- Primeiro sync de um cliente novo cria todos os veículos automaticamente
- Segundo sync não duplica nenhuma placa
- `eqp_id` sempre consistente com a WESO

---

## ETAPA 22 — Histograma do dia por placa
**Status:** ⬜ pendente

### Motivação
Dar ao cliente visibilidade rápida da atividade de uma placa ao longo do dia sem precisar perguntar ao DeepSeek.

### Design do histograma (sem biblioteca externa)
```
ABC-1234 — 02/06/2026

00 01 02 03 04 05 06 07 08 09 10 11 12 13 14 15 16 17 18 19 20 21 22 23
░░ ░░ ░░ ░░ ░░ ░░ ██ ██ ██ ▓▓ ██ ██ ░░ ░░ ██ ██ ░░ ░░ ░░ ░░ ░░ ░░ ░░ ░░

██ Em movimento   ▓▓ Parado c/ motor   ░░ Desligado

Resumo: Km 234 · Máx 95km/h · Ignição 3x · Motor total 9h20
Eventos: ⚡ Velocidade excedida 14h32 · 🔑 Ignição 06:12 / 09:44 / 14:01
```

### Ações
**Backend:**
- [ ] `GET /api/client/histograma?placa=ABC1234&data=2026-06-02` → retorna array de 24 objetos (um por hora) com estado predominante + eventos da hora
- [ ] Usa `positions` para datas no histórico, `vehicle_current_status` para hoje
- [ ] Se placa não pertence ao cliente → 403
- [ ] Se placa não tem dados para a data → `{"disponivel": false, "mensagem": "Sem dados para ABC-1234 em 02/06/2026. Verifique a placa ou a data."}`

**Frontend:**
- [ ] Botão "📊 Histograma do dia" nas ações rápidas
- [ ] Input para digitar placa + seletor de data (padrão: hoje)
- [ ] Render do histograma em CSS puro (blocos coloridos 24h)
- [ ] Fallback visual quando dados indisponíveis

### Validação
```bash
curl "http://127.0.0.1:8002/api/client/histograma?placa=ABC1234&data=2026-06-02" \
  -H "Authorization: Bearer $TOKEN_CLI"
# Esperado: array 24h com estado + resumo do dia

# Placa inexistente
curl "http://127.0.0.1:8002/api/client/histograma?placa=ZZZ9999&data=2026-06-02" \
  -H "Authorization: Bearer $TOKEN_CLI"
# Esperado: {"disponivel": false, "mensagem": "..."}
```

---

## ETAPA 23 — Modais read-only admin (veículos e posições)
**Status:** ⬜ pendente

### Motivação
Admin precisa visualizar dados que vêm da WESO (veículos, posições, status) sem possibilidade de edição — preserva integridade dos dados.

### Ações
**Frontend:**
- [ ] Modal "Ver veículo" na tabela de veículos do drawer: exibe todos os campos da WESO (placa, eqpId, status, última posição, bateria, motorista)
- [ ] Modal "Ver posições" por veículo: tabela com últimas 50 posições (data, hora, local, vel, evento)
- [ ] Nenhum campo editável nesses modais (somente leitura)
- [ ] Botão "Ver histograma" no modal do veículo → abre histograma do dia

**Backend:**
- [ ] `GET /api/admin/veiculos/{id}/posicoes?limite=50` → últimas posições do veículo (admin)
- [ ] Protegido por `get_current_admin`

### Critério de sucesso
- Modal abre sem formulário de edição
- Dados consistentes com o banco
- Admin consegue navegar veículo → posições → histograma

---

---

## ETAPA 24 — Usuários por empresa (client_users)
**Status:** ⬜ pendente

### Motivação
Hoje cada empresa tem 1 login. Precisa-se de múltiplos usuários por empresa, cada um com nome, CPF, telefone e senha própria. O dono da empresa (criado automaticamente) pode criar até 3; acima de 3, somente admin.

### Padrão de senha inicial
```
login_empresa.(DDMMYY da data de criação da empresa)
Exemplo: xomv.020626
```

### Ações
**Backend:**
- [ ] Nova tabela `client_users`:
  ```sql
  id, client_id (FK), nome, cpf, telefone, login, senha_hash,
  is_owner BOOLEAN DEFAULT false, ativo BOOLEAN DEFAULT true, criado_em
  ```
- [ ] Migration + migrar `clients.login/senha_hash` para `client_users` como `is_owner=true`
- [ ] `clients` perde `login` e `senha_hash` (ficam só dados da empresa)
- [ ] JWT: incluir `user_id` + `client_id` no payload (tipo=client)
- [ ] Auth: checar `client_users` no lugar de `clients`
- [ ] GET/POST/PUT `/api/client/usuarios` — owner gerencia seus próprios usuários (limite 3)
- [ ] GET/POST/PUT `/api/admin/clientes/{id}/usuarios` — admin gerencia sem limite (máx 10)
- [ ] Regra: não pode desativar o único owner ativo

**Frontend:**
- [ ] Tela de perfil/usuários no chat (owner acessa)
- [ ] Admin: aba de usuários no drawer do cliente

### Validação
```bash
# Criar user secundário como owner
TOKEN_XOMV=...
curl -X POST http://212.85.17.184:8003/api/client/usuarios \
  -H "Authorization: Bearer $TOKEN_XOMV" \
  -d '{"nome":"Maria","login":"xomv_maria","senha":"senha123","cpf":"000.000.000-00","telefone":"(31)99999-9999"}'
# Esperado: 201

# Login com novo user
curl -X POST http://212.85.17.184:8003/api/auth/login \
  -d '{"login":"xomv_maria","senha":"senha123"}'
# Esperado: token com tipo=client, client_id=3 (XOMV)
```

### Critério de sucesso
- Owner pode criar até 3 usuários adicionais
- 4º usuário pelo owner → 403
- Admin pode criar até 10 sem restrição
- Todos os usuários da empresa veem os mesmos dados (mesmo client_id)

---

## ETAPA 25 — Veículos RD (redundantes)
**Status:** ⬜ pendente

### Contexto
WESO retorna placas no formato `PLACA (RD)` que são equipamentos de redundância — o mesmo veículo físico com dois rastreadores. Precisam ser rastreados separadamente para detecção de falha, mas excluídos dos relatórios de gestão.

### Ações
- [ ] Adicionar `is_redundant BOOLEAN DEFAULT false` na tabela `vehicles`
- [ ] Migration
- [ ] `extrair_placa` retorna flag `is_redundant=True` quando encontra sufixo `(RD)`
- [ ] Sync: marcar veículos RD automaticamente no upsert
- [ ] Sync RD: ciclo separado, 1x/hora (não entra no ciclo de 5 min)
- [ ] Consistência: comparar lat/lng do RD vs principal — se distância > 500m → alerta em `weso_error_logs` tipo `inconsistencia_rd`
- [ ] Todos os endpoints de relatório/ação rápida filtram `is_redundant=false` por padrão

### Validação
```bash
# Verificar veículos RD marcados
ssh vps "# [exemplo obsoleto: expunha senha no shell. Usar script lendo .env]  psql \
  -c 'SELECT placa, is_redundant FROM vehicles WHERE client_id=2 ORDER BY placa LIMIT 5;'"
```

---

## ETAPA 26 — Chat UX: tela inicial + árvore de relatórios
**Status:** ⬜ pendente

### Fluxo principal
```
Login → Tela inicial do chat
  ├─ [💬 Conversar com MoviChat]  → chat livre com DeepSeek
  └─ [📊 Relatórios]              → árvore de relatórios (sem IA)

Relatórios — Nível 1 (tipo):
  [🔴 Ociosidade] [📏 KM Rodados] [⚡ Velocidade] [😴 Sem uso] [📍 Posição atual]

Relatórios — Nível 2 (período):
  [Hoje] [Ontem] [Esta semana] [Este mês] [Personalizado]

Relatórios — Nível 3 (escopo):
  [Toda a frota] [Escolher placa ↓] [Escolher motorista ↓]

Relatórios — Nível 4 (saída):
  [Ver nesta conversa] [Gerar PDF] [Gerar Planilha]
```

### Regras de navegação
- Botão **[← Voltar]** em todos os níveis
- Botão **[🏠 Menu Principal]** em todos os níveis
- Resultado inline: chip `⚡ Dados diretos` (sem bolha de IA)
- Interceptor: se usuário digitar pergunta que bate keywords conhecidas → função local sem IA

### Segurança do input
- Validar: somente texto puro — rejeitar HTML, scripts, comandos SQL
- Mensagem clara: "Somente mensagens de texto são permitidas."
- Sanitização server-side antes de qualquer processamento
- Rate limit por usuário: máx 30 msgs/min

### Session timeout
- 10 minutos de ociosidade → retorna à tela inicial
- Limpa estado de navegação (mantém token válido)
- Aviso visual: "Sessão encerrada por inatividade."

### Ações
- [ ] Redesign `chat.html`: tela inicial com 2 botões (Conversar / Relatórios)
- [ ] Componente de árvore de relatórios com 4 níveis
- [ ] Botões Voltar e Menu Principal em todos os níveis
- [ ] Lógica de timeout: `setTimeout` reset a cada interação
- [ ] Validação de input no frontend + backend
- [ ] Interceptor de keywords no backend antes de chamar DeepSeek
- [ ] Render de tabela inline com chip `⚡ Dados diretos`

---

## ETAPA 27 — Relatórios de gestão (sem IA)
**Status:** ⬜ pendente

### Motivação
Consultas estruturadas de gestão não precisam de IA — SQL direto é mais rápido, gratuito e auditável.

### Endpoints novos
```
GET /api/client/relatorios/ociosidade?de=&ate=&placa=
  → ranking: placa, tempo_ocioso_min, % do período, endereço mais frequente

GET /api/client/relatorios/ranking-km?de=&ate=
  → ranking: placa, km_total, km_media_dia, max_velocidade

GET /api/client/relatorios/excesso-velocidade?de=&ate=
  → ranking: placa, qtd_excessos, velocidade_max, data_pior_dia

GET /api/client/relatorios/sem-uso?de=&ate=
  → lista: placas sem nenhum evento de ignição no período

GET /api/client/relatorios/resumo-frota?data=
  → snapshot do dia: totais em movimento / ociosos / desligados / km total frota
```

### Campo necessário no summary (pré-requisito)
```sql
ALTER TABLE vehicle_daily_summary ADD COLUMN tempo_ocioso_min INT DEFAULT 0;
ALTER TABLE vehicle_daily_summary ADD COLUMN tempo_desligado_min INT DEFAULT 0;
-- tempo_parado_min passa a ser apenas: velocidade=0 (qualquer ignição)
-- tempo_ocioso_min: velocidade=0 AND ignicao=true
-- tempo_desligado_min: ignicao=false
```

### Ações
- [ ] Migration para `tempo_ocioso_min` e `tempo_desligado_min`
- [ ] Atualizar `_calcular_summary` no sync_service para separar os 3 estados
- [ ] Recalcular summaries existentes (se houver dados históricos)
- [ ] 5 endpoints de relatório com filtros de data e placa
- [ ] Exportação: xlsx e pdf por relatório (reusa export_service existente)

---

## ETAPA 28 — Motoristas (tracking e consultas)
**Status:** ⬜ pendente

### Motivação
WESO retorna o campo `mot` (motorista) em algumas posições. Assim como placas são auto-registradas, motoristas devem ser auto-registrados para permitir consultas por nome.

### Ações
**Backend:**
- [ ] Nova tabela `motoristas`:
  ```sql
  id, client_id (FK), nome, ultima_vez_visto TIMESTAMP, ativo BOOLEAN DEFAULT true
  UNIQUE(client_id, nome)
  ```
- [ ] Migration
- [ ] Auto-registro no sync_service: se `mot` não nulo → upsert `motoristas`
- [ ] `vehicle_current_status`: campo `motorista` já existe — manter
- [ ] `GET /api/client/motoristas` → lista motoristas do cliente com status atual
- [ ] Relatórios filtráveis por motorista (reusa endpoints Etapa 27)

**IA — integração híbrida:**
- [ ] Interceptor: "onde está [nome]?" → busca motorista + vehicle_current_status → resposta direta (sem DeepSeek)
- [ ] Interceptor: "quanto [nome] rodou hoje?" → busca vehicle_daily_summary por motorista → IA formata
- [ ] "quanto tempo [nome] ficou parado com motor?" → IA chama função local → retorna dado estruturado

---

## ETAPA 29 — Deploy e segurança final
**Status:** ⬜ pendente
*(renumerada — era Etapa 12)*

### Ações
- [ ] `supervisorctl start ia-agente-movichat` (autostart=false → true após validação completa)
- [ ] SSH hardening: `PasswordAuthentication no`
- [ ] `apt upgrade` (pacotes de segurança pendentes)
- [ ] Configurar backup automático do `.env` (contém ENCRYPTION_KEY — perda = dados inacessíveis)
- [ ] Revisar logs de erro no supervisor
- [ ] Teste completo em mobile (375px e 768px)
- [ ] Verificar rate limiting nginx (atual: 30r/m)

### Validação
```bash
ssh vps-root "supervisorctl status ia-agente-movichat"
# Esperado: RUNNING

curl http://212.85.17.184:8003/
# Esperado: página de login
```

---

---

## ETAPA 36 — LLM Gateway dual-provider
**Status:** ✅ aprovado

### Arquitetura

```
routers/chat.py
      │
      ▼
services/llm/gateway.py   ← get_gateway().chat_completion()
      │
services/llm/params.py    ← LLMParams (middlepoint canônico)
      │
   ┌──┴──┐
   │     │
providers/groq.py    providers/deepseek.py
Llama 3.2 1B         DeepSeek v4-flash
(primary, gratuito)  (secondary, pago)
```

### Estrutura de arquivos
```
services/llm/
  __init__.py          ← exports: get_gateway, LLMParams, classificar_tema
  params.py            ← LLMParams (middlepoint)
  gateway.py           ← LLMGateway, RoutingStrategy, get_gateway()
  providers/
    __init__.py
    base.py            ← LLMProvider ABC
    deepseek.py        ← adapter DeepSeek
    groq.py            ← adapter Groq/Llama
services/deepseek_client.py  ← shim backward-compat (redireciona para llm.gateway)
```

### Parâmetros canônicos (LLMParams)

| Parâmetro | Groq | DeepSeek | Padrão |
|-----------|------|----------|--------|
| `temperature` | ✅ | ✅ | 0.3 |
| `max_tokens` | ✅ | ✅ | 512 |
| `top_p` | ✅ | ✅ | 0.9 |
| `stream` | ✅ | ✅ | False |
| `stop` | ✅ | ✅ | None |
| `presence_penalty` | ❌ filtrado | ✅ | via extras |
| `frequency_penalty` | ❌ filtrado | ✅ | via extras |

### Estratégias de roteamento

| `LLM_STRATEGY` | Comportamento |
|----------------|---------------|
| `single` | Usa apenas `LLM_PROVIDER` |
| `fallback` | Primary → Secondary se falhar ou sem key |
| `shadow` | Ambos rodam; retorna primary; loga secondary |
| `smart` | Query simples → Groq · Query complexa → DeepSeek |

### Variáveis de ambiente

```env
LLM_PROVIDER=groq           # groq | deepseek
LLM_STRATEGY=single         # single | fallback | shadow | smart
LLM_SMART_THRESHOLD=800     # tokens — acima disso, SMART usa deepseek
GROQ_API_KEY=               # obter em console.groq.com (gratuito)
DEEPSEEK_API_KEY=sk-...     # dormente até ter saldo
```

### Como ativar o Groq (MVP)

```bash
# 1. Adicionar key no .env da VPS
ssh vps "sed -i 's/GROQ_API_KEY=/GROQ_API_KEY=gsk_SUA_KEY/' /home/claude/IA_agente_Movichat/.env"

# 2. Reiniciar
ssh vps-root "supervisorctl restart ia-agente-movichat"

# 3. Testar
curl -X POST http://212.85.17.184:8003/api/chat/mensagem \
  -H "Authorization: Bearer TOKEN_CLIENTE" \
  -H "Content-Type: application/json" \
  -d '{"pergunta": "Quantos veículos estão em movimento agora?"}'
```

### Como ativar DeepSeek quando tiver saldo

```bash
ssh vps "sed -i 's/LLM_PROVIDER=groq/LLM_PROVIDER=deepseek/' /home/claude/IA_agente_Movichat/.env && supervisorctl restart ia-agente-movichat"
```

### Como adicionar um novo provider

1. Criar `services/llm/providers/novo.py` herdando `LLMProvider`
2. Implementar `complete()` e `is_configured`
3. Registrar em `_PROVIDERS` no `gateway.py`
4. Adicionar `LLM_PROVIDER=novo` no `.env`

---

## ETAPA 37 — Quick wins UX
**Status:** ✅ aprovado

### Motivação
Três melhorias de baixíssimo esforço que poliam a experiência sem risco de regressão.

### Ações
- [x] **37.1 — Spinner no login** (`login.html`): substituir texto "Entrando..." por spinner SVG animado + desabilitar formulário inteiro durante a requisição. Impede cliques múltiplos em conexão lenta.
- [x] **37.2 — Datalist de placas** (`chat.html`): no campo de placa do histograma, carregar `/api/client/acoes/placas` e montar `<datalist>` com autocompletar. Reduz erro de digitação.
- [x] **37.3 — Dot colorido nos chips de status** (`chat.html` + `theme.css`): adicionar `<span class="dot dot-mov">` pulsante nos chips "em movimento / parado c/ motor / desligado" da tela inicial.

### Validação
- Login com rede lenta: spinner aparece, botão fica desabilitado
- Histograma: digitar 3 letras sugere placas da frota
- Tela inicial: dots coloridos visíveis, dot de movimento pulsa

### Critério de sucesso
- Nenhuma regressão nas funcionalidades existentes
- Três melhorias visíveis no browser sem erros JS

### Critério de falha / retrabalho
- Spinner não aparece → verificar CSS keyframes
- Datalist vazio → verificar endpoint `/api/client/acoes/placas` + autenticação

---

## ETAPA 38 — Dashboard KPI (cards tela inicial)
**Status:** ✅ aprovado

### Motivação
A tela inicial do chat exibe apenas 2 botões. Com os dados já disponíveis via endpoints existentes, adicionar 3 cards de KPI dá ao cliente uma visão imediata do estado da frota ao abrir o app.

### Cards planejados
| Card | Dado | Fonte |
|------|------|-------|
| Km rodados hoje | Soma `km_rodados` do dia atual | `/api/client/relatorios/resumo-frota?data=hoje` |
| Veículos ociosos agora | Contagem `parados_motor_ligado` | `fleet_context_cache.resumo_frota` |
| Ocorrências críticas (7 dias) | Contagem tipo `critico` | `/api/client/eventos?tipo=critico&dias=7` |

### Ações
**Frontend (`chat.html`):**
- [x] Seção `<div id="kpi-cards">` acima dos botões "Conversar" / "Relatórios"
- [x] 3 cards horizontais responsivos (1 coluna em mobile, 3 em desktop)
- [x] Skeleton loading enquanto carrega
- [x] Carregar via `Promise.allSettled` ao abrir a tela (falha parcial não quebra dashboard)
- [x] Clicar no card de ocorrências → abre ação rápida "Eventos críticos"

**Backend:**
- [x] Verificar se `/api/client/relatorios/resumo-frota` já aceita `data=hoje` — suporte confirmado

### Validação
```bash
# Cards carregam sem erro
# Acessar http://212.85.17.184:8003/chat como xomv — 3 cards visíveis acima dos botões
# Em mobile (375px): 1 card por linha, sem overflow
```

### Critério de sucesso
- 3 cards carregam em < 1s após login
- Valores coerentes com os dados do banco
- Layout responsivo sem quebra em mobile

### Critério de falha / retrabalho
- Cards não carregam → verificar chamadas API + token
- Layout quebra em mobile → ajustar grid

---

## ETAPA 32 — Mapa de frota (Leaflet.js)
**Status:** 🚫 cancelado

> MoviChat é um assistente de consultas de frota, não um sistema de rastreamento. O mapa não faz parte do escopo. Dados de lat/lng estão disponíveis para consulta via LLM e endpoints existentes.

### Motivação (contexto original)
Com 169 veículos com lat/lng atualizados a cada 5 min, um mapa interativo é o diferencial mais percebido pelo cliente. Zero backend adicional necessário.

### Arquitetura
```
Frontend → GET /api/client/acoes/ultima-posicao (já existe)
         → Leaflet.js via CDN
         → Pins coloridos por status
         → Auto-refresh a cada 5 min (coincide com sync)
```

### Cores dos pins
| Status | Cor |
|--------|-----|
| Em movimento | Verde `#8DC63F` |
| Parado c/ motor ligado | Amarelo `#F5C500` |
| Parado c/ motor desligado | Cinza `#9E9E9E` |

### Ações
**Frontend:**
- [ ] Aba "🗺️ Mapa" na tela inicial do chat (ao lado de "Conversar" / "Relatórios")
- [ ] Container `<div id="map">` com height: `calc(100vh - 120px)`
- [ ] Leaflet.js + Leaflet.markercluster via CDN
- [ ] Popup por pin: placa, apelido, motorista, velocidade, endereço, atualizado_em
- [ ] Auto-refresh `setInterval(atualizarMapa, 300000)`
- [ ] Botão "Centralizar frota" (fitBounds nos pins visíveis)
- [ ] `/admin/mapa` para o admin (mesma lógica, todos os clientes por cor diferente)

**Backend:**
- [ ] Verificar se `/api/client/acoes/ultima-posicao` retorna `lat` e `lng` — se não, adicionar

### Validação
```bash
# Acessar /chat como xomv — aba Mapa aparece
# Clicar → mapa carrega com pins dos 110 veículos XOMV
# Pin verde em veículo em movimento → popup com dados corretos
# Refresh após 5min → pins atualizados
```

### Critério de sucesso
- Todos os veículos com lat/lng aparecem no mapa
- Popup com dados corretos por pin
- Sem pins de outro cliente (isolamento mantido)
- Funciona em mobile (touch/zoom)

### Critério de falha / retrabalho
- Mapa não carrega → verificar CDN Leaflet + CSP headers
- Pins no oceano (lat/lng zerados) → filtrar coordenadas `(0,0)` antes de plotar

---

## ETAPA 33 — idCartao em positions
**Status:** ⬜ pendente

### Motivação
O campo `idCartao` (identificador RFID do motorista) vem na resposta do ConsultaVeiculo mas é descartado. Salvar este campo em `positions` permite cruzar historicamente quem dirigiu cada veículo e quando, enriquecendo relatórios e o contexto do LLM.

### Ações
**Backend:**
- [ ] Verificar se `positions.mot_id INT` já existe na tabela (foi adicionado na migration `c1d2e3f4a5b6` — confirmar)
- [ ] Se não existe: migration para adicionar `mot_id INT` em `positions`
- [ ] `sync_service.py` — `_sync_historico_cliente`: salvar `idCartao` → `positions.mot_id` ao processar batch
- [ ] `context_builder.py`: ao montar `ativos_agora`, cruzar `positions.mot_id` com `motoristas.id_externo` para histórico de motoristas por veículo

### Validação
```bash
ssh vps "# [exemplo obsoleto: expunha senha no shell. Usar script lendo .env]  psql \
  -c 'SELECT mot_id, count(*) FROM positions WHERE mot_id IS NOT NULL GROUP BY mot_id ORDER BY count DESC LIMIT 5;'"
# Esperado: IDs de motoristas com contagens após próximo batch
```

### Critério de sucesso
- `positions.mot_id` populado após batch noturno
- Cruzamento com `motoristas.id_externo` retorna nomes corretos
- LLM responde "quem dirigiu ABC-1234 ontem?" com dado histórico real

---

## ETAPA 31 — Cercas virtuais
**Status:** ⬜ pendente

### Motivação
Campo `cercas` presente na resposta ConsultaVeiculo da WESO mas não processado. Detectar quando veículos entram/saem de zonas proibidas gera ocorrências automáticas. Etapa 32 (mapa) foi cancelada — cercas funcionarão apenas como alertas/ocorrências no widget existente, sem visualização em mapa.

### Ações
**Backend:**
- [ ] Nova tabela `cercas`:
  ```sql
  id SERIAL PK, client_id FK, nome VARCHAR(100),
  coordenadas JSONB,   -- polygon de lat/lng
  ativo BOOLEAN DEFAULT true, criado_em TIMESTAMP
  ```
- [ ] Migration
- [ ] `sync_service.py`: ao receber `cercas != null` no ConsultaVeiculo → criar ocorrência tipo `cerca_virtual` com placa + nome da cerca + timestamp
- [ ] `GET /api/client/cercas` — lista cercas do cliente
- [ ] `POST /api/client/cercas` — criar cerca (owner)
- [ ] `GET /api/admin/clientes/{id}/cercas` — admin

**Frontend:**
- [ ] Camada de polígonos no mapa (Etapa 32) — visualização das cercas
- [ ] Formulário para desenhar/salvar cerca (draw plugin do Leaflet)
- [ ] Ocorrências tipo `cerca_virtual` já aparecem no widget de eventos (Etapa 30)

### Validação
```bash
# Criar cerca via API
curl -X POST http://212.85.17.184:8003/api/client/cercas \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"nome":"Área restrita centro","coordenadas":[...]}'
# Esperado: 201

# Após batch: verificar ocorrências geradas
curl http://212.85.17.184:8003/api/client/eventos?tipo=cerca_virtual \
  -H "Authorization: Bearer $TOKEN"
```

---

## ETAPA 34 — Alertas push (ocorrências críticas)
**Status:** ⬜ pendente

### Motivação
Hoje o cliente só vê ocorrências críticas ao abrir o app. Notificação proativa transforma o sistema de reativo para ativo — essencial para emergências e bloqueios.

### Opções avaliadas

| Opção | Custo | Alcance | Complexidade |
|-------|-------|---------|-------------|
| Web Push (service worker) | Zero | Somente browser aberto / PWA | Médio |
| WhatsApp via Twilio | ~R$ 0,10/msg | Qualquer celular | Médio + custo |

**Decisão:** implementar Web Push primeiro (zero custo); avaliar WhatsApp como fase posterior.

### Ações
**Backend:**
- [ ] `POST /api/client/push/subscribe` — salvar `PushSubscription` do browser (endpoint + keys) em nova tabela `push_subscriptions`
- [ ] `services/push_service.py`: `enviar_push(client_id, titulo, corpo)` usando biblioteca `pywebpush`
- [ ] Trigger: no sync_5min e no batch, ao criar ocorrência `critico` → chamar `enviar_push`
- [ ] `DELETE /api/client/push/unsubscribe` — cancelar inscrição

**Frontend (`chat.html`):**
- [ ] Ao fazer login: solicitar permissão de notificação (`Notification.requestPermission()`)
- [ ] Se permitido: registrar service worker + enviar `PushSubscription` ao backend
- [ ] `sw.js`: service worker que exibe notificação com título + link para eventos

### Validação
- Criar ocorrência crítica manualmente → notificação aparece no browser em < 30s
- Negar permissão → app funciona normalmente sem push

---

## Log de execução

| Data | Etapa | Ação | Resultado |
|------|-------|------|-----------|
| 2026-06-02 | — | Documento criado | — |
| 2026-06-02 | 1 | Dependências instaladas + estrutura criada | ✅ imports OK, uvicorn sobe, /health 200 |
| 2026-06-02 | 2 | Migration + admin padrão criado | ✅ 7 tabelas + alembic_version, admin id=1 |
| 2026-06-02 | 3 | JWT auth implementado | ✅ login OK, 401 senha errada, rota futura será 401 sem token |
| 2026-06-02 | 4 | Rotas admin implementadas | ✅ CRUD clientes, consumo, 403 sem token, Moto Help criada id=2 |
| 2026-06-02 | 6 | Chat DeepSeek endpoint | ✅ 402 sem saldo (mensagem amigável), histórico 200, 403 sem token. Retrabalho: conflito de path → prefixo /api adicionado |
| 2026-06-02 | 7 | Frontend base (CSS+JS) | ✅ theme.css e app.js servidos 200 |
| 2026-06-02 | 8 | Login HTML | ✅ / retorna 200 text/html |
| 2026-06-02 | 9 | MoviChat chat HTML | ✅ /chat retorna 200 |
| 2026-06-02 | 10 | Painel admin HTML | ✅ /admin/, /admin/clientes, /admin/consumo retornam 200 |
| 2026-06-02 | 13 | Mobile UX/UI | ✅ media queries 768/480px, hamburger, table-wrap, modal bottom-sheet, font-size 16px inputs |
| 2026-06-02 | 14 | Usuários admin | ✅ tabela admin_users, CRUD, login multi-admin, proteção último ativo |
| 2026-06-02 | 15 | Logs WESO | ✅ tabela weso_error_logs, registro automático no sync, API filtros, resolver |
| 2026-06-02 | 16 | Consulta ao vivo | ✅ tabela fleet_live_query, cooldown 1h, chip ao_vivo/dados_de no chat |
| 2026-06-02 | — | Grids admin: filtros, sort, export, veículos | ✅ busca, order, xlsx+pdf em clientes/consumo/logs, drawer de veículos com apelidos. Retrabalho: MergedCell xlsx + conflito rota /export→/exportar/ |
| 2026-06-02 | — | Arquitetura consolidada + etapas 17-23 documentadas | ✅ fluxo de dados, regras WESO, base offline, ações rápidas, cadastro completo, criptografia, importação, histograma, modais read-only |
| 2026-06-02 | 17 | Ações rápidas sem IA | ✅ 6 endpoints /api/client/acoes/* todos 200, grid no chat.html |
| 2026-06-02 | 18 | Cadastro completo | ✅ 7 campos novos + migration, modal com CNPJ mask, contato |
| 2026-06-02 | 19 | Criptografia Fernet | ✅ ENCRYPTION_KEY no .env, encrypt/decrypt funcionando, fallback plaintext |
| 2026-06-02 | 20 | Importação xlsx | ✅ template 200/5.3KB, /importar 422 sem arquivo (correto), modal upload |
| 2026-06-02 | 21 | Auto-registro veículos | ✅ ultima_vez_visto adicionado, log novo_veiculo, eqp_id atualizado |
| 2026-06-02 | 22 | Histograma | ✅ placa inválida retorna {disponivel:false}, 403 sem auth, render CSS puro |
| 2026-06-02 | 23 | Modais read-only | ✅ /api/admin/veiculos/{id}/posicoes 200, 401 sem auth, botão 🔍 no drawer |
| 2026-06-02 | 5 | Integração WESO + scheduler | ✅ scheduler ativo, validar-key retorna erro WESO, sync sem key protegido. Retrabalho: weso_client.py criado como dir por scp múltiplo — corrigido |
| 2026-06-03 | 11 | Chaves WESO cadastradas + sync real | ✅ XOMV 110 veículos, MotoHelp 59 veículos (59 únicos; 17 entradas WESO com sufixo "(RD)" são duplicatas). Keys Fernet-criptografadas. Bug fix: extrair_placa corrigida para formato "PLACA (SUFIXO)". httpx timeout 20s→45s. fleet_context_cache gerado para ambos. |
| 2026-06-03 | — | Bug: decrypt_key ausente no batch histórico | ✅ `batch_historico_ontem` chamava WESO com key cifrada. Corrigido: decrypt_key aplicado antes de chamar WESO. |
| 2026-06-03 | — | Scheduler atualizado | ✅ batch movido 00:30→00:00; batch parcial adicionado 12:00; sync mantido 5min. |
| 2026-06-03 | — | Endpoint manual de batch | ✅ POST /api/admin/batch/historico?data_str=YYYY-MM-DD — batch disparado para 2026-06-02, 4189+ posições salvas. |
| 2026-06-03 | — | Senhas clientes padronizadas | ✅ xomv→xomv.020626, motohelp→motohelp.020626. Padrão: login.(DDMMYY da criação). |
| 2026-06-03 | — | Bug /api/api/ duplo nos painéis admin | ✅ 18 linhas corrigidas em clientes.html, consumo.html, logs.html, usuarios.html. Causa: api() já adiciona /api mas paths passados incluíam /api/. |
| 2026-06-03 | 25 | Veículos RD (is_redundant) | ✅ Migration aplicada. is_redundante() detecta sufixo (RD). Sync ignora entradas RD no loop principal (sem confusão de status). Filtro is_redundant=false em todos os endpoints de listagem. |
| 2026-06-03 | 27-pre | Migration tempo_ocioso_min + tempo_desligado_min | ✅ Colunas adicionadas. _calcular_summary atualizado: 3 estados (movimento/ocioso/desligado). Summaries recalculados: 10 com dados reais (ocioso=6567min, deslig=2184min, mov=1764min). |
| 2026-06-03 | 28 | Motoristas auto-registro | ✅ Tabela motoristas criada. Upsert no sync quando campo mot presente. GET /api/client/acoes/motoristas funcional. Aguardando batch completar para popular com dados reais. |
| 2026-06-03 | — | Batch otimizado | ✅ Se posições existem para data: recalcula summary localmente sem chamar WESO. Elimina ~3h de rate limit em re-execuções. |
| 2026-06-03 | — | Verificação sistema | ✅ 37 rotas 200 OK · scheduler=true · nginx 200 · 0 erros pendentes · migrations head=b2c3d4e5f6a7 · 9910 posições · 14 summaries · 169 veículos com status atual |
| 2026-06-03 | — | Correções UX admin + chat | ✅ sessionStorage (logoff ao fechar) · Cache-Control no-store nas páginas HTML · /api/admin/stats (empresas/veículos/posições/usuários) · index.html redesenhado com analytics e sidebar mobile · logs.html: botão resolver→modal "Ver detalhes" · chat: botão "🏠 Início" visível · chips de ação após resultados (Minhas placas → opções relacionadas) · motorista incluso em em-movimento/ultima-posicao |
| 2026-06-03 | 26 | Chat UX redesign | ✅ Tela inicial 2 botões (Conversar/Relatórios). Árvore 4 níveis (tipo→período→escopo→saída). Botões Voltar/Menu. Timeout 10min. Validação frontend+backend (XSS, SQL, max 500). Interceptor keywords→relatório direto. Export xlsx/pdf via query token. |
| 2026-06-03 | 27 | Relatórios de gestão (5 endpoints) | ✅ ociosidade, ranking-km, excesso-vel, sem-uso, resumo-frota. Export xlsx+pdf. Fix: slash em nome de aba xlsx. Dados reais XOMV: 323km, 128h ocioso, 3 veículos com excesso. |
| 2026-06-03 | 24 | Usuários por empresa (client_users) | ✅ Migration + owners migrados (xomv, motohelp). Login via client_users. JWT com user_id+client_id. Limites: 3 self-service / 10 admin. Proteção único owner. Backward compat: get_current_client retorna Client. Cadastro MotoHelp completado (CNPJ, razão social, contato). |
| 2026-06-03 | 28 | Motoristas — validação final | ✅ Infraestrutura completa (tabela, upsert, endpoint). WESO não retorna `mot` para clientes atuais → 0 motoristas registrados é comportamento correto. Interceptors de IA híbrida prontos para quando houver dados reais. |
| 2026-06-03 | — | Bug fix: log vazios no sync_5min | ✅ `str(e)` retornava vazio para alguns tipos de exceção. Corrigido para `f"{type(e).__name__}: {e}"`. 92 erros obsoletos (reinicios) marcados como resolvidos. Erros pendentes: 0. |
| 2026-06-03 | — | Login error messages | ✅ Mensagens específicas: "Usuário não encontrado" / "Senha incorreta" / "Usuário desativado" / "Empresa inativa". Antes: genérico "Login ou senha incorretos". |
| 2026-06-03 | — | Fix acesso xomv_op1 | ✅ Senha de xomv_op1 estava desconhecida. Redefinida para padrão `login.DDMMYY`. Relatórios confirmados: HTTP 200 para todos os endpoints. |
| 2026-06-03 | — | Drawer usuários no admin/clientes | ✅ Drawer agora tem 2 abas: "Veículos" (existente) e "Usuários" (novo). Lista client_users por empresa com badge owner. Criar/editar/desativar inline. Respeita limite 10/empresa. |
| 2026-06-03 | — | motId RFID/iButton — Migration c1d2e3f4a5b6 | ✅ `mot_id INT` em `vehicle_current_status` e `positions`. `id_externo INT` em `motoristas`. Sync atualizado: upsert por motId quando `mot` (nome) é nulo. 12 motoristas auto-criados como "ID XXXXX". Admin pode renomear via PUT /api/admin/motoristas/{id}. |
| 2026-06-03 | 29 | Deploy e segurança final | ✅ autostart=true · SSH PasswordAuth=no / PermitRoot=prohibit-password · kernel 6.8.0-124 · 0 pacotes pendentes · backup .env cron 03:00 · reboot OK · app recovery automático · erros ReadTimeout resolvidos. |
| 2026-06-03 | 30 | Ocorrências (eventos WESO) | ✅ Migration d4e5f6a7b8c9. Tabela ocorrencias (14 colunas). 8 tipos mapeados: conducao_agressiva (acc/frenagem/curva/mov_improprio), emergencia, motorista (RFID login/logout), bloqueio, deep_sleep. 287 ocorrências retroativas populadas (2 crítico, 33 aviso, 252 info). Detecção contínua no batch e 5min sync. Admin: /admin/ocorrencias (stats + filtros + resolver). Client: widget na tela inicial + ação rápida "Ocorrências". |
| 2026-06-03 | — | Verificação sistema + docs | ✅ Sistema 100% operacional: 58 rotas, sync 5min ativo (último há ~2min), 0 erros pendentes. WESO_API.md criado: mapeamento completo de campos UltimaPosicao + ConsultaVeiculo, eventos observados em produção, campos não usados (cercas, idCartao em positions). UX/UI backlog 14 itens documentado no PROJETO.md. Etapas 31-35 planejadas. |
| 2026-06-03 | — | Audit + fix painel admin | ✅ 8 bugs corrigidos: (1) gestão de usuários completamente quebrada em clientes.html — 5 chamadas api() com URL vazia e 2 template literals vazias causadas por heredoc bash que consumiu ${...}; (2) badgeOcorr declarado mas nunca carregado em consumo/usuarios/logs; (3) /admin/ocorrencias ausente no sidebar de index/clientes/logs; (4) link Dashboard /admin/ ausente em todos os sidebars exceto index; (5) initTheme() ausente em 4 páginas; (6) toggleSidebarGlobal ausente em ocorrencias (hamburger mobile quebrado); (7) 3 nomes diferentes para badges → padronizados em badgeErros + badgeOcorr; (8) _old_toggleSidebar dead code em 4 arquivos. Script audit.py criado para detecção futura. |
| 2026-06-03 | — | Fix crítico: nginx rate limit + logout + renomear Ocorrências→Eventos | ✅ Causa raiz dos "dados não carregam + desloga": nginx rate limit 30r/m burst=10 era insuficiente para admin (3-5 calls/página) e chat (5 calls no load). Fix: 2 zones separadas — ia_pages 60r/m burst=20, ia_api 300r/m burst=60. app.js: retry automático em 429/503 com backoff (1.5s/3s/4.5s) + toast "Muitas requisições". Nova rota /api/admin/badges agrega 2 calls em 1. Stats retorna erros_weso + eventos_criticos. "Ocorrências de frota" renomeado para "Eventos de Frota" no cliente e sidebar admin. /client/eventos/* (aliases). /admin/eventos rota adicionada. 20 calls rápidos via nginx: 20/20 OK. |
| 2026-06-03 | — | AUDIT COMPLETO frontend — 20 problemas mapeados, NÃO executados (aguarda aprovação) | 🔄 Ver tabela de inconformidades abaixo. Causa raiz sistêmica: patches via heredoc bash corrompem template literals JS. |
| 2026-06-08 | 36 | LLM Gateway dual-provider (Groq + DeepSeek) | ✅ services/llm/ criado: params.py · gateway.py · providers/{base,deepseek,groq}.py. RoutingStrategy: single/fallback/shadow/smart. config.py: LLM_PROVIDER · LLM_STRATEGY · GROQ_API_KEY · DEEPSEEK_API_KEY (opcional). deepseek_client.py virou shim backward-compat. routers/chat.py usa get_gateway(). App reiniciado e validado (200 OK). Aguarda GROQ_API_KEY para ativar MVP. |
| 2026-06-08 | — | Correção grupos A+B+C+D (bugs frontend) | ✅ Todos corrigidos via workflow local→scp. A1: mostrarNivel3 reescrita. A2: await removido de renderRelatorio, eventos-criticos movido para acaoRapida async. A3: verOcorrencias e carregarOcorrencias com rota correta. B2/B4: null guards. C1: emoji 🌙 restaurado. C2: botão Motoristas no lugar do duplicado. D1: funções duplicadas removidas. D3: setVh removida. D4: /client/eventos. Extra: } órfão removido (impedia carregar() de rodar); editarUser onclick passa u.id; suporte a motoristas adicionado em ACAO_LABEL e renderTabelaAcao. |
| 2026-06-08 | 11/36 | Chat IA com Groq ativado | ✅ GROQ_API_KEY configurada. Modelo llama-3.2-1b-preview descontinuado → migrado para llama-3.1-8b-instant. Chat respondendo: XOMV "7 veículos em movimento", MotoHelp "59 veículos". Isolamento multi-tenant confirmado. |
| 2026-06-08 | — | Fix A+B: motoristas no contexto LLM | ✅ context_builder: seção `motoristas` {total_cadastrados, ativos_agora} adicionada. gateway: bloco MOTORISTAS ATIVOS no system prompt antes de VEÍCULOS. Antes: todas as perguntas sobre motoristas falhavam. Depois: "Quantos cadastrados?" → "62", "Onde está ID 47605?" → veículo correto. |
| 2026-06-08 | — | Fix C: bug placa=placa em sync_service.py | ✅ NameError em _sync_historico_cliente: `placa=placa` → `placa=veiculo.placa`. Bug causava falha silenciosa em 100% dos veículos no batch histórico. Resultado: 0 posições coletadas desde 03/06. Batches de 06 e 07/06 disparados com fix aplicado. |
| 2026-06-08 | 38 | Dashboard KPI | ✅ 3 cards na telaInicial: KM hoje (resumo-frota), Parados +1h (acoes/parados), Ocorrências críticas (eventos/resumo). Skeleton loading durante fetch. Cor amarela em parados>0, vermelha em críticos>0. Card críticos clicável → irParaChat+acaoRapida('eventos-criticos'). Fix: verOcorrencias também corrigida para chamar irParaChat() antes de acaoRapida (estava adicionando a chatBody oculto). 3 endpoints em Promise.allSettled — falha parcial não quebra o dashboard. |
| 2026-06-08 | 37 | Quick wins UX | ✅ 37.1: spinner animado no botão de login (CSS @keyframes spin-btn + btn.innerHTML). 37.2: datalist de placas no histograma (prompt() substituído por bubble inline com input+datalist; _placasCache carregado em carregarStatusFrota) + datalist no placaInput dos relatórios (mostrarNivel3). 37.3: dot pulsante @keyframes pulse-dot em .frota-chip.mov .dot. |
| 2026-06-08 | F0 | Verificação Fase 0 — dados e motoristas | ✅ Motoristas: 66 (todos com id_externo, vistos hoje). positions.mot_id: ✅ já existe (migration c1d2e3f4a5b6). Batch 04-05/06: 0 posições — WESO provavelmente não tem dados tão antigos (retention window ~3 dias). Batch 06-07/06: 244 posições XOMV, 0 MotoHelp. MotoHelp nunca teve batch — problema pré-existente: ConsultaVeiculo não retorna histórico para essa key. 463 ReadTimeouts no sync_5min desde 06/06 (instabilidade WESO) — não bloqueia chat, apenas status ao vivo. |
| 2026-06-08 | — | Error handling LLM robusto em routers/chat.py | ✅ Handlers específicos adicionados: 429 rate_limit → HTTP 429 com mensagem amigável; 413/context_length/too long → HTTP 400 "pergunta muito longa"; erro genérico → HTTP 503 sem vazar mensagem interna (logger.error loga detalhe internamente). Antes: f"Erro no serviço de IA: {msg}" expunha detalhes do Groq ao frontend. Nota: quando DeepSeek tiver saldo, ativar strategy=fallback no .env — gateway._run_fallback já está implementado e tentará DeepSeek automaticamente quando Groq/Llama falhar. |
| 2026-07-13 | — | Auditoria + padronização visual do admin; remoção de Ocorrências/Eventos do admin; remoção do tema escuro | ✅ Front do admin (index/clientes/consumo/logs/usuarios) passou a carregar Inter + Bootstrap Icons 1.11.3 e trocou emoji Unicode por ícones, igualando ao painel.html. `/admin/ocorrencias` e `/admin/eventos` removidas (rotas em main.py, endpoints admin em routers/ocorrencias.py, `eventos_criticos` em /admin/stats e /admin/badges, ocorrencias.html deletado) — funcionalidade era duplicada do `/client/eventos` do painel e não servia pra monitorar conexão de API (isso já é coberto por /admin/subs/status + status DEGRADADO). `ocorrencia_service.py`, model `Ocorrencia` e rotas `/client/eventos/*` preservados intactos. Tema escuro removido de todo o sistema (admin, login.html, chat.html) — `toggleTheme()`/`initTheme()` e bloco `[data-theme="dark"]` deletados de app.js/theme.css; front inteiro fixo em tema claro, igual já era o padrão do painel.html. Também adicionado `client_users.ultimo_login` (gravado no login, exibido no drawer de usuários do admin). |
| 2026-07-13 | — | Auditoria e remoção da rota /chat + chat.html (interface legada pré-painel.html) | ✅ Investigação confirmou que `chat.html` (interface original do cliente, Etapa 26) estava morta desde algum momento não documentado: linha de redirecionamento incondicional pra `/painel` logo após o guard de auth, sem nenhum link interno apontando pra `/chat` em lugar nenhum do sistema (nem `login.html`, que já manda cliente direto pra `/painel`). Confirmado que `painel.html` tem reimplementação completa e equivalente na aba "MoviChat IA" (`chatEnviar()`/`chatAcao()` praticamente idênticas ao `enviarMensagem()`/`acaoRapida()` do chat.html, incluindo o caso especial de eventos-críticos), mais abas dedicadas (Veículos/Relatórios/Eventos/Motoristas) cobrindo o resto — nenhuma funcionalidade exclusiva do chat.html ficou órfã. Todas as chamadas de API do chat.html (`/api/chat/mensagem`, `/client/eventos`, `/client/acoes/*`, `/client/relatorios/*`, `/client/histograma`) continuam ativas via painel.html, sem mudança nenhuma no backend. Removido: rota `GET /chat` em main.py + arquivo `frontend/chat.html` (~62KB). MOVICHAT.md corrigido — o diagrama de arquitetura descrevia `/chat` como rota principal ("◄── CHAT IA"), contradizendo a própria tabela de seções do painel mais abaixo no mesmo doc; também corrigido `/login` → `/` (rota real da tela de login, doc estava errada). |

> Atualizar esta tabela a cada ciclo de validação.

---

---

# PROPOSTAS DE MELHORIA

> **⚠️ Tudo abaixo desta linha é proposta — nenhum item foi aprovado para execução.**
> Os itens acima (Etapas 1–38, Log de execução, Status) refletem o estado real do sistema em produção.
> Propostas exigem aprovação explícita antes de serem implementadas.

---

## PROP-01 — Arquitetura dual-LLM com índice estruturado

### Problema atual
Cada pergunta do usuário envia ~5.000 tokens de contexto (toda a frota narrativa). Com Groq free tier (131K TPM, 500K TPD), isso limita a ~100 respostas/dia. Além disso, o LLM lê texto não estruturado, o que reduz a precisão em consultas objetivas.

### Solução proposta
Dois pools Groq independentes (duas contas/chaves) com papéis distintos:

```
KEY-A (LLM-PROCESSADOR)                    KEY-B (LLM-CONSULTA)
llama-3.2-1b — background                  llama-3.1-8b-instant — por query

sync_service.py (a cada 5min)              routers/chat.py (por pergunta)
  ↓                                          ↓
  recebe JSON bruto do sync               intent_classifier (regex, 0 tokens)
  → extrai índice compacto                  ↓
  → detecta alertas                        query direta ao índice?
  → calcula delta                            ↓ não → LLM-CONSULTA
  → grava fleet_context_cache               → contexto mínimo do índice
                                             → resposta < 2.000 tokens
```

### Formato do índice compacto (por veículo)
```
placa → {s, v, e, m, b, u, p, ko, vmax, ex}
s = status (M/PL/PD)    v = velocidade km/h
e = endereco_resumido   m = motorista
b = bateria V           u = atualizado_em
p = parado_ha_min       ko = coords "lat,lng"
vmax = max_vel_hoje     ex = excessos_hoje
```

### Novos componentes necessários
| Componente | Tipo | Responsabilidade |
|-----------|------|-----------------|
| `services/llm/processor.py` | Novo | LLM-PROCESSADOR: gera índice + alertas + delta a cada sync |
| `services/llm/intent_classifier.py` | Novo | Classifica pergunta → intent (regex, 0 tokens) |
| `fleet_context_cache.indice_json` | Coluna nova | Índice compacto JSONB por veículo |
| `fleet_context_cache.alertas_json` | Coluna nova | Alertas ativos JSONB |
| `fleet_context_cache.resumo_delta` | Coluna nova | O que mudou desde o sync anterior |
| `fleet_context_cache.processado_em` | Coluna nova | Timestamp do último processamento |

### Variáveis de ambiente novas
```env
GROQ_PROCESSING_KEY=gsk_...       # KEY-A: conta Groq separada (free tier)
LLM_PROCESSING_MODEL=llama-3.2-1b-preview
LLM_PROCESSING_MAX_TOKENS=512
INDEX_DELTA_ONLY=true
```

### Economia projetada de tokens
| Cenário | Tokens/request | Requests/dia (TPD 500K) |
|---------|---------------|------------------------|
| Hoje (contexto narrativo) | ~5.000 | ~100 |
| Com índice (query geral) | ~1.500–2.200 | ~230–330 |
| Com índice (placa específica) | ~600–900 | ~555–830 |

### Pré-requisito único
Segunda conta Groq (gratuita) em console.groq.com para obter a GROQ_PROCESSING_KEY.

### Esforço estimado
| Fase | Escopo | Sessões |
|------|--------|---------|
| 1 | Migration novas colunas + config.py | 1 |
| 2 | `processor.py` + integração no sync | 2 |
| 3 | `intent_classifier.py` + interceptor no chat | 1 |
| 4 | Refatorar gateway para KEY-B + novo system prompt | 1 |

---

## PROP-02 — Classificador de intenção local (zero tokens)

Antes de qualquer chamada LLM, um classificador simples (regex + keywords) identifica a intenção da pergunta e retorna a resposta direto do banco ou do índice, sem gastar tokens.

### Categorias sugeridas
| Intent | Keywords | Ação |
|--------|----------|------|
| `placa_especifica` | placa explícita (regex `[A-Z]{3}[\-\s]?\d`) | busca no índice só aquela placa |
| `status_geral` | "quantos", "frota", "total", "resumo" | usa bloco de resumo pré-computado |
| `motorista` | nome de motorista no índice | filtra por `m=nome` |
| `historico` | "ontem", "semana", "rodou", "km" | encaminha ao DeepSeek (mais capacidade) |
| `alerta` | "parado há", "bateria", "ocorrência" | retorna alertas_json diretamente |

---

## PROP-03 — Limpeza automática de ocorrências antigas

Com 33.620 ocorrências abertas no banco (detecção retroativa desde 03/06), a tabela crescerá indefinidamente. Proposta:

- Auto-marcar como `visto=true` ocorrências `info` com mais de 7 dias
- Auto-marcar como `resolvido=true` ocorrências `aviso` com mais de 30 dias sem edição
- Manter `critico` aberto até resolução manual
- Job diário via APScheduler (03:30) — não exige nova dependência

---

## PROP-04 — UX/UI: sugestões novas para o backlog

> Continuação do backlog UX-01 a UX-14 já documentado acima.

**UX-15 · Busca global por placa no header**
Campo de busca rápida no topo do chat que, ao digitar 3+ letras de placa, abre automaticamente o histograma daquela placa ou direciona para ação rápida. Elimina a necessidade de navegar pela árvore de relatórios para consultas pontuais.

**UX-16 · PWA completo — instalação no homescreen**
Adicionar `manifest.json` + `sw.js` (service worker básico, sem push por enquanto) para que o MoviChat apareça como app instalável em Android/iOS. Aumento significativo de retenção de usuários mobile. Custo: apenas arquivos estáticos, zero backend.

**UX-17 · Indicador de saúde do LLM na tela inicial**
Chip discreto no rodapé da tela do chat informando: "IA ativa · Groq" ou "IA indisponível — usando consultas diretas". Permite ao cliente entender quando respostas de IA não estão disponíveis e usar as ações rápidas.

**UX-18 · Widget "Frota em alerta" na tela inicial**
Abaixo dos KPI cards, exibir lista enxuta (máx. 3 itens) das placas com bateria baixa ou sem comunicação há mais de 1h. Dados disponíveis via endpoints existentes. Clique no item leva diretamente ao histograma da placa.

**UX-19 · Tela de onboarding para novo acesso**
Na primeira vez que um usuário loga, exibir um overlay com 3 slides rápidos: "O que é o MoviChat", "Como perguntar sobre sua frota", "Como usar os relatórios". Controlado por `localStorage`, aparece só uma vez. Custo: apenas HTML/CSS/JS, zero backend.

**UX-20 · Feedback visual de ação bem-sucedida nos KPI cards**
Quando o usuário clica em um KPI card e a ação rápida carrega, destacar o card clicado com borda colorida por 2s para confirmar a ação. Melhora percepção de resposta do sistema em mobile com toque.

**UX-21 · Modo silencioso para relatórios recorrentes**
Permitir ao usuário "fixar" um relatório na tela inicial (ex: "Resumo diário às 08h"). O sistema exibe o resultado automaticamente ao abrir sem que o usuário precise navegar pela árvore. Dados pré-carregados no load da página.

---

## PROP-05 — Correções técnicas pendentes

**TEC-01 · Resolver acúmulo de erros WESO**
1.108 erros pendentes no banco (maioria ReadTimeouts do batch). Proposta: job semanal de auto-resolução para erros com mais de 7 dias e tipo `sync_5min` (instabilidade transitória da WESO, não requer ação).

**TEC-02 · Ajuste de timeout no batch histórico**
ReadTimeouts persistem para MotoHelp. Aumentar `httpx_timeout` de 45s para 90s especificamente no batch noturno (sync_5min manter em 45s para não bloquear o ciclo).

**TEC-03 · Monitoramento de tokens por cliente**
Adicionar coluna `tokens_total` em `clients` (incrementada a cada chat_session). Exibir no admin/consumo como indicador de uso do LLM por empresa. Peça relacionada já feita em 2026-07-15: `chat_sessions.funcao_usada` grava qual ferramenta do catálogo respondeu cada mensagem — falta ainda o agregado por cliente e a tela em `admin/consumo.html`.

**TEC-04 · Alembic head desatualizado no README**
Item recorrente — cada rodada de migrations volta a ficar desatualizado aqui. Head real em 2026-07-15: `e5f6a7b8c9d0` (`funcao_usada` em chat_sessions). Conferir sempre com `alembic current` na VPS antes de confiar num head citado em doc, este item já foi "resolvido" 2x antes e voltou a ficar velho.

---

## ETAPA 31 — Cercas virtuais — atualização 2026-07-14 (schema aplicado)

**Status:** 🔄 em progresso — schema backend criado e validado. Detecção, endpoints, catálogo do chat e frontend ainda pendentes.

**Decisão de arquitetura (revisão do plano original):** o plano original assumia detecção só via campo `cercas` da resposta WESO `ConsultaVeiculo` (sem cálculo próprio). Decisão nova: cerca é criada e gerenciada **dentro do MoviChat** (cliente desenha/aplica na própria placa), com PostGIS calculando entrada/saída — não depende do campo da WESO. Campo `cercas` da WESO pode ser aproveitado como sinal complementar no futuro, não como mecanismo principal. Aviso a exibir na criação: *"Esta cerca é exclusiva do MoviChat — aplica-se apenas aqui, não é enviada nem replicada para o portal da WESO. Cercas configuradas diretamente na WESO, quando detectadas, aparecem automaticamente aqui."*

**Feito:**
- PostGIS 3.4 instalado (`postgresql-16-postgis-3`) e extensão criada no banco `ia_agente_movichat`
- `GeoAlchemy2==0.20.0` instalado no venv + `requirements.txt`
- `models/cerca.py`: `Cerca` (client_id, nome, tipo circulo/poligono, geom Geometry(SRID 4326), raio_m), `CercaVeiculo` (N:N cerca↔vehicle), `CercaEvento` (cerca_id, vehicle_id, tipo entrada/saida, lat/lon, criado_em)
- Migration `3111497fc386` aplicada — 3 tabelas + índices (inclui GIST em `geom`, autocriado pelo GeoAlchemy2)
- **Cuidado registrado:** o autogenerate do Alembic detectou e tentou incluir DROP de `spatial_ref_sys` (tabela de sistema do PostGIS!), `clients.senha_hash` e `idx_positions_endereco_trgm` — drift acumulado não relacionado a esta etapa. Removido manualmente da migration antes de aplicar. Migration final só cria as 3 tabelas novas, nada mais.

**Pendente (próximas etapas):**
- Motor de detecção no `sync_5min` (ST_Contains p/ polígono, ST_DWithin p/ círculo) gravando em `cerca_eventos`
- `GET/POST /api/client/cercas` (criar/listar) + `GET /api/admin/clientes/{id}/cercas`
- 4 tools novas no catálogo do chat (`cercas_veiculo`, `eventos_cerca_periodo`, `veiculos_violaram_cerca`, `veiculo_dentro_cerca_agora`) — cobre perguntas tipo "cercas da placa X e Y na data tal", "veículos que violaram cercas"
- Frontend: aba "Cercas Virtuais" tanto no painel do cliente quanto no admin/Matriz, form de desenho (Leaflet draw plugin) — **não testado visualmente, precisa de sessão com browser**
- Moto Help (client_id=2) proposto como cliente-piloto pra validação (frota menor que XOMV, mais fácil de auditar manualmente)

---

## ETAPA 31 — Cercas virtuais — atualização 2026-07-14 (fase 2: criação por endereço)

**Status:** 🔄 endpoint de criação pronto e testado. Detecção diária e catálogo do chat ainda pendentes. Mapa é pendência formal pra semana de 20/07 (botão "Marcar no Mapa" deve existir desabilitado no modal desde já).

**Feito:**
- `services/geocoding.py` — geocodificação em camada: CEP via BrasilAPI (mais preciso, sem custo) → fallback texto livre via Nominatim/OpenStreetMap (gratuito, sem chave). Testado ao vivo: os dois caminhos resolveram corretamente "Avenida Paulista 1000" pra `(-23.5648865, -46.651918)`.
- `routers/client_cercas.py` — `POST/GET/PATCH /api/client/cercas`. Criação só por endereço+raio (5-500m) nesta fase — `tipo='poligono'` recusado com 400 explicando que aguarda mapa. Testado: rotas registradas, geocodificação funcionando.
- Motor de detecção: **decisão confirmada — roda na diária**, não a cada 5 min. Ainda não implementado.
- Catálogo do chat (4 tools combinadas) — ainda não implementado.

**Pendência de UX a registrar:** modal de criação deve ter régua de raio (5m–500m) + botão "Marcar no Mapa" visível mas desabilitado até 20/07.

---

## Preferências de notificação + "esqueci minha senha" — implementado 2026-07-14

**Status:** 🟡 backend completo e testado, aguarda MAILER configurado (`informativo@movisat.com.br`) pra teste de ponta a ponta com envio real.

**Feito:**
- Tabela `notification_preferences` (client_user_id, canal, tipo_evento, habilitado) — canais `push`/`whatsapp`/`email`, tipos `alertas_rastreador`/`eventos_cerca`/`relatorio_mensal` (extensível sem migration nova)
- `client_users.deve_trocar_senha` (bool, default false)
- `GET/PUT /api/client/notificacoes/minha` — painel logado
- `GET/PUT /api/client/notificacoes/via-link?token=X` — acesso via link do rodapé do e-mail, token JWT de 7 dias com escopo próprio (`tipo: notif_prefs`), sem exigir login
- `POST /api/auth/esqueci-senha` — gera senha provisória (mesmo formato do onboarding, `PrimeiraPalavra.DDMMYY`), marca `deve_trocar_senha=true`, envia via `senha_temporaria.html` (template já existente). Resposta sempre genérica (não revela se o login existe — evita enumeração de usuários). Testado com login inexistente, resposta correta.
- `TokenResponse` do login agora inclui `deve_trocar_senha` — frontend precisa checar esse campo e redirecionar pra tela de troca obrigatória (frontend ainda não fez essa parte)

**Cuidado registrado (2ª vez neste projeto):** autogenerate do Alembic detectou de novo o mesmo drift pré-existente não relacionado (spatial_ref_sys, senha_hash, etc. — ver nota igual na migration anterior). Removido manualmente de novo. **Achado novo:** o autogenerate também esqueceu `server_default` na coluna `deve_trocar_senha` (NOT NULL sem default quebraria em tabela com dados existentes) — corrigido manualmente antes de aplicar.

**Pendente:**
- Frontend: aba "Notificações" em Minha Conta, tela de troca obrigatória de senha, link "esqueci minha senha" no login — nada disso foi tocado, é só backend
- Depende do MAILER (`informativo@movisat.com.br`) pra teste real de envio

---

## Auditoria de custo LLM (plano 3) — implementado 2026-07-14

**Status:** ✅ implementado, testado, em produção.

1. **Log de cache-hit do DeepSeek** (`services/llm/providers/deepseek.py` + `services/query_router.py` L2a) — antes invisível, agora loga `hit`/`miss`/`total` de `prompt_cache_hit_tokens` sempre que a API retornar esse campo. Sem isso não dava pra saber se o cache automático da DeepSeek estava sendo aproveitado.
2. **Recorte de contexto por placa citada** (`services/llm/gateway.py`, `_montar_system_prompt`) — quando a pergunta cita placa(s) específica(s) (regex, mesmo padrão já usado em `query_router.py`), o bloco VEÍCULOS do prompt L2b passa a listar só as placas citadas em vez da frota inteira. Testado: pergunta sem placa mantém frota completa; pergunta citando 2 placas específicas corta as demais, sem perder as citadas. Reduz tokens (e custo DeepSeek) em perguntas comparativas/analíticas que ainda assim citam veículo(s) específico(s).

---

## ETAPA 31 — Cercas virtuais — atualização 2026-07-14 (fase 3: detecção + catálogo do chat)

**Status:** 🔄 backend completo (schema + criação + detecção + chat). Falta só frontend (modal com régua+botão mapa desabilitado, aba Notificações) e o mapa em si (pendência formal 20/07).

**Feito:**
- `services/cerca_service.py` — `verificar_cercas_diario()`, registrado no scheduler às 05:30 BRT (`cercas_diario`). Compara posição atual de cada veículo vinculado contra o círculo da cerca via `ST_DWithin` (geography, cálculo métrico real). Estado anterior inferido do último `cerca_eventos` — só grava evento novo quando o estado muda. Testado: execução real contra produção, 0 pares (nenhuma cerca cadastrada ainda), sem erro.
- 4 tools novas no catálogo do chat (`query_catalog.py` + `query_executor.py`, todas layer 1): `cercas_veiculo`, `eventos_cerca_periodo`, `veiculos_violaram_cerca`, `veiculo_dentro_cerca_agora`. Testadas individualmente contra produção (client_id de teste, sem dados — todas retornaram estrutura correta vazia, sem erro). Catálogo total: 36 → 40 tools.

**Pendente:** modal de criação (frontend), aba "Notificações"/preferências (frontend), mapa (20/07).

---

## AUDITORIA CRÍTICA — Fuso horário (2026-07-14)

**Motivo:** usuário reportou "último login" errado no admin, pediu auditoria definitiva de todo o projeto por medo de dados errados alimentando o chat.

**Causa raiz confirmada empiricamente:**
- Postgres desta VPS roda com `timezone = America/Sao_Paulo` (confirmado via `SHOW timezone` e comparando `NOW()` com o relógio real do servidor — bateram exatos)
- SO da VPS também está em `America/Sao_Paulo` (`timedatectl` confirmado)
- Logo: `func.now()` (Postgres) e `datetime.now()` (Python nesta VPS) **ambos retornam BRT** — mas `datetime.utcnow()` retorna UTC, **3h à frente**

**Bug real, cadeia completa rastreada (ultimo_login):**
1. `routers/auth.py` gravava `datetime.utcnow()` — UTC, sem tzinfo anexado
2. Serialização `.isoformat()` não inclui sufixo de timezone (datetime "naive")
3. Frontend (`clientes.html`): `new Date(string_sem_tz)` — JS interpreta string ISO sem timezone como **hora local do navegador**, não UTC
4. Resultado: valor UTC (3h à frente) é exibido como se já fosse BRT → aparece 3h adiantado

**Corrigido (`datetime.utcnow()` → `datetime.now()`):**
- `routers/auth.py`: `ultimo_login` (o bug relatado) + geração de senha provisória (risco menor, só na virada de dia)
- `services/cerca_service.py`: `criado_em` de `cerca_eventos` — bug que eu mesmo introduzi na sessão de hoje, corrigido antes de virar problema real
- `services/sync_service.py`: corte de retenção do `cleanup_dados_antigos` (comparava corte UTC contra colunas BRT — só afetava a margem de exclusão em ~3h, não a exibição)

**Mantido como `.utcnow()` de propósito (correto, não mexer):** `exp`/`iat` de tokens JWT (`auth.py`, `client_notificacoes.py`) — convenção RFC de JWT é sempre UTC/epoch, a lib `jose` valida em UTC internamente. Trocar isso quebraria a validação de expiração.

**Doc desatualizada corrigida:** a "Armadilhas conhecidas" antiga dizia `chat_sessions.criado_em`/`weso_error_logs.criado_em` armazenados como UTC — **isso está incorreto no estado atual do sistema** (confirmado empiricamente como BRT, via `func.now()`). Não sabemos se a doc estava errada desde o início ou se o timezone do Postgres foi alterado depois — mas o comportamento real hoje é BRT em tudo que usa `func.now()`/`datetime.now()`.

**Dado que alimenta o CHAT não foi afetado:** `positions.coletado_em` vem direto do timestamp que a própria WESO retorna (parse de string, não gerado por `now()`/`utcnow()` nosso) — não sofre desse bug. `context_builder.py` usa `datetime.now()` consistentemente (correto). Ou seja, as respostas do chat sobre posição/status da frota não foram afetadas — o bug era isolado a campos administrativos (login, cerca_eventos, cleanup).

**Pendência residual:** o valor de `ultimo_login` já gravado errado (histórico) não foi corrigido retroativamente — se autocorrige no próximo login de cada usuário.

---

## ACHADO CRÍTICO — Tessile, logs de chat de hoje (2026-07-14)

**Motivo:** usuário pediu pra revisar os logs de chat da Tessile (client_id=8, ativada hoje) pra identificar queixas do teste do cliente.

**8 perguntas feitas hoje, padrão claro de falha em perguntas de localização/velocidade:**

| # | Pergunta | Resposta dada | Problema |
|---|---|---|---|
| 206 | "qual veículo esteve em Campinas essa semana?" | Lista os 10 veículos com status (em movimento/parado) — **não fala nada de Campinas** | Ferramenta errada selecionada (`deepseek-function`) |
| 207 | "Quantos veículos estão em Campinas, SP agora?" | "A frota possui 10 veículos cadastrados" | Ignora completamente "em Campinas", responde a pergunta errada |
| 208 | "Todos estão na cidade de Campinas?" | Lista de status genérico de novo | Mesmo padrão — não responde sobre localização |
| 209 | "Quais veículos ultrapassaram 120km hoje?" | Lista de status genérico de novo (nem tentou excesso de velocidade) | Mesmo padrão |
| 210 | "...estiveram em Americana, SP entre ontem e hoje" | "Nenhum veículo esteve" (`deepseek-groq`) | Aqui pelo menos tentou a ferramenta certa — resposta pode estar certa (sem dado) ou pode ser falha de match de endereço, não confirmado |
| 211 | "Em são paulo, SP teve?" | "não há dados de localização disponíveis" (`groq` puro, sem function calling) | **Afirmação falsa** — o sistema tem dados de posição (prova: outras respostas mostram status em tempo real) |
| 212 | "Algum veículo visita a mesma região que eu posso otimizar rota?" | "não há dados de localização..." (`groq`) | Mesmo problema |
| 213 | "Qual veículo tem maior custo com combustível?" | "Não há dados de custo com combustível" (`groq`) | Provavelmente correto — esse dado genuinamente não existe no sistema (não é o mesmo bug) |

**Diagnóstico:** o roteador (L0→L1→L2a→L2b) está falhando consistentemente em identificar que perguntas com nome de cidade ("em Campinas", "em Americana", "em São Paulo") deveriam acionar `busca_veiculos_por_endereco` (a ferramenta que já existe e já foi validada com XOMV em 02/07). Em vez disso, cai em ferramentas genéricas de status (206-209) ou no fallback L2b sem function-calling (211-213), que corretamente diz "não tenho dado" só que ali o dado *existe*, só não foi buscado.

**Prioridade alta pra amanhã** — isso é exatamente o tipo de "informação errada via chat" que o usuário já tinha sinalizado como crítico (mesma preocupação da auditoria de fuso horário). Cliente testando pela primeira vez (Tessile ativada hoje) já bateu nisso repetidamente.

**Não investigado ainda:** por que o roteador está errando a seleção de ferramenta pra esse cliente especificamente — pode ser algo no prompt do L2a, na descrição da tool `busca_veiculos_por_endereco`, ou específico do plano_llm da Tessile. Fica pra próxima sessão.

---

## RESOLVIDO — Cascata L0-L2b substituída por pipeline único DeepSeek (2026-07-15)

**Motivo:** decisão do usuário, discutida em conversa, a partir do achado acima — a causa raiz não era falta de "consciência" do modelo sobre o banco, era arquitetural: o L0 casava trigger por substring ignorando qualificador de local, e quando nada no catálogo fixo casava, a pergunta caía no L2b sem nenhuma ferramenta (só um snapshot estático de hoje/ontem). Decisão: eliminar Groq, manter só DeepSeek, dar a ele um mapa da base + catálogo completo como ferramentas, deixá-lo decidir livremente.

**Implementado:**
- `services/llm/schema_map.py` (novo) — mapa estático da base injetado em todo system prompt
- `services/query_catalog.py` — `busca_veiculos_por_endereco` (1 rua + 1 data) generalizada em `buscar_veiculos_avancado` (rua/bairro/cidade + intervalo de datas + velocidade mínima); descrições de `total_veiculos`/`lista_veiculos`/`localizacao_veiculo` reforçadas pra não serem escolhidas quando a pergunta cita um local
- `services/query_executor.py` — handler `_buscar_veiculos_avancado` com filtros condicionais bind-safe
- `services/llm/gateway.py` — reescrito: pipeline único, loop de até 3 rodadas de tool-calling, DeepSeek escolhe E formata (fim da indireção "DeepSeek escolhe, Groq formata")
- `services/query_router.py` — cascata L0/L1/L2a removida, sobrou só `RESOLVERS` (respostas 0-custo) + helpers de extração como fallback
- `models/chat.py` + migration `e5f6a7b8c9d0` — nova coluna `chat_sessions.funcao_usada`, base pro medidor de consumo por item do catálogo (ainda não construído)
- `.env`: `LLM_PROVIDER=deepseek`, `LLM_STRATEGY=single` — Groq desligado, código do provider preservado pra reativar fallback depois sem reescrever nada
- `clients.plano_llm` sem efeito — todo cliente no mesmo pipeline

**2 bugs reais encontrados e corrigidos DURANTE a implementação (não só o problema original):**
1. Desabilitar `tools` no meio do loop de tool-calling fazia o DeepSeek vazar sintaxe de tool-call como texto puro na resposta — `tools` fica habilitado em toda rodada menos a última
2. `max_tokens` baixo numa rodada "não-final" cortava respostas tabulares no meio — a resposta final de verdade geralmente sai logo após 1 tool call, não necessariamente na última rodada. `LLMParams.max_tokens` default subiu 512→900, generoso em toda rodada

**Testado com as 7 perguntas reais da Tessile (206-213 acima) via `gateway.chat_completion()` direto, sem passar por HTTP:** 7/7 corretas, incluindo os 3 casos que a auditoria de ontem marcou como resposta falsa (211-213 corrigidos — "Em São Paulo teve?" agora lista 9/10 veículos corretamente; "custo de combustível" agora cita o mapa da base pra explicar que o dado não é rastreado, em vez de um "não há dados" genérico e ambíguo).

**Achado à parte, fora do escopo original — migração de modelo:** confirmado via documentação oficial DeepSeek que `deepseek-chat`/`deepseek-reasoner` desativam em **2026-07-24 15:59 UTC**. Migrado pra `model="deepseek-v4-flash"` + `extra_body={"thinking": {"type": "disabled"}}` em `gateway.py` e `providers/deepseek.py` — retestado com a mesma bateria de 7 perguntas, resultado equivalente.

**Auditoria pós-implementação (mesma sessão, escopo maior):**
- Testado catálogo completo (não só busca por local) em Moto Help (60 veículos) e XOMV (112 veículos): ranking de km, condução agressiva, bateria baixa, motoristas — todos funcionando sem erro
- **Bug real encontrado na auditoria:** `_resolve_motoristas_agora` e `_resolve_motorista_veiculo` (`query_router.py`) vazavam o ID interno bruto ("ID 21400") pro cliente, violando a própria regra documentada de filtrar esses IDs — o filtro só existia no system prompt do chat livre, não nesses 2 resolvers específicos. Corrigido: agora retornam "motorista com RFID detectado, mas sem nome cadastrado na WESO" em vez do ID cru
- Zero erro de LLM/gateway nos logs de produção desde o deploy (`grep "Erro LLM"` e frames de `gateway.py`/`query_executor.py` em `/var/log/ia-agente-movichat-err.log`: nenhuma ocorrência)
- **Custo real medido:** ~11-22k tokens/mensagem (cresce com o tamanho da frota — XOMV com 112 veículos chegou a 22k numa pergunta de ranking). Preço real `deepseek-v4-flash`: $0,14/1M entrada (miss) / $0,0028/1M (hit) / $0,28/1M saída — saldo de $9,95 (checado com o usuário) cobre uma margem confortável de mensagens no cenário atual, mas sem folga gigante se o volume crescer muito com novos clientes. Log de cache hit/miss (que se perdeu no refactor do gateway) foi reposto.
- **Achado à parte, não é bug, é decisão de produto pendente:** consulta de bateria baixa considera `bateria < 12.0`, incluindo veículos com `0.0V` — não confirmado se 0.0V é bateria de fato descarregada ou ausência de leitura transmitida pela WESO (20 de 60 veículos da Moto Help e 20 de 112 da XOMV caem nesse caso). Vale confirmar com o usuário antes de assumir que é sinal real de problema.
- **Achado à parte, dado da WESO, não é bug nosso:** apelidos de veículo na XOMV como "OBD 4G - 18", "OBD 4G - 29", "OBD 4G - 0001" (aparentam ser variações do mesmo padrão de nomenclatura) — qualidade de dado do lado WESO/cliente, não do MoviChat.
- **Infra WESO (não relacionado a essa mudança):** XOMV e Moto Help com taxa alta de `ReadTimeout` em `sync_5min`/`batch_veiculo` nas últimas 24h (53 e 33 erros não-resolvidos respectivamente) — mesma instabilidade do lado WESO já documentada em sessões de 02-03/07 e 06/07, não causada por hoje. Posição em tempo real (`vehicle_current_status`) continua atualizando (última atualização ~09:45-10:10 no momento da checagem), então não afeta o chat — só reduz a completude do histórico profundo em alguns períodos.

**Docs atualizadas:** `MOVICHAT.md` (seção Arquitetura LLM reescrita, stack, armadilhas, pendências), `Guia_Novos_Sub.md` (campo `plano_llm` marcado como legado sem efeito).
