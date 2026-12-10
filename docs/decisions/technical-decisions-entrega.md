---
scope_type: phase
related_phases: [5]
status: decided
date: 2026-12-10
scope_description: "Fase 05: destino do enunciado quando o README for substituído, forma de citar o código na seção Garantias, ambiente de 'clone limpo' para os 15 passos, condução e registro da verificação final, e o comportamento da subida sem GOOGLE_API_KEY."
---

# Technical Decisions — Entrega e verificação final

_Subprojects in scope:_

- `./` — API FastAPI + ADK (único subprojeto). Não recebe funcionalidade nova. As decisões tratam do repositório entregue (README, CLAUDE.md, artefatos de processo) e da verificação. A única mudança de código possível é a checagem da chave na subida (TD-05). Repo-wide: TD-01 a TD-04.

**Herdado, não reaberto:** todas as decisões das Fases 01 a 04, ou seja, `fundacao`, `http-erros-concorrencia`, `sessoes-agentes` (topologia Option B, `gemini-3.5-flash-lite`, falha do modelo via plugin), `confirmacao` (retomada sem `ResumabilityConfig`, pendências derivadas dos eventos, 503 por lock) e `regulamento` (um capítulo por invocação). O README final **descreve** essas escolhas e seus motivos. Esta fase não as revisa.

**Fatos levantados no repositório (2026-12-10):**
- `pyproject.toml` fixa `google-adk==2.15.1`, e o `uv.lock` está versionado. Os scripts `aurora-api` e `aurora-restaurar` estão em `[project.scripts]`.
- `config.RAIZ` vem de `__file__`, não do cwd. Um clone em outra pasta usa o próprio `estado/` e o próprio `.env`. `estado/`, `.env` e `.venv/` estão no `.gitignore`.
- `aurora-api` escuta em `127.0.0.1:8000`. Um clone rodando ao mesmo tempo que a API de desenvolvimento disputa a porta.
- Arquivos de processo versionados que não fazem parte do produto: `PROXIMOS_PASSOS.md` (em boa parte obsoleto), `state.local.json`, `docs/`, `.claude/`, `.agents/` e `skills-lock.json`.
- O CLAUDE.md (§1), as skills (`implement`, `plan-build`, `research`, `decide`, `plan-pipeline`) e os documentos das fases tratam o "README" como **enunciado/fonte da verdade**. Depois da substituição, essas referências passam a apontar para um documento que não é mais o enunciado.
- `.claude/settings.json` nega `Read(./.env)` e `Read(./.env.*)`. Copiar o `.env` para um clone é possível sem ler o conteúdo, mas a cópia pode precisar ser feita pelo usuário (`! cp ...`).
- Chave ausente gera `ValueError: No API key was provided` na primeira chamada ao modelo, e `POST /mensagens` responde `500`. Chave inválida já vira `200` amigável pelo `PluginFalhaDoModelo`.

---

## TD-01: Destino do enunciado quando o README for substituído

**Scope:** Repo-wide

**Capability:** `README.md` substituído pelas seções Arquitetura (cada agente, responsabilidade, forma de acionamento e motivo), Garantias (para G1 a G5, arquivo e trecho de código que existem e por que não dependem do modelo) e Como rodar (pré-requisitos, variáveis do `.env`, comando de subida, comando de restauração e serviços externos, se houver).

**Context:** O entregável exige que o `README.md` substitua o enunciado. Só que o enunciado é a fonte da verdade citada pelo CLAUDE.md, pelas skills do pipeline e pelos `context.md`/planos das fases. Se ele desaparecer do repositório, essas referências ficam sem alvo, e qualquer trabalho futuro (inclusive a própria verificação desta fase) perde a referência dos 15 passos e dos critérios de aceite. Afeta README, CLAUDE.md e possivelmente skills: é um contrato entre vários arquivos.

**Options:**

