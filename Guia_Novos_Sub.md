# MoviChat — Checklist de Onboarding de Novo Sub

> Versão 1.0 — 19/06/2026 | Para uso do administrador do sistema

---

## Antes de começar

Você vai precisar de:
- [ ] Nome da empresa (razão social ou nome de uso)
- [ ] Login único para a empresa (sem espaços, minúsculo — ex: `damasco`, `xyzlogistica`)
- [ ] WESO KEY da empresa — **opcional neste momento**, ver abaixo
- [ ] Contato do responsável (nome, e-mail, telefone) — opcional mas recomendado
- [ ] CNPJ — opcional

> 💡 **Os dados da empresa você não precisa pedir.** Eles já estão na WESO:
> `GET /Clientes/Consultar?cnpjcpf=<CNPJ>` devolve razão social, contato,
> telefone, endereço, situação e plano.
> 🚨 **A busca por NOME não existe.** Os parâmetros `nome`/`razaosocial` são
> aceitos e **ignorados** — devolvem a base inteira, sem erro. Quem confiar no
> filtro pega a empresa errada. Filtram de verdade só `cnpjcpf` e `cliente_id`;
> por nome, traga a lista toda e procure nela.

---

## 🚨 A WESO KEY ainda não chegou?

**Crie o Sub assim mesmo, ATIVO, e sem a chave.** Não crie inativo.

O Sub aparece no painel do Matriz com status **PENDENTE** — que é exatamente o
estado "criado, aguardando chave" — e você já pode validar o login e o painel
do cliente antes de a chave existir.

⚠️ **Nunca criar com `ativo=false`.** O login checa a empresa
(`routers/auth.py`) e recusa quem pertence a Sub inativo — com a **mesma
mensagem de senha errada**, porque a rota não entrega quais logins existem. O
resultado é senha correta batendo em 401 e ninguém entendendo por quê.
Aconteceu em 18/08, com o Interior Litoral.

**Nada sincroniza sem a chave, mesmo com o Sub ativo:** todo job de sync
seleciona `ativo = true AND weso_key IS NOT NULL` (`services/sync_service.py`).
O que trava a sincronização é a ausência da chave, não o `ativo`.

Quando a chave chegar: gravar a chave no cadastro do Sub. Ele entra sozinho no
ciclo de sync, sem nenhuma outra configuração.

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
Senha inicial:  empresa.190626
```

**Copie essas credenciais** usando o botão "Copiar" — elas não serão exibidas novamente.

---

## Passo 2 — Entender a senha gerada

A senha provisória é gerada automaticamente com a regra:

```
primeirapalavra(nome) em MINÚSCULA + "." + DDMMYY (data de criação)
```

| Nome da empresa | Senha gerada |
|----------------|-------------|
| Damasco Transportes | `damasco.190626` |
| XYZ Logística | `xyz.190626` |
| INTERIOR LITORAL | `interior.190626` |

🚨 **SEMPRE MINÚSCULA, desde 18/08.** Antes a regra copiava a caixa do nome
cadastrado, então a mesma empresa gerava `Interior.180826` ou
`interior.180826` conforme quem digitou o cadastro. Quem recebia a senha por
telefone errava a caixa e tomava 401 — sem mensagem que ajudasse.
⚠️ **Senhas criadas antes de 18/08 mantêm a caixa antiga**: estão hasheadas e
não há como reescrevê-las sem gerar senha nova.

> A senha é **provisória e deduzível** — a regra é pública e os dois
> ingredientes (nome e data de criação) aparecem no painel admin. Ela serve
> para o primeiro acesso e nada mais. Oriente o responsável do Sub a trocá-la
> em **Minha Conta → Alterar senha**.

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
