# MoviChat — Checklist de Onboarding de Novo Sub

> Versão 1.0 — 19/06/2026 | Para uso do administrador do sistema

---

## Antes de começar

Você vai precisar de:
- [ ] Nome da empresa (razão social ou nome de uso)
- [ ] Login único para a empresa (sem espaços, minúsculo — ex: `damasco`, `xyzlogistica`)
- [ ] WESO KEY da empresa (obtida no painel WESO da empresa)
- [ ] Contato do responsável (nome, e-mail, telefone) — opcional mas recomendado
- [ ] CNPJ — opcional

---

## Passo 1 — Criar o Sub no painel Admin

1. Acesse o painel admin: `/admin/clientes`
2. Clique em **Novo Cliente**
3. Preencha os campos:
   - **Nome**: nome da empresa
   - **Login**: identificador único (sem espaços, sem caracteres especiais)
   - **WESO KEY**: chave de API do sistema de rastreamento
   - **Razão Social, CNPJ, contato**: opcional, mas recomendado para controle
   - **plano_llm**: campo legado, sem efeito desde 15/07/2026 — pode deixar em branco/default. Todo Sub novo já entra automaticamente no pipeline único DeepSeek com catálogo completo, sem precisar setar nada. Ver `MOVICHAT.md` → "Arquitetura LLM — pipeline único DeepSeek + tool calling".
4. Marque **"Iniciar batch histórico (30 dias)"** se quiser que o sistema busque o histórico imediatamente
5. Clique em **Salvar**

Após salvar, um modal exibirá as credenciais do owner:

```
Login:          empresaxyz
Senha inicial:  Empresa.190626
```

**Copie essas credenciais** usando o botão "Copiar" — elas não serão exibidas novamente.

---

## Passo 2 — Entender a senha gerada

A senha provisória é gerada automaticamente com a regra:

```
PrimeiraPalavra(nome) + "." + DDMMYY (data de criação)
```

| Nome da empresa | Senha gerada |
|----------------|-------------|
| Damasco Transportes | `Damasco.190626` |
| XYZ Logística | `XYZ.190626` |
| João Silva & Cia | `João.190626` |

> A senha é **provisória**. Oriente o responsável do Sub a trocá-la no primeiro acesso em **Minha Conta → Alterar senha**.

---

## Passo 3 — Comunicar o acesso ao cliente

Envie ao responsável do Sub:

---

**Modelo de mensagem:**

> Olá, [Nome do responsável],
>
> O acesso à plataforma MoviChat da [Nome da empresa] está disponível.
>
> **Link:** [URL do sistema]
> **Login:** [login]
> **Senha inicial:** [senha gerada]
>
> No primeiro acesso, recomendamos trocar a senha em **Minha Conta → Alterar senha**.
>
> Qualquer dúvida, estamos à disposição.

---

## Passo 4 — Aguardar o batch (se solicitado)

Se marcou "Iniciar batch histórico":
- O sistema buscará dados dos **últimos 30 dias** do rastreamento em background
- O tempo varia conforme o volume de veículos (em geral, alguns minutos)
- Os dados ficam disponíveis assim que o batch termina

Se não marcou: os dados começarão a aparecer a partir do próximo ciclo automático:
- **12h00 BRT** — primeiro batch do dia
- **20h00 BRT** — segundo batch do dia
- **00h00 BRT** — fechamento completo do dia anterior

---

## Passo 5 — Validar no painel

Faça login como o Sub para verificar:
- [ ] Painel abre sem erros
- [ ] Seção **Veículos** exibe a frota (ou mensagem de "aguardando sincronização" se o batch ainda não rodou)
- [ ] Seção **Relatórios** carrega sem erros
- [ ] Chat IA responde corretamente

---

## Após o onboarding — boas práticas

**Orientar o owner a:**
- Trocar a senha provisória no primeiro acesso
- Cadastrar os demais operadores em **Minha Conta → Gerenciar usuários** (máximo 5 operadores + 1 owner)
- Cadastrar os nomes dos motoristas em **Minha Conta → Motoristas** (se o rastreador suporta RFID/iButton)

**Acompanhar nas primeiras 24h:**
- Verificar se os dados de posições estão chegando normalmente
- Checar eventos e alertas para identificar possíveis problemas de configuração no rastreador

---

## Troubleshooting rápido

| Problema | O que fazer |
|----------|-------------|
| Sub criado mas sem veículos | Aguardar batch ou verificar se a WESO KEY está correta |
| Owner não consegue logar | Confirmar login e senha — login é case-sensitive |
| Exportações não baixam | Orientar a usar os botões XLSX/PDF, não copiar links |
| Dados históricos não aparecem | Verificar se batch=true foi marcado; se não, disparar manualmente no painel admin |

---

## Referências

- [Guia do Usuário](Guia_Diretorio.md) — entregar ao responsável do Sub como manual de uso
- [Guia Administrativo](Guia_MoviChat_Matriz.md) — referência completa do sistema para administradores