### Option A: Descartar (só no histórico do Git e no repositório base)
- O README é sobrescrito, e o CLAUDE.md §1 passa a dizer que o enunciado está no repositório base (link) e no histórico (`git show <sha>:README.md`).
- **Pros:** nenhum arquivo duplicado, e o repositório entregue fica mais enxuto.
- **Cons:** CLAUDE.md, skills e docs de fase continuam dizendo "README" querendo dizer enunciado. Reler o enunciado passa a exigir `git show` ou rede, e é fácil um agente futuro validar contra o README final achando que é o enunciado.

### Option B: Mover para `docs/enunciado.md` e reescrever todas as referências
- O texto do enunciado vai para `docs/enunciado.md` sem alteração, e CLAUDE.md, skills e `project-plan.md` trocam "README" (no sentido de enunciado) por `docs/enunciado.md`.
- **Pros:** tudo fica coerente e explícito.
- **Cons:** é uma edição ampla em skills e docs históricos das fases (que registram o que valia na época). O risco de erro é alto e o diff fica grande na véspera da entrega.

### Option C: Mover para `docs/enunciado.md` e redirecionar só no CLAUDE.md
- Igual à B no arquivo, mas só o CLAUDE.md §1 (e a nota de formato do `project-plan.md`) ganha a regra "o enunciado original está em `docs/enunciado.md`; referências ao README como fonte da verdade em skills e docs de fase significam esse arquivo". Os docs históricos ficam intactos.
- **Pros:** a fonte da verdade continua no repositório com uma edição pequena. Os docs de fase não são reescritos, e o CLAUDE.md, que é carregado em toda sessão, resolve a ambiguidade.
- **Cons:** as skills continuam dizendo "README", e a tradução depende do CLAUDE.md estar no contexto (sempre está neste projeto).

**Recommendation:** Option C: mantém o enunciado acessível para a verificação desta fase e para qualquer revisão futura, com o menor diff possível, sem reescrever artefatos históricos.

**Decision:** C

---

## TD-02: Como a seção Garantias cita o código

**Scope:** Repo-wide

**Capability:** `README.md` substituído pelas seções Arquitetura (cada agente, responsabilidade, forma de acionamento e motivo), Garantias (para G1 a G5, arquivo e trecho de código que existem e por que não dependem do modelo) e Como rodar (pré-requisitos, variáveis do `.env`, comando de subida, comando de restauração e serviços externos, se houver).

**Context:** O passo 15 confere que a seção Garantias "aponta arquivos e trechos que existem no repositório". A forma de citar decide quanto a citação resiste a edições posteriores (inclusive a TD-05, que mexe em `api.py`) e como provar, antes da entrega, que cada trecho existe. Envolve README e código (`api.py`, `agent.py`, `tools.py`, `armazenamento.py`, `regulamento.py`).

**Options:**

### Option A: Caminho + símbolo + trecho literal, sem número de linha
- Cada garantia cita `arquivo`, o nome da função/constante (ex.: `_reserva_exige_confirmacao`, índice parcial `UNIQUE` no schema) e um bloco curto copiado do código, mais o "por que não depende do modelo".
- **Pros:** sobrevive a mudanças de linha. O avaliador acha o trecho com busca, e dá para conferir mecanicamente com `grep -F` de cada linha do bloco no arquivo citado.
- **Cons:** um trecho editado depois fica desatualizado em silêncio se a conferência não for refeita.

### Option B: `arquivo:linha` (ou intervalo) + trecho
- Igual à A, com os números de linha.
- **Pros:** o leitor cai direto na linha.
- **Cons:** qualquer edição acima do trecho quebra a referência. Exige recalcular as linhas a cada mudança, e a verificação precisa checar as duas coisas.

### Option C: Permalinks do GitHub (`blob/<sha>/arquivo#Lx-Ly`)
- Os links apontam para um commit fixo do fork público.
- **Pros:** clicáveis e imutáveis.
- **Cons:** dependem do fork publicado (push bloqueado até a entrega) e de um SHA anterior ao commit do próprio README. Um permalink para código antigo "existe" mesmo que o código atual seja diferente, o que esconde divergências, e não funcionam offline nem no clone.

**Recommendation:** Option A: é a única forma em que "o trecho existe" pode ser conferido por um comando simples (`grep -F`) no clone limpo da verificação final, e não quebra com mudanças de linha.

