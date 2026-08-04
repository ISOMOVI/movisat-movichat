# MoviChat — Guia do Usuário

> Versão 1.0 — 19/06/2026

---

## O que é o MoviChat

MoviChat é a plataforma de gestão de frotas da sua empresa. Ela consolida dados de rastreamento em tempo real, históricos de percurso, alertas e relatórios em um único painel web — e permite consultas em linguagem natural via inteligência artificial.

**Acesso:** o link de acesso é fornecido pelo administrador da sua empresa.

---

## Como entrar

1. Acesse o link fornecido pelo seu administrador.
2. Insira seu **login** e **senha** na tela de login.
3. No primeiro acesso, troque sua senha em **Minha Conta → Alterar senha**.

> Se você for o **owner** (responsável da empresa), seu login inicial é o mesmo da empresa e a senha foi enviada pelo administrador do sistema.

---

## Seções do painel

### Dashboard (tela inicial)
Visão geral da frota em tempo real ao abrir o painel:
- Total de veículos em movimento, parados e desligados
- Alertas críticos pendentes
- Botões de acesso rápido às seções

---

### Veículos
Lista completa da frota com status de cada veículo:

| Campo | O que significa |
|-------|----------------|
| **Status** | Em movimento / Parado c/ motor / Desligado / Sem dados |
| **Velocidade** | Última velocidade registrada (km/h) |
| **Local** | Último endereço conhecido |
| **Motorista** | Motorista identificado por RFID/iButton (se equipado) |
| **Atualizado** | Hora da última sincronização com o rastreador |

**Clique em qualquer veículo** para abrir o **Histograma do dia** — um gráfico hora a hora com todos os eventos (ignição, paradas, velocidade, endereços).

Você pode filtrar por placa, exportar a lista e navegar entre datas no histograma.

---

### Motoristas
Lista de motoristas detectados automaticamente pelo sistema via RFID ou iButton. O owner pode renomear os IDs de cartão para nomes reais em **Minha Conta → Motoristas**.

---

### Eventos
Ocorrências detectadas pela plataforma, classificadas por severidade:

| Cor | Severidade | Exemplos |
|-----|-----------|---------|
| 🔴 Vermelho | Crítico | Excesso de velocidade grave, saída de cerca |
| 🟡 Amarelo | Aviso | Parada prolongada, bateria baixa |
| 🔵 Azul | Informação | Ignição ligada/desligada |

Use os filtros de data, tipo e status para localizar eventos específicos. Marque como **Resolvido** após tratar.

---

### Relatórios
Cinco relatórios disponíveis, exportáveis em **XLSX** e **PDF**:

| Relatório | O que mostra |
|-----------|-------------|
| **Resumo da frota** | KM, tempo em movimento, ociosidade e excessos por veículo no dia |
| **Ranking KM** | Veículos ordenados por quilômetros rodados no período |
| **Excesso de velocidade** | Quantidade de excessos e velocidade máxima por veículo |
| **Ociosidade** | Tempo com motor ligado e parado, percentual de ociosidade |
| **Veículos sem uso** | Veículos que não tiveram ignição no período selecionado |

Selecione o período, aplique filtro por placa se quiser, e clique em **Consultar**. Para exportar, use os botões **XLSX** ou **PDF** que aparecem após carregar os dados.

---

### Chat IA (MoviChat)
Interface de consulta em linguagem natural sobre a sua frota. Exemplos de perguntas:

- *"Quantos veículos estão em movimento agora?"*
- *"Quais veículos ficaram mais de 2 horas parados hoje?"*
- *"Me dê um resumo da frota de ontem."*
- *"Qual foi o veículo que mais rodou essa semana?"*

O chat acessa os dados reais da sua frota e responde com base no histórico disponível. Use o botão **Relatórios** no chat para acessar relatórios diretamente pela conversa.

---

### Minha Conta
Disponível para todos os usuários:
- **Alterar senha** — troque sua senha a qualquer momento

Disponível apenas para o **owner** (responsável da empresa):
- **Gerenciar usuários** — adicione, edite ou desative usuários da empresa (limite: 5 operadores + 1 owner)
- **Motoristas** — renomeie os IDs de RFID para nomes reais

---

## Dicas de uso

**Dados em tempo real:** o sistema atualiza as posições a cada 5 minutos. O horário exibido no painel é o horário BRT (Brasília).

**Histogramas do dia atual:** o batch completo do dia é processado à meia-noite. Durante o dia, os dados são parciais e atualizados ao meio-dia e às 20h.

**Sem dados em algum veículo?** Pode indicar que o rastreador está sem sinal, desligado ou com problema de comunicação. Verifique os **Eventos** para alertas relacionados.

**Exportação:** todos os relatórios são exportados diretamente para o seu computador via download seguro — sem e-mail, sem links externos.

---

## Suporte

Em caso de dúvidas ou problemas, entre em contato com o administrador da plataforma que configurou o acesso da sua empresa.
