# MoviChat Matriz — Guia Administrativo

> Versão 1.2 — 26/06/2026 | Acesso restrito: administrador do sistema

---

## O que é o Matriz

O **Matriz** é a instância central do MoviChat — uma única aplicação FastAPI que serve todos os clientes (Subs) simultaneamente. Cada Sub é isolado por `client_id`: veículos, posições, usuários e logs nunca se cruzam entre clientes diferentes.

A interface administrativa (painel do Matriz) fica em `/admin/` e exige credenciais separadas das credenciais de Sub.

---

## Credenciais de acesso

| Acesso | URL | Usuário |
|--------|-----|---------|
| Painel Admin | `/admin/` | `admin` + senha de admin |
| API Admin | `/admin/*` | Bearer token JWT via `/admin/login` |
| Painel Sub | `/` | login/senha de owner ou operador do Sub |

> As credenciais de admin estão no arquivo `.env` da VPS (`ADMIN_PASSWORD`). Não armazenar em outro lugar.

---

## Infraestrutura

```
VPS Ubuntu 22.04
├── /home/claude/IA_agente_Movichat/   ← raiz da aplicação
│   ├── main.py                         ← entrypoint FastAPI + APScheduler
│   ├── routers/                        ← endpoints organizados por domínio
│   ├── models/                         ← SQLAlchemy ORM
│   ├── services/                       ← lógica de negócio (sync, batch, cleanup)
│   ├── frontend/                       ← HTML/JS servidos pelo FastAPI
│   │   └── admin/                      ← painel administrativo
│   └── .env                            ← variáveis de ambiente (nunca versionar)
├── Nginx (porta 80/443)                ← proxy reverso + rate limit + headers
└── Supervisor                          ← mantém o processo Python rodando
```

**Banco de dados:** PostgreSQL local, banco `ia_agente_movichat`.

**Armazenamento de exportações:** Backblaze B2 (bucket configurado em `.env`).

---

## Scheduler — rotinas automáticas

O APScheduler roda em fuso **BRT (UTC-3)**. Os horários abaixo são todos em BRT:

| Job ID | Horário | O que faz |
|--------|---------|-----------|
| `sync_5min` | contínuo (a cada 5 min) | Atualiza última posição de todos os Subs |
| `batch_parcial_12h` | 12h00 BRT | Batch parcial do dia para todos os Subs ativos |
| `batch_tarde_17h` | 20h00 BRT | Segundo batch parcial do dia |
| `batch_noturno` | 00h00 BRT | Batch completo do dia anterior (fecha o dia) |
| `vigilante_3h` | a cada 3h30 | Varre gaps de cobertura nos últimos 2 dias |
| `vigilante_diario` | 10h00 BRT | Varredura diária mais ampla de gaps |
| `cleanup_diario` | 06h00 BRT | Expurgo de dados antigos (ver Retenção abaixo) |

Para verificar o status do scheduler: `GET /health`

```json
{"status": "ok", "scheduler": true}
```

---

## Clientes (Subs)

### Listar todos os Subs
```
GET /admin/clientes
```

### Criar novo Sub
```
POST /admin/clientes
Body: { "nome": "...", "login": "...", "weso_key": "...", ...dados opcionais }
Query: ?batch=true   (inicia backfill histórico de 30 dias em background)
```

🚨 **A `weso_key` é OPCIONAL na criação — e o Sub nasce ATIVO de qualquer
jeito.** Sem chave ele aparece como **PENDENTE** no `/admin/subs/status`, que é
o estado "aguardando chave", e o login do owner já funciona: dá para validar
acesso e painel antes de a chave existir. **Não criar com `ativo=false`** — o
login recusa quem pertence a Sub inativo, com a mesma mensagem genérica de
senha errada, e o diagnóstico fica impossível pela tela. Nada sincroniza sem a
chave em nenhum dos dois casos: os jobs filtram
`ativo = true AND weso_key IS NOT NULL`.

Ao criar, o sistema automaticamente:
1. Cria o registro do cliente com `ativo=true`
2. Cria o usuário owner com `is_owner=true`, `login` igual ao login do cliente
3. Gera a senha provisória do owner (ver regra abaixo)
4. Se `?batch=true` e weso_key presente: dispara `onboarding_batch` em background

**Resposta:**
```json
{
  "id": 42,
  "nome": "Empresa XYZ",
  "login": "empresaxyz",
  "owner_login": "empresaxyz",
  "owner_senha_provisoria": "empresa.190626",
  "batch_iniciado": true
}
```

### Regra de senha provisória do owner
```
primeirapalavra(nome) em MINÚSCULA + "." + DDMMYY
```
Exemplos:
- `"Damasco Transportes"` → `damasco.190626`
- `"XYZ Logística"` → `xyz.190626`
- `"INTERIOR LITORAL"` → `interior.190626`

🚨 **Minúscula desde 18/08** (`_senha_owner`, em `routers/admin.py`). Antes a
função copiava a caixa do nome cadastrado, e a mesma empresa gerava senhas
diferentes conforme quem digitou. Vale também para o reset de
`/auth/esqueci-senha`. Senhas anteriores a 18/08 mantêm a caixa antiga.

> O DDMMYY é a data de criação. Comunicar ao responsável do Sub e orientar a troca imediata de senha no primeiro acesso.

---

## Onboarding de um Sub novo

Sequência completa ao ativar um cliente:

1. **Criar Sub** via painel Admin (`/admin/clientes`)
   - Preencher nome, login, WESO KEY, dados da empresa
   - Marcar "Iniciar batch histórico" se quiser dados dos últimos 30 dias já ao entrar
