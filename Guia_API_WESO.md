# MoviChat — Referência da API WESO

> Versão 1.0 — 24/06/2026 | Baseado em payload real capturado em produção (XOMV, 109 veículos)

Base URL: `http://apirota.wesotecnologia.com.br`
Autenticação: query param `?key=<WESO_KEY>` em todas as rotas

---

## Endpoint 1 — UltimaPosicao

```
GET /Posicao/UltimaPosicao?key=<KEY>
```

Retorna a última posição conhecida de **todos** os veículos do cliente.
Usado pelo `sync_5min` (a cada 5 min). Resposta pode demorar 30–90s (timeout configurado: 45s).

### Estrutura da resposta

```json
{
  "HasError": false,
  "Result": [ <array de veículos> ]
}
```

### Campos por veículo (payload real)

| Campo | Tipo | Exemplo | Capturado? | Destino |
|---|---|---|---|---|
| `placa` | string | `"TCD 0F01"` | ✓ | `vehicles.placa` |
| `eqpId` | int | `47037` | ✓ | `vehicles.eqp_id` |
| `serie` | int | `907151321` | **✗** | — serial do equipamento |
| `data` | string | `"24/06/2026"` | — | só referência |
| `hora` | string | `"12:44"` | — | só referência |
| `latitude` | float | `-19.920534` | ✓ | `vehicle_current_status.latitude` |
| `longitude` | float | `-43.898223` | ✓ | `vehicle_current_status.longitude` |
| `velocidade` | int | `0` | ✓ | `vehicle_current_status.velocidade` |
| `ignicao` | bool | `false` | ✓ | `vehicle_current_status.ignicao` |
| `end` | string | `""` | ✓ | `vehicle_current_status.endereco` (sempre vazio neste endpoint — usar `positions` como fallback) |
| `mot` | string\|null | `null` | ✓ | `vehicle_current_status.motorista` + `motoristas` |
| `motId` | int | `0` | ✓ | `vehicle_current_status.mot_id` |
| `bateria` | int | `0` | ✓ | `vehicle_current_status.bateria` |
| `odometro` | int | `29013642` | **✗** | em metros — NÃO salvo no status atual |
| `horimetro` | int | `9296520` | **✗** | em segundos — NÃO salvo no status atual |
| `horimetroF` | string | `"2582:22:00"` | **✗** | formato HH:MM:SS — não capturado |
| `evento` | int | `3` | ✓ | usado para detecção de ocorrências |
| `eventoDesc` | string | `"Parado"` | **✗** | descrição legível do evento — não capturada |
| `statusIds` | array\|null | `null` | ✓ | usado para detecção de ocorrências |
| `statusDesc` | array | `[""]` | **✗** | descrições legíveis dos status — não capturadas |
| `cercas` | array | `[]` | ✓ | usado para detecção de cercas |
| `created` | string | `""` | **✗** | sempre vazio — sem valor prático |

> **Ausente na API:** `voltagem`/`tensao`, `rpm`, `direcao`/`angulo`, `altitude` — esses campos não existem neste endpoint.

---

## Endpoint 2 — ConsultaVeiculo

```
GET /Posicao/ConsultaVeiculo?key=<KEY>&placa=<PLACA>&data=<YYYY-MM-DD>&horaInicial=<HH:MM:SS>&horaFinal=<HH:MM:SS>
```

Retorna o histórico de posições de **um veículo** em um intervalo de tempo.
Usado pelos batches diários (00h, 12h, 20h). Rate limit: 1 req/62s por cliente.

### Estrutura da resposta

```json
{
  "HasError": false,
  "Result": [ <array de posições> ]
}
```

Quando não há dados para o veículo/período, `Result` pode ser `[]` ou uma lista de strings `"S"`.

### Campos por posição

| Campo | Tipo | Capturado? | Destino |
|---|---|---|---|
| `data` | string `"DD/MM/YYYY"` | ✓ | compõe `positions.coletado_em` |
| `hora` | string `"HH:MM:SS"` | ✓ | compõe `positions.coletado_em` |
| `latitude` | float | ✓ | `positions.latitude` |
| `longitude` | float | ✓ | `positions.longitude` |
| `velocidade` | int | ✓ | `positions.velocidade` |
| `ignicao` | bool | ✓ | `positions.ignicao` |
| `end` | string | ✓ | `positions.endereco` |
| `mot` | string\|null | ✓ | `positions.motorista` |
| `idCartao` | string\|int | ✓ | `positions.mot_id` (convertido de hex para int) |
| `tipoEvento` | string | ✓ | `positions.tipo_evento` |
| `idEvento` | int | ✓ | `positions.id_evento` |
| `odometro` | int | ✓ | `positions.odometro` (metros) |
| `horimetro` | int | ✓ | `positions.horimetro` (segundos) |
| `bat` | float | ✓ | `positions.bateria` |
| `rpm` | int | ✓ | `positions.rpm` |
| `cercas` | array | — | usado para detecção de ocorrências, não persiste em `positions` |

> **Nota:** `idCartao` pode vir como hex string — o sistema converte com `try/int()` antes do INSERT. Falha silenciosa → `mot_id = null`.

---

## Campos não capturados — oportunidades futuras

| Campo | Endpoint | Valor prático |
|---|---|---|
| `serie` | UltimaPosicao | Serial do rastreador — útil para inventário de hardware |
| `odometro` | UltimaPosicao | Km atual do veículo no status — painel não exibe |
| `horimetro` / `horimetroF` | UltimaPosicao | Horas de motor no status — útil para manutenção preventiva |
| `eventoDesc` | UltimaPosicao | Ex: `"Parado"`, `"Em movimento"` — evitaria lookup por ID |
| `statusDesc` | UltimaPosicao | Descrições legíveis dos statusIds |
| `cercas` | ConsultaVeiculo | Nomes das cercas — persiste só em `ocorrencias`, não em `positions` |

---

## Comportamentos conhecidos (armadilhas)

| # | Comportamento | Impacto | Workaround |
|---|---|---|---|
| W1 | `end` sempre vazio no UltimaPosicao | Endereço não aparece no status ao vivo | Usar última posição da tabela `positions` como fallback |
| W2 | `Result` pode ser lista de strings `"S"` no ConsultaVeiculo | Iteração quebra se assumir `dict` | Verificar `isinstance(item, dict)` antes de processar |
| W3 | `idCartao` pode ser hex string | INSERT falha em coluna INTEGER | `try/int()` com fallback para `None` |
| W4 | Rate limit 1 req/62s por cliente no ConsultaVeiculo | Batch de 60 veículos leva ~62 min | Rate limiter implementado em `weso_client.py` |
| W5 | Timeout frequente (30–90s de resposta) | ~400 ReadTimeout/dia por cliente | Dado chega via batch — não é bloqueante |
| W6 | Veículos com sufixo `(RD)` na placa | Equipamento redundante do mesmo veículo físico | Filtrados em `is_redundante()` antes de processar |