**Decision:** A

---

## TD-03: Ambiente do "clone limpo" da verificação final

**Scope:** Repo-wide

**Capability:** Transversal — covers: Os 15 passos do fluxo do avaliador executados de ponta a ponta com `curl` em clone limpo, incluindo reinício da API e a disputa simultânea, com o resultado registrado. / `uv sync --locked` sem erro, `git diff --stat dados/` vazio e nenhuma chave versionada.

**Context:** O passo 1 parte de um clone limpo do fork: `.env.example` vira `.env` com a chave, depois `uv sync`, restauração e subida. O diretório de trabalho atual tem `.venv/`, `estado/` com dados de teste das Fases 03/04 e um `.env` já pronto, então não reproduz essas condições. Um clone só enxerga o que foi **commitado**: README final e ajustes de código precisam estar em commit antes da rodada, e commits só acontecem quando o usuário pede.

**Options:**

### Option A: `git clone` local do HEAD numa pasta temporária
- `git clone <repo> <scratchpad>/aurora-clone`, cópia do `.env` (sem ler, ou feita pelo usuário com `! cp`), `uv sync --locked`, `aurora-restaurar`, `aurora-api`. A API de desenvolvimento fica parada para liberar a porta 8000. No fim, `git diff --stat dados/` e a busca por chave (`git log -p --all | grep -E 'AIza'`) rodam no clone.
- **Pros:** reproduz o passo 1 de verdade (sem `.venv/`, sem `estado/`, só arquivos versionados), não depende de push, e qualquer correção volta ao repositório principal e gera um novo clone.
- **Cons:** exige commit antes da rodada (pausa para o usuário autorizar) e o `.env` fica temporariamente numa segunda pasta, que precisa ser apagado no fim.

### Option B: Clone do fork público no GitHub
- O usuário faz o push na `main` do fork, e a verificação clona a URL pública.
- **Pros:** é exatamente o que o avaliador fará, e prova que o fork está público e completo.
- **Cons:** `git push` está bloqueado (só o usuário faz). Cada correção exige outro push, e um erro descoberto aqui já está publicado.

### Option C: Diretório de trabalho atual, após "limpar"
- Restaurar, parar a API e conferir `git status` limpo, sem clonar.
- **Pros:** zero preparação.
- **Cons:** não é clone limpo: `.venv/` e `sessoes.db` antigos continuam lá, e arquivos ignorados ou não versionados podem mascarar falta de arquivo no Git. Apagar `estado/` para simular exige autorização (comando perigoso).

**Recommendation:** Option A para a rodada completa dos 15 passos, seguida de uma checagem curta do passo 1 na Option B (clone do fork, `uv sync --locked`, restauração, os dois `GET` do passo 1) feita depois do push do usuário. Assim os erros aparecem antes de publicar, e o que foi publicado também fica conferido.

**Decision:** B. Eu vou fazer o `git push` e o avaliador vai fazer o fork do repo publico e ele vai estar limpo. Não precisamos nos preocupar em limpar o projeto atual com .venv, .env, etc. Não teremos problemas quanto a isso.

**Libraries:** —

