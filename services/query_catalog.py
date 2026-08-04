"""
Catálogo de funções de consulta da frota.
Fonte de verdade única de ferramentas oferecidas ao DeepSeek via function
calling. Não há mais roteamento por regex/trigger (removido 2026-07-15) —
toda pergunta chega ao DeepSeek, que decide se chama uma destas ferramentas
(atalho barato e preciso, quando existe uma que responde exatamente o que
foi pedido) ou responde livre a partir do contexto/mapa. O campo `triggers`
ficou sem uso no roteamento; mantido só como referência de fraseados comuns
que cada função cobre.
"""

CATALOG = [
    # ── Layer 0: respondidas do cache em memória (0 tokens) ──────────────────
    {
        "id": "total_veiculos",
        "layer": 0,
        "description": "Retorna o total de veículos cadastrados e ativos na frota. NÃO use se a pergunta mencionar um local/cidade específico (ex: 'quantos veículos em Campinas') — nesse caso use buscar_veiculos_avancado, que filtra por local.",
        "parameters": {"type": "object", "properties": {}, "required": []},
        "triggers": ["quantos veículos", "total de veículos", "total da frota", "minha frota tem", "frota tem quantos"],
        "extrai_placa": False,
        "extrai_dias": False,
    },
    {
        "id": "contagem_em_movimento",
        "layer": 0,
        "description": "Retorna quantos veículos estão em movimento agora, sem filtro de local. Se a pergunta citar uma cidade/local, use buscar_veiculos_avancado.",
        "parameters": {"type": "object", "properties": {}, "required": []},
        "triggers": ["em movimento", "rodando agora", "quantos circulam", "circulando agora", "quantos rodam", "quantos estão andando", "quantos estao andando", "quantos andam", "rodando hoje", "estão andando"],
        "extrai_placa": False,
        "extrai_dias": False,
    },
    {
        "id": "contagem_parados",
        "layer": 0,
        "description": "Retorna quantos veículos estão parados AGORA, separando motor ligado e motor desligado. Use para estado em tempo real, sem filtro de local. Se a pergunta citar uma cidade/local, use buscar_veiculos_avancado.",
        "parameters": {"type": "object", "properties": {}, "required": []},
        "triggers": ["quantos parados", "veículos parados agora", "total parado", "estão parados", "quantos estão parados", "quantos estao parados", "total de parados", "quantos ficaram parados"],
        "extrai_placa": False,
        "extrai_dias": False,
    },
    {
        "id": "motor_ligado_parado",
        "layer": 0,
        "description": "Veículos parados AGORA com motor/ignição LIGADA (combustível sendo desperdiçado). Use somente para estado em tempo real. NÃO use para ranking de tempo parado ou ociosidade histórica.",
        "parameters": {"type": "object", "properties": {}, "required": []},
        "triggers": ["motor ligado parado", "ignição ligada parado", "parado com motor", "motor on parado", "desperdiçando combustível"],
        "extrai_placa": False,
        "extrai_dias": False,
    },
    {
        "id": "lista_veiculos",
        "layer": 0,
        "description": "Lista todos os veículos com status atual (em movimento/parado), SEM checar onde cada um está. ATENÇÃO: 'todos os veículos' na pergunta não significa que esta é a ferramenta certa — se a pergunta perguntar SE os veículos estão em algum local específico (ex: 'todos estão em Campinas?', 'a frota toda está em São Paulo?'), a palavra-chave real é o NOME DO LOCAL, não 'todos'; use buscar_veiculos_avancado(local=...) nesse caso.",
        "parameters": {"type": "object", "properties": {}, "required": []},
        "triggers": ["liste os veículos", "lista de veículos", "quais veículos tenho", "todos os veículos", "mostre os veículos", "listar veículos", "liste as placas", "lista de placas", "listar placas", "minhas placas", "placas que tenho", "ver placas"],
        "extrai_placa": False,
        "extrai_dias": False,
    },
    {
        "id": "lista_em_movimento",
        "layer": 0,
        "description": "Lista os veículos que estão em movimento agora",
        "parameters": {"type": "object", "properties": {}, "required": []},
        "triggers": ["quais estão em movimento", "veículos circulando", "quais rodam agora", "quais estão rodando"],
        "extrai_placa": False,
        "extrai_dias": False,
    },
    {
        "id": "lista_parados",
        "layer": 0,
        "description": "Lista os veículos que estão parados agora",
        "parameters": {"type": "object", "properties": {}, "required": []},
        "triggers": ["quais estão parados", "veículos parados", "quais pararam", "veiculos parados", "parados agora"],
        "extrai_placa": False,
        "extrai_dias": False,
    },
    {
        "id": "localizacao_veiculo",
        "layer": 0,
        "description": "Retorna a localização atual de UM veículo específico, identificado por placa ou apelido já citado na pergunta. NUNCA invente ou adivinhe uma placa — se a pergunta não citar uma placa/apelido específico (ex: pergunta sobre a frota toda ou sobre um local), NÃO use esta ferramenta; use lista_veiculos ou buscar_veiculos_avancado.",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo, exatamente como citada na pergunta (ex: ABC1234 ou ABC1D23)"}
            },
            "required": ["placa"],
        },
        "triggers": ["onde está", "localização de", "posição de", "posição atual de", "endereço de", "cadê o", "cadê a", "onde esta", "onde fica", "onde se encontra", "qual o endereço de", "em que bairro está", "em que bairro esta", "me diz onde está", "me diz onde esta", "fica onde", "ultima posição de", "ultima posicao de", "última posição de", "última posicao de", "me diga a ultima posição"],
        "extrai_placa": True,
        "extrai_dias": False,
    },
    {
        "id": "status_veiculo",
        "layer": 0,
        "description": "Retorna status completo de um veículo (ignição, velocidade, local, motorista)",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"}
            },
            "required": ["placa"],
        },
        "triggers": ["status de", "situação do", "situação da", "como está o veículo", "como está a placa"],
        "extrai_placa": True,
        "extrai_dias": False,
    },
    {
        "id": "km_ontem_veiculo",
        "layer": 0,
        "description": "Retorna os km rodados ontem por um veículo específico",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"}
            },
            "required": ["placa"],
        },
        "triggers": ["km de ontem", "km ontem", "quilômetros ontem", "quanto rodou ontem", "rodou ontem"],
        "extrai_placa": True,
        "extrai_dias": False,
    },
    {
        "id": "velocidade_veiculo",
        "layer": 0,
        "description": "Retorna a velocidade atual de um veículo específico",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"}
            },
            "required": ["placa"],
        },
        "triggers": ["velocidade de", "a que velocidade está", "velocidade atual de"],
        "extrai_placa": True,
        "extrai_dias": False,
    },
    {
        "id": "bateria_veiculo",
        "layer": 0,
        "description": "Retorna a tensão da bateria de um veículo específico",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"}
            },
            "required": ["placa"],
        },
        "triggers": ["bateria de", "tensão de", "bateria do", "tensão do"],
        "extrai_placa": True,
        "extrai_dias": False,
    },
    {
        "id": "tempo_parado_veiculo",
        "layer": 0,
        "description": "Retorna há quanto tempo um veículo está parado",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"}
            },
            "required": ["placa"],
        },
        "triggers": ["parado há quanto tempo", "há quanto tempo parado", "há quantas horas parado"],
        "extrai_placa": True,
        "extrai_dias": False,
    },
    {
        "id": "excessos_ontem_veiculo",
        "layer": 0,
        "description": "Retorna a quantidade de excessos de velocidade de um veículo no dia anterior",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"}
            },
            "required": ["placa"],
        },
        "triggers": ["excessos de velocidade ontem", "infrações ontem", "excessos ontem"],
        "extrai_placa": True,
        "extrai_dias": False,
    },
    {
        "id": "motoristas_agora",
        "layer": 0,
        "description": "Retorna quantos e quais motoristas estão identificados agora",
        "parameters": {"type": "object", "properties": {}, "required": []},
        "triggers": ["motoristas identificados", "quantos motoristas", "motoristas agora"],
        "extrai_placa": False,
        "extrai_dias": False,
    },
    {
        "id": "motorista_veiculo",
        "layer": 0,
        "description": "Retorna quem está dirigindo um veículo específico agora",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"}
            },
            "required": ["placa"],
        },
        "triggers": ["quem dirige", "quem está dirigindo", "motorista do", "motorista da"],
        "extrai_placa": True,
        "extrai_dias": False,
    },
    # ── Layer 1: SQL no banco + formatação por LLM (~400–600 tokens) ─────────
    {
        "id": "ranking_km_periodo",
        "layer": 1,
        "description": "Ranking dos veículos que mais rodaram km em um período (padrão 7 dias)",
        "parameters": {
            "type": "object",
            "properties": {
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"}
            },
            "required": [],
        },
        "triggers": ["ranking de km", "quem mais rodou", "top por km", "mais quilômetros", "mais km", "andou menos", "andaram menos", "andaram mais", "quem mais andou", "menos km", "menor km", "menos rodou", "pior em km", "quem andou menos", "andou mais", "quem andou mais", "mais quilometros", "mais quilometro"],
        "extrai_placa": False,
        "extrai_dias": True,
    },
    {
        "id": "ranking_ociosidade_periodo",
        "layer": 1,
        "description": "Ranking dos veículos com mais horas OCIOSAS (motor desligado, sem movimentação) em um período histórico. Use para perguntas sobre 'maior tempo desligado', 'mais parado', 'mais ocioso', 'ficou mais tempo parado'. NÃO confundir com motor_ligado_parado (que é tempo real).",
        "parameters": {
            "type": "object",
            "properties": {
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"}
            },
            "required": [],
        },
        "triggers": ["ranking de ociosidade", "mais ocioso", "mais tempo parado", "ranking ociosidade", "ociosidade", "maior ociosidade", "maior tempo parado", "mais oscioso", "veiculo mais ocioso", "veículo mais ocioso", "quem ficou mais parado", "mais tempo ocioso", "maior ociosidade da frota", "tempo de ociosidade", "maior tempo de ociosidade", "ficou mais ocioso", "ficaram mais ociosos"],
        "extrai_placa": False,
        "extrai_dias": True,
    },
    {
        "id": "ranking_excessos_periodo",
        "layer": 1,
        "description": "Ranking dos veículos com mais excessos de velocidade em um período",
        "parameters": {
            "type": "object",
            "properties": {
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"}
            },
            "required": [],
        },
        "triggers": ["ranking de excessos", "mais infrações", "mais excessos de velocidade", "top excessos"],
        "extrai_placa": False,
        "extrai_dias": True,
    },
    {
        "id": "km_veiculo_periodo",
        "layer": 1,
        "description": "Total de km rodados por um veículo específico em um período",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"},
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"},
            },
            "required": ["placa"],
        },
        "triggers": ["km da semana", "km do mês", "km no período", "quanto rodou essa semana", "quanto rodou no mês", "km rodou", "km na semana", "km no mês", "quantos km", "quantos km rodou", "rodou quantos km", "quilometragem do", "quilometragem da", "percorreu quanto", "percorreu quantos", "rodagem do", "rodagem da"],
        "extrai_placa": True,
        "extrai_dias": True,
    },
    {
        "id": "veiculos_sem_uso",
        "layer": 1,
        "description": "Veículos que não saíram (sem registros de km) em um período",
        "parameters": {
            "type": "object",
            "properties": {
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"}
            },
            "required": [],
        },
        "triggers": ["veículos sem saída", "não saíram", "sem uso", "sem movimento nos últimos", "parado há dias", "parados a semana toda", "parados o mês todo", "parados o mes todo", "encostados", "sem registro de km", "não saiu nenhum dia", "nao saiu nenhum dia", "ficaram parados a semana", "ficaram parados o mes"],
        "extrai_placa": False,
        "extrai_dias": True,
    },
    {
        "id": "tempo_movimento_veiculo",
        "layer": 1,
        "description": "Total de horas em movimento de um veículo em um período",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"},
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"},
            },
            "required": ["placa"],
        },
        "triggers": ["quantas horas rodou", "tempo em movimento", "horas rodadas"],
        "extrai_placa": True,
        "extrai_dias": True,
    },
    {
        "id": "velocidade_maxima_periodo",
        "layer": 1,
        "description": "Velocidade máxima registrada de um veículo em um período",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"},
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"},
            },
            "required": ["placa"],
        },
        "triggers": ["velocidade máxima", "vel máxima", "velocidade máx"],
        "extrai_placa": True,
        "extrai_dias": True,
    },
    {
        "id": "resumo_frota_ontem",
        "layer": 1,
        "description": "Resumo agregado de toda a frota do dia anterior (km totais, tempo, excessos)",
        "parameters": {"type": "object", "properties": {}, "required": []},
        "triggers": ["como foi a frota ontem", "resumo de ontem", "resumo da frota ontem", "frota ontem"],
        "extrai_placa": False,
        "extrai_dias": False,
    },
    {
        "id": "historico_km_veiculo_dia",
        "layer": 1,
        "description": "Histórico dia-a-dia de km rodados por um veículo específico nos últimos N dias",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"},
                "dias": {"type": "integer", "description": "Dias de histórico, padrão 30"},
            },
            "required": ["placa"],
        },
        "triggers": ["histórico de km", "historico de km", "km por dia", "km dia a dia", "evolução de km", "histórico dos km", "historico dos km", "quilometros por dia", "km semana passada", "km do mês passado", "km mes passado", "evolução dos km", "acumulado de km", "km acumulado", "histórico de quilometragem", "historico de quilometragem"],
        "extrai_placa": True,
        "extrai_dias": True,
    },
    {
        "id": "resumo_diario_veiculo",
        "layer": 1,
        "description": "Resumo completo do dia para um veículo: km, tempo parado, ocioso, desligado, ignições, excessos",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"},
                "dias": {"type": "integer", "description": "1=ontem, 2=anteontem, padrão 1"},
            },
            "required": ["placa"],
        },
        "triggers": ["quantas paradas", "tempo parado ontem", "tempo de ignição", "ignição desligada", "ignição ontem", "tempo desligado", "quanto tempo desligado", "horas desligado", "resumo do dia", "quanto tempo ficou parado", "o que fez ontem", "como foi o dia de", "jornada de", "atividade ontem", "quanto ficou parado", "quanto tempo ficou ligado"],
        "extrai_placa": True,
        "extrai_dias": True,
    },
    {
        "id": "conducao_agressiva_frota",
        "layer": 1,
        "description": "Ranking dos veículos com mais eventos de condução agressiva: acelerações, freadas e curvas bruscas",
        "parameters": {
            "type": "object",
            "properties": {
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"}
            },
            "required": [],
        },
        "triggers": ["comportamento de direção", "comportamento de direcao", "condução agressiva", "conducao agressiva", "freadas bruscas", "aceleração brusca", "curva brusca", "direção agressiva", "infrações de condução", "eventos agressivos", "quem dirige pior", "pior motorista", "motorista mais agressivo", "mais freadas brutas", "ranking de condução", "ranking de conducao", "dirigem pior", "pior desempenho no volante"],
        "extrai_placa": False,
        "extrai_dias": True,
    },
    {
        "id": "ocorrencias_veiculo",
        "layer": 1,
        "description": "Lista ocorrências de condução agressiva e excessos de velocidade de um veículo específico",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"},
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"},
            },
            "required": ["placa"],
        },
        "triggers": ["infrações de", "ocorrências de", "ocorrencias de", "excessos do veículo", "teve excessos", "multas do", "eventos do veículo", "infrações do veículo", "infrações da placa", "eventos da placa", "quanto excedeu"],
        "extrai_placa": True,
        "extrai_dias": True,
    },
    {
        "id": "paradas_veiculo_dia",
        "layer": 1,
        "description": "Lista as paradas de um veículo com endereços e horários nos últimos N dias",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"},
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 1"},
            },
            "required": ["placa"],
        },
        "triggers": ["onde parou", "paradas de", "onde esteve", "pontos de parada", "listagem de paradas", "passou por onde", "locais visitados", "parou onde", "onde foi parar", "roteiro de"],
        "extrai_placa": True,
        "extrai_dias": True,
    },
    {
        "id": "origem_destino_veiculo",
        "layer": 1,
        "description": "Mostra de onde o veículo saiu e onde terminou o dia, com horário da primeira e última ignição",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"},
                "dias": {"type": "integer", "description": "Dias de histórico, padrão 3"},
            },
            "required": ["placa"],
        },
        "triggers": ["de onde saiu", "onde iniciou", "ponto de partida", "onde terminou", "origem e destino", "saiu de onde", "rota de ontem", "de onde para onde", "onde começou", "onde acabou o dia"],
        "extrai_placa": True,
        "extrai_dias": True,
    },
    {
        "id": "ranking_velocidade_maxima_frota",
        "layer": 1,
        "description": "Ranking dos veículos com maior velocidade máxima registrada em um período",
        "parameters": {
            "type": "object",
            "properties": {
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"}
            },
            "required": [],
        },
        "triggers": ["mais rápido", "mais rapido", "mais rápida", "mais rapida", "maior velocidade", "velocidades máximas", "velocidades maximas", "quem chegou mais rápido", "ranking de velocidade", "top velocidade", "quem foi mais rápido", "quem vai mais rápido", "velocidade alta"],
        "extrai_placa": False,
        "extrai_dias": True,
    },
    {
        "id": "emergencias_frota",
        "layer": 1,
        "description": "Histórico de emergências e alertas acionados na frota nos últimos N dias",
        "parameters": {
            "type": "object",
            "properties": {
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"}
            },
            "required": [],
        },
        "triggers": ["emergências", "emergencias", "alertas", "houve algum alerta", "acionou emergência", "acionou emergencia", "botão de pânico", "botao de panico", "incidentes", "houve emergência", "houve emergencia", "algum incidente"],
        "extrai_placa": False,
        "extrai_dias": True,
    },
    {
        "id": "horario_operacao_veiculo",
        "layer": 1,
        "description": "Horário de início e fim da operação de um veículo: primeira e última ignição do dia",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veículo"},
                "dias": {"type": "integer", "description": "Dias de histórico, padrão 1"},
            },
            "required": ["placa"],
        },
        "triggers": ["que horas saiu", "que horas voltou", "jornada de", "horário de trabalho", "horario de trabalho", "quando ligou", "quando desligou", "primeira ignição", "primeira ignicao", "última ignição", "ultima ignicao", "que hora começou", "que hora terminou", "horário de operação", "horario de operacao"],
        "extrai_placa": True,
        "extrai_dias": True,
    },
    {
        "id": "bateria_baixa_frota",
        "layer": 1,
        "description": "Lista veículos da frota com tensão de bateria abaixo de 12V. Separa em 'sem leitura' (0V — evento CRÍTICO, geralmente indica remoção do rastreador ou da bateria do veículo, não é desgaste comum) e 'bateria fraca' (valor baixo mas presente). Ao responder, destaque os 'sem leitura' como prioridade, não misture com bateria fraca comum.",
        "parameters": {"type": "object", "properties": {}, "required": []},
        "triggers": ["bateria baixa", "problema de bateria", "bateria fraca", "alertas de bateria", "tensão baixa", "tensao baixa", "veículos com bateria", "baterias da frota", "bateria descarregada", "veículo com bateria ruim"],
        "extrai_placa": False,
        "extrai_dias": False,
    },
    {
        "id": "desempenho_frota_periodo",
        "layer": 1,
        "description": "Resumo de desempenho da frota em um período: km total, tempo, excessos, ociosidade",
        "parameters": {
            "type": "object",
            "properties": {
                "dias": {"type": "integer", "description": "Dias a analisar, padrão 7"}
            },
            "required": [],
        },
        "triggers": ["desempenho da frota", "desempenho geral", "como foi a semana", "como foi o mes", "como foi o mês", "resumo da semana", "resumo do mes", "resumo do mês", "resumo do período", "resumo do periodo", "como foi a frota", "balanço da frota", "balanco da frota", "indicadores da frota", "performance geral", "performance da frota", "resultado da frota", "resultado da semana"],
        "extrai_placa": False,
        "extrai_dias": True,
    },
    {
        "id": "buscar_veiculos_avancado",
        "layer": 2,
        "description": (
            "Busca flexível no histórico de posições da frota, combinando local "
            "(rua, bairro OU cidade), intervalo de datas e/ou velocidade mínima. "
            "Use SEMPRE que a pergunta mencionar um local/cidade específico "
            "(mesmo perguntas de contagem como 'quantos veículos estão em "
            "Campinas agora' ou de confirmação como 'todos estão em Campinas?' "
            "— não use total_veiculos/lista_veiculos/localizacao_veiculo pra "
            "essas, pois elas não filtram por local). Também cobre intervalo de "
            "vários dias (não só um dia) e excesso de velocidade da frota toda "
            "numa data — ex: 'quem esteve em Campinas essa semana', 'veículos "
            "que ultrapassaram 120km/h hoje', 'quem passou pela Faria Lima entre "
            "ontem e hoje'. Pelo menos um filtro (local, velocidade_min ou "
            "placa) deve ser informado. Também é a ferramenta certa para "
            "'onde está o veículo X agora' (passe a placa e a data de hoje): "
            "o endereço da posição atual no bloco VEÍCULOS não é preenchido, "
            "só o histórico de posições tem localização. Se o retorno vier "
            "com motivo='termo_nao_reconhecido', refaça a busca com o termo "
            "corrigido em vez de afirmar que o veículo não esteve no local."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "local": {
                    "type": "string",
                    "description": (
                        "APENAS o logradouro OU apenas a cidade. O endereço gravado tem o "
                        "formato 'Logradouro, Cidade, Estado, Brasil' e NUNCA contém número, "
                        "bairro nem CEP — enviar qualquer um deles faz a busca voltar vazia "
                        "por formato, não por ausência. De 'Rua Serra de Bragança, 442, "
                        "Tatuapé, São Paulo - SP, 03318-000' envie só 'Rua Serra de Bragança'. "
                        "Ex. válidos: 'Avenida Brigadeiro Faria Lima', 'Campinas'."
                    ),
                },
                "data_inicio": {
                    "type": "string",
                    "description": "Data inicial YYYY-MM-DD. Converta expressões relativas ('hoje', 'ontem', 'essa semana') pra data real usando a data atual do contexto. Se omitido junto com data_fim, busca os ÚLTIMOS 31 DIAS.",
                },
                "data_fim": {
                    "type": "string",
                    "description": "Data final YYYY-MM-DD, inclusive. Se omitido, igual a data_inicio. A janela máxima por chamada é de 31 dias: períodos maiores são recortados para os 31 dias que terminam em data_fim e o retorno vem com janela_limitada=true — nesse caso faça chamadas sucessivas para cobrir o resto, e nunca responda 'em todo o período' com base em uma só.",
                },
                "velocidade_min": {
                    "type": "integer",
                    "description": "Filtra só passagens com velocidade igual ou acima desse valor em km/h (opcional, use para perguntas de excesso de velocidade)",
                },
                "placa": {
                    "type": "string",
                    "description": "Filtra por uma placa específica (opcional — omita para buscar na frota toda)",
                },
            },
            "required": [],
        },
        "triggers": [],
        "extrai_placa": False,
        "extrai_dias": False,
    },

    {
        "id": "cercas_veiculo",
        "layer": 1,
        "description": "Lista quais cercas virtuais estao aplicadas a um veiculo especifico",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veiculo"}
            },
            "required": ["placa"],
        },
        "triggers": ["cercas da placa", "cercas do veiculo", "quais cercas", "cerca aplicada"],
        "extrai_placa": True,
        "extrai_dias": False,
    },
    {
        "id": "eventos_cerca_periodo",
        "layer": 1,
        "description": "Lista eventos de entrada/saida de cerca virtual num periodo, filtrando por placa e/ou nome da cerca",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veiculo (opcional)"},
                "cerca_nome": {"type": "string", "description": "Nome da cerca (opcional, busca parcial)"},
                "dias": {"type": "integer", "description": "Dias a analisar, padrao 7"},
            },
            "required": [],
        },
        "triggers": ["eventos de cerca", "entrou na cerca", "saiu da cerca", "cerca na data", "historico de cerca"],
        "extrai_placa": False,
        "extrai_dias": True,
    },
    {
        "id": "veiculos_violaram_cerca",
        "layer": 1,
        "description": "Lista quais veiculos entraram ou sairam de uma cerca virtual especifica num periodo",
        "parameters": {
            "type": "object",
            "properties": {
                "cerca_nome": {"type": "string", "description": "Nome da cerca"},
                "dias": {"type": "integer", "description": "Dias a analisar, padrao 7"},
            },
            "required": ["cerca_nome"],
        },
        "triggers": ["veiculos que violaram cerca", "quem entrou na cerca", "quem saiu da cerca", "violacao de cerca"],
        "extrai_placa": False,
        "extrai_dias": True,
    },
    {
        "id": "veiculo_dentro_cerca_agora",
        "layer": 1,
        "description": "Mostra se um veiculo esta dentro ou fora de cada cerca aplicada a ele, no momento atual",
        "parameters": {
            "type": "object",
            "properties": {
                "placa": {"type": "string", "description": "Placa do veiculo"}
            },
            "required": ["placa"],
        },
        "triggers": ["esta dentro da cerca", "esta fora da cerca", "veiculo na cerca agora"],
        "extrai_placa": True,
        "extrai_dias": False,
    },
]

# Nota (2026-07-29): as chaves "layer", "triggers", "extrai_placa" e
# "extrai_dias" de cada entrada sao resto da cascata L0/L1/L2 removida em
# 15/07 — nada as le mais e elas NAO vao para o LLM (as_tools abaixo manda
# so id/description/parameters). Ficam por ora para nao mexer em 40 entradas
# num mesmo dia de deploy; limpeza registrada como pendencia.


def as_tools() -> list[dict]:
    """Catálogo no formato OpenAI tools para function calling (L1 e L2a)."""
    return [
        {
            "type": "function",
            "function": {
                "name": entry["id"],
                "description": entry["description"],
                "parameters": entry["parameters"],
            },
        }
        for entry in CATALOG
    ]


def get_by_id(function_id: str) -> dict | None:
    return next((e for e in CATALOG if e["id"] == function_id), None)