2. **Anotar as credenciais** exibidas no modal de confirmação (login + senha provisória)
3. **Comunicar ao responsável** os dados de acesso e orientar troca de senha
4. **Aguardar o batch** — se batch foi iniciado, os dados históricos ficam disponíveis em alguns minutos (depende do volume de veículos)
5. **Validar no painel** — logar como o Sub para confirmar que veículos e posições aparecem corretamente

---

## Segurança

### Autenticação
- Todos os endpoints usam JWT via header `Authorization: Bearer <token>`
- Token de admin e client: `POST /api/auth/login` → 8h de validade
- Tokens via `?token=` (query string) foram removidos — não funciona mais

### Criptografia
- WESO KEYs armazenadas com **Fernet** (chave simétrica em `.env` → `ENCRYPTION_KEY`)
- Senhas de usuários com **bcrypt** via passlib

### Nginx
- Rate limit por IP com 3 zonas:
  - `ia_login`: 5 req/min (burst 3) — endpoint `/api/auth/login`
  - `ia_api`: 300 req/min (burst 60) — todos os endpoints `/api/`
  - `ia_pages`: 60 req/min (burst 20) — páginas HTML
- Headers de segurança: `X-Frame-Options DENY`, `X-Content-Type-Options nosniff`, `X-XSS-Protection 1; mode=block`, `Referrer-Policy strict-origin-when-cross-origin`
- Logs em `/var/log/nginx/access.log` com rotação diária (14 dias)

### Supervisor
- Logs da aplicação: `/var/log/ia-agente-movichat.log` (stdout — HTTP access) e `/var/log/ia-agente-movichat-err.log` (stderr — app logs, scheduler, sync)
- URLs com WESO KEY suprimidas dos logs via `httpx` em WARNING — não alterar
- Rotação automática via logrotate: semanal, 8 semanas

---

## Retenção de dados

| Tabela | Retenção | Job responsável |
|--------|----------|----------------|
| `positions` | 12 meses | `cleanup_diario` (06h BRT) |
| `weso_error_logs` | 90 dias | `cleanup_diario` (06h BRT) |
| `chat_sessions` | 12 meses | `cleanup_diario` (06h BRT) |
| `vehicle_daily_summary` | indefinido | — (agregado, volume baixo) |
| `fleet_live_query` | — | tabela de controle, sem acúmulo |

---

## Monitoramento operacional

### Verificar serviço
```bash
ssh vps
supervisorctl status ia-agente-movichat
# expected: RUNNING   pid XXXXX, uptime X:XX:XX
```

### Verificar logs de erro recentes
```bash
ssh vps-root
tail -n 100 /var/log/ia-agente-movichat-err.log
```

### Reiniciar após deploy
```bash
ssh vps-root
supervisorctl restart ia-agente-movichat
# retornar a ssh vps após
```

### Verificar Nginx
```bash
ssh vps-root
nginx -t && systemctl status nginx
```

---

## Deploy de arquivos

| Tipo de arquivo | Procedimento |
|----------------|-------------|
| `.py` (backend) | Editar local → `scp` via **PowerShell** para VPS → `supervisorctl restart` |
| `.html`/`.js` (frontend) | Editar local → `scp` via **PowerShell** para VPS (sem restart) |
| `.env` | Editar diretamente na VPS via `ssh vps` |
| `nginx.conf` | Editar na VPS via `ssh vps-root` → `nginx -t` → `systemctl reload nginx` |

> **Nunca editar JS/HTML via heredoc SSH.** Sempre editar localmente e enviar via PowerShell:
> ```powershell
> scp -i "$env:USERPROFILE\.ssh\id_ed25519_vps" "C:\code\movichat\arquivo.py" "claude@IP:/home/claude/IA_agente_Movichat/routers/arquivo.py"
> ```
> O scp via Git Bash/Bash no Windows trunca arquivos com CRLF — usar sempre PowerShell.

---

## Endpoints administrativos — referência rápida

| Método | Rota | Descrição |
|--------|------|-----------|
| POST | `/api/auth/login` | Autenticação (admin ou client) → JWT |
| GET | `/api/admin/clientes` | Listar todos os Subs |
| POST | `/api/admin/clientes` | Criar Sub + owner (ver ?batch=true) |
| PUT | `/api/admin/clientes/{client_id}` | Editar dados do Sub |
| GET | `/api/admin/clientes/{client_id}/usuarios` | Listar usuários de um Sub |
| POST | `/api/admin/clientes/{client_id}/usuarios` | Criar usuário para um Sub |
| GET | `/api/admin/subs/status` | Status de saúde de todos os Subs |
| GET | `/api/admin/scheduler/status` | Status detalhado dos jobs do scheduler |
| POST | `/api/admin/batch/historico` | Disparar batch manual (?data=, ?client_id=) |
| POST | `/api/admin/batch/vigilante` | Disparar varredura de gaps (?dias_atras=) |
| GET | `/health` | Health check da aplicação |

---

## Troubleshooting comum

**Scheduler parou:** reiniciar o serviço via supervisorctl. O scheduler sobe automaticamente com a aplicação (apenas 1 dos 2 workers o inicia — garantido via file lock em `/tmp/movichat_scheduler.lock`).

**Sub sem dados após criação:** verificar se a WESO KEY está correta em `GET /api/admin/clientes`. Se estiver, aguardar o próximo batch (12h ou 20h BRT) ou disparar `POST /api/admin/batch/historico?client_id=<id>`.

**Erro 401 em exportações:** certificar que o frontend está usando o padrão fetch+blob com header Bearer. `window.open(...&token=...)` não funciona mais.

**Erro de criptografia na WESO KEY:** a chave Fernet em `.env` pode ter sido alterada. Todas as KEYs foram criptografadas com a chave atual — não trocar a `ENCRYPTION_KEY` sem re-criptografar todos os registros.