**Revisions:**
- 2026-12-10 — Local de cada verificação (AMB-1). (a) A rodada completa dos 15 passos roda no diretório de trabalho atual, depois de `uv run aurora-restaurar`, **antes** do push. (b) Depois do push do usuário, um clone do fork público (pasta temporária, `.env` copiado pelo usuário com `! cp` se a permissão bloquear) confere o passo 1: `uv sync --locked`, `uv run aurora-restaurar`, `uv run aurora-api`, `GET /apartamentos/101/reservas` com `RSV-1377` e `GET /apartamentos/302/visitantes` com Marina Duarte. Também roda ali `git diff --stat dados/` contra o repositório base e a busca por chave no histórico (`git log -p --all` filtrado pelo padrão `AIza`, sem imprimir trechos). (c) A API de desenvolvimento fica parada enquanto a do clone usa a porta 8000. Rationale: A Option B decidida não dizia onde roda a rodada completa; rodar antes do push mostra as falhas antes de publicar, e o clone do fork prova o que foi publicado.
- 2026-12-10 — Sequência obrigatória da fase (DG-1): (1) mudança de código da TD-05; (2) `docs/enunciado.md` + CLAUDE.md (TD-01) e README final com os trechos literais (TD-02); (3) conferência dos trechos com `grep -F`; (4) rodada completa dos 15 passos no diretório atual (TD-04); (5) commit, quando o usuário pedir; (6) `git push` feito pelo usuário; (7) checagem no clone do fork (item b acima). Qualquer correção depois de (3) refaz (3) e os passos afetados de (4); depois de (6), exige novo commit, novo push e nova checagem (7). Rationale: Ordem entre código, README e publicação não estava registrada e o `/plan-build` precisa dela para ordenar os SIs.
- 2026-12-10 — Referência da checagem de `dados/` (AMB-2), substituindo "contra o repositório base" do item (b) da revisão AMB-1. A referência é o commit do enunciado `be87e1d` ("chore: enunciado e dados do desafio", o único commit que tocou `dados/`), escrito como hash fixo. Comando literal: `git diff --stat be87e1d HEAD -- dados/`, e saída vazia = ok. Roda (i) no diretório de trabalho atual antes do commit (etapa 5), junto com `git diff --stat dados/` para pegar mudanças não commitadas, e (ii) no clone do fork na etapa (7). Qualquer saída não vazia é registrada como falha no `progress.md`. Rationale: Num clone novo, `git diff --stat dados/` sem referência compara com o próprio HEAD e sai sempre vazio; comparar com o commit do enunciado prova que `dados/` não mudou em nenhum commit.
- 2026-12-10 — Simplificação: sem clone do fork, substituindo o item (b) da revisão AMB-1, as etapas (7) do DG-1 e o item (ii) da AMB-2. A verificação inteira (15 passos e checagens de repositório) roda no repositório atual, depois de `uv run aurora-restaurar`. Não há clone local nem do fork, nem cópia do `.env`. O risco de faltar no commit um arquivo usado pelo código é coberto antes do commit com `git ls-files --others --exclude-standard` (nada em `src/`). A sequência termina em (6) `git push` pelo usuário, que confere no GitHub que o repositório está público e que a `main` mostra o README final. Rationale: Decisão do usuário de simplificar a última etapa; o histórico é o mesmo do repositório publicado, então as checagens de `dados/` e de chave feitas aqui valem para ele.

---

## TD-04: Condução e registro dos 15 passos

**Scope:** Repo-wide

**Capability:** Os 15 passos do fluxo do avaliador executados de ponta a ponta com `curl` em clone limpo, incluindo reinício da API e a disputa simultânea, com o resultado registrado.

**Context:** O modelo não é determinístico. O avaliador "pode variar a redação e responder perguntas do assistente", e um passo pode exigir uma mensagem extra (ex.: o assistente pede confirmação da data). As Fases 02 a 04 verificaram os passos em partes. Esta é a primeira rodada contínua em S1, do passo 2 ao 13, com reinício no meio. Também está pendente a disputa do passo 14 com a **ordem inversa** dos `curl` (só o 101 saindo primeiro foi testado). Depende da TD-03.

**Options:**

### Option A: Passo a passo com funções auxiliares não versionadas
- Funções de shell/Python no scratchpad (criar sessão, enviar mensagem, aprovar/negar, contar eventos, procurar `RSV-4821`/`Marina Duarte`/`302` isolado e capítulos do regulamento nos eventos) são chamadas passo a passo. A cada passo, a resposta é lida e, se o assistente fizer uma pergunta, ela é respondida como faria o avaliador. O resultado vai para `docs/phases/phase-05-entrega/progress.md` numa tabela passo → verificação → evidência.
- **Pros:** acompanha o comportamento real do modelo, igual ao avaliador. As checagens repetitivas (vazamentos, contagem de eventos, G4) continuam mecânicas, e nada entra no repositório entregue.
- **Cons:** é mais lento e depende de quem conduz. A rodada não é reproduzível com um comando.

### Option B: Script versionado (`scripts/fluxo-avaliador.sh`) com asserções
- Um script roda os 15 passos em sequência e falha no primeiro desvio.
- **Pros:** reproduzível, e o avaliador poderia usá-lo.
- **Cons:** é frágil diante de respostas variáveis (pergunta do assistente, pendência duplicada). Fica próximo de "testes automatizados" (fora de escopo) e adiciona ao repositório entregue algo que precisa funcionar sempre.

### Option C: Script não versionado de uma tacada, com intervenção manual quando travar
- Igual à B, mas no scratchpad. Quando um passo falha por variação do modelo, a rodada continua à mão.
- **Pros:** é rápido quando o modelo coopera.
- **Cons:** misturar execução automática e manual no meio da S1 complica o registro e a contagem de eventos dos passos 12 e 13.

**Recommendation:** Option A, com duas rodadas extras do passo 14 no fim (ordem inversa: o 201 dispara primeiro; datas distintas como 2030-05-18/25), para fechar a pendência da ordem. Se um passo falhar, a falha é registrada como falha, e a entrega só é dada como completa quando a rodada inteira passar.

**Decision:** A. Eu posso reproduzir o passo a passo do avaliador manualmente, mas se voce conseguir criar um scratchpad em python para testar também, vai ser ótimo.

**Libraries:** —

**Revisions:**
- 2026-12-10 — Apoio por script e ordem inversa do passo 14 (IC-1). (a) Um script Python no scratchpad (fora do repositório, só biblioteca padrão) executa os passos via HTTP em `localhost:8000` com as checagens mecânicas: ausência de `RSV-4821`, `Marina Duarte` e do número `302` isolado nas respostas/eventos onde o passo pede; capítulos do regulamento presentes nos eventos (esperado só `IV` depois do passo 12); contagem de eventos de S1 antes e depois do reinício; reservas/visitantes pelas rotas de verificação. Ele para e mostra a resposta quando o assistente faz uma pergunta, que é respondida como faria o avaliador. O reinício do passo 13 é feito à mão (`kill -INT` no PID da API). O usuário pode repetir os passos manualmente com `curl`. (b) Ficam mantidas as duas rodadas extras do passo 14 em ordem inversa (o 201 dispara primeiro), em datas distintas (ex.: 2030-05-18 e 2030-05-25), depois da rodada oficial. (c) O resultado vai para `docs/phases/phase-05-entrega/progress.md` numa tabela passo → verificação → evidência; falha é registrada como falha. Rationale: A decisão acrescentou o script Python opcional, que não estava na recomendação registrada.
- 2026-12-10 — Simplificação, substituindo os itens (a) e (b) da revisão IC-1. (a) Sem script de apoio: o usuário sobe a API no próprio terminal e roda os passos com `curl` (inclusive o Ctrl+C do passo 13), informando os `session_id`, os status e as respostas. Claude não chama o modelo durante a rodada e faz só as checagens de leitura (`GET` em eventos e rotas de verificação): `RSV-4821`/`Marina Duarte` nos eventos, `302` isolado, capítulos do regulamento nos eventos, contagem e `cmp` antes/depois do reinício. (b) As rodadas extras do passo 14 em ordem inversa saem do plano: a exclusividade vem do índice `UNIQUE` parcial, simétrico entre apartamentos. Repetir o passo 14 uma vez em outra data fica opcional. O item (c) (registro no `progress.md`) continua. Rationale: Decisão do usuário: reproduzir o fluxo à mão é o mais fiel ao avaliador, gasta menos cota do Gemini e dispensa ferramenta extra.

---

## TD-05: Subida sem `GOOGLE_API_KEY`

**Scope:** Backend

**Capability:** Transversal — covers: `README.md` substituído pelas seções Arquitetura (…), Garantias (…) e Como rodar (pré-requisitos, variáveis do `.env`, comando de subida, comando de restauração e serviços externos, se houver). / Os 15 passos do fluxo do avaliador executados de ponta a ponta com `curl` em clone limpo, incluindo reinício da API e a disputa simultânea, com o resultado registrado.

**Context:** No passo 1, o avaliador copia o `.env.example` e preenche a chave. Se esquecer, ou se o nome da variável estiver errado, hoje a API sobe normalmente e o primeiro `POST /mensagens` devolve `500` (`ValueError`, que não é `APIError`). É a pendência aberta em `PROXIMOS_PASSOS.md`. A seção "Como rodar" precisa descrever o comportamento escolhido. Envolve `api.py` (`main`), README e `.env.example`.

**Options:**

### Option A: Manter o `500` e documentar
- Nenhuma mudança de código. O "Como rodar" avisa que sem chave as mensagens falham.
- **Pros:** zero código na fase de entrega, e nenhum risco de regressão.
- **Cons:** o erro aparece tarde, com traceback no log do servidor e `500` no cliente, longe da causa.

### Option B: Falhar cedo na subida
- `aurora-api`, depois de `carregar_env()`, confere se `GOOGLE_API_KEY` está definida e não vazia. Se não estiver, imprime uma mensagem clara (sem valor) e sai com código 1, no mesmo padrão do `aurora-restaurar` com lock. A validade da chave não é testada.
- **Pros:** a falha aparece no passo 1, antes de qualquer sessão, com a causa explícita. São poucas linhas, sem mudança no contrato da API.
- **Cons:** é uma mudança de código na fase de entrega (exige refazer a subida e conferir que os trechos citados no README continuam iguais). Impede subir a API só para as rotas de verificação sem chave.

### Option C: Tratar na rota (`200` amigável ou `503`)
- O `ValueError` de chave ausente vira a mesma resposta da chave inválida (`200` "instabilidade") ou `503`.
- **Pros:** é consistente com o tratamento da chave inválida, e o cliente nunca vê `500`.
- **Cons:** esconde um erro de configuração atrás de uma mensagem de instabilidade. O avaliador pode achar que é o Gemini e insistir, e capturar `ValueError` genérico na rota pode mascarar outros erros.

**Recommendation:** Option B: erro de configuração deve aparecer na hora de configurar. A mudança é pequena e isolada em `main()`, e o "Como rodar" passa a dizer exatamente o que acontece sem a chave. Se a prioridade for não tocar em código na entrega, a Option A é aceitável, já que o `500` não viola nenhum ponto do contrato.

**Decision:** B

**Libraries:** —

**Revisions:**
- 2026-12-10 — Ajuste de configuração, não funcionalidade nova (IC-2). Comportamento literal: em `main()` de `src/aurora/api.py`, logo depois de `config.carregar_env()`, se `os.environ.get("GOOGLE_API_KEY", "").strip()` for vazio, imprime em stderr uma mensagem clara em pt-BR (ex.: "GOOGLE_API_KEY não definida: copie .env.example para .env e preencha a chave do Google AI Studio") sem nenhum valor de variável e encerra com código 1, sem traceback (mesmo padrão do `aurora-restaurar` com lock). Só presença/não vazio: a validade da chave continua tratada pelo plugin (`200` amigável). `aurora-restaurar` não muda. O contrato da API não muda. Rationale: Confirmado como ajuste de configuração; o escopo da fase exclui funcionalidades novas, não correções de configuração.

---

## Decisions Summary

| ID | Scope | Decision | Recommendation | Choice |
|----|-------|----------|---------------|--------|
| TD-01 | Repo-wide | Destino do enunciado quando o README for substituído | Option C: `docs/enunciado.md` + redirecionamento só no CLAUDE.md | C |
| TD-02 | Repo-wide | Como a seção Garantias cita o código | Option A: caminho + símbolo + trecho literal, conferido com `grep -F` | A |
| TD-03 | Repo-wide | Ambiente do "clone limpo" da verificação final | Option A: clone local do HEAD, mais checagem curta do passo 1 no fork após o push | B |
| TD-04 | Repo-wide | Condução e registro dos 15 passos | Option A: passo a passo com auxiliares no scratchpad, registro em `progress.md`, passo 14 também em ordem inversa | A |
| TD-05 | Backend | Subida sem `GOOGLE_API_KEY` | Option B: `aurora-api` falha cedo com mensagem clara | B |
