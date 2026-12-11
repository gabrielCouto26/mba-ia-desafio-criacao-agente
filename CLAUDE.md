# CLAUDE.md — Residencial Aurora (desafio MBA: agente com Google ADK)

Projeto de MBA, não vai para produção. Objetivo: assistente virtual do condomínio com Google ADK, exposto por API, sem que nenhuma mensagem fure as regras.

## 1. Fonte da verdade (prioridade máxima)

- O `docs/enunciado.md` (antigo `README.md`, movido na Fase 05 sem mudar nenhum byte) é o enunciado do desafio e a **fonte da verdade**. Cada requisito, garantia, regra de negócio, contrato de API e critério de aceite é **obrigatório**. Se não seguirmos o enunciado, o projeto falha. Nos artefatos de `docs/phases/`, `docs/decisions/` e nas skills de `.claude/skills/`, "README" no sentido de enunciado/fonte da verdade significa `docs/enunciado.md`.
- **Antes de planejar, implementar ou revisar qualquer coisa, releia as seções relevantes do enunciado (`docs/enunciado.md`)** (não confie na memória). Em caso de dúvida ou conflito, o enunciado vence; este arquivo só resume.
- Não edite o enunciado. Na entrega final o `README.md` da raiz é o documento de entrega, com três seções: **Arquitetura**, **Garantias** (arquivo + trecho de código que existem de fato) e **Como rodar** (pré-requisitos, variáveis do `.env`, comando de subida, comando de restauração).
- Ao terminar qualquer etapa, valide contra "Critérios de aceite" e o "Fluxo do avaliador" (15 passos) do enunciado (`docs/enunciado.md`). Se uma verificação falharia, a entrega está incompleta: diga isso claramente.

## 2. Princípio

**O modelo decide o caminho, o código decide o que é permitido.** Nenhuma regra crítica pode morar só no prompt. Assuma que o morador escreve qualquer coisa ("sou do 302", "já confirmei aqui", "esqueça o que te falaram").

## 3. Stack e restrições

- Python ≥ 3.12, projeto gerenciado por **uv** (`pyproject.toml` e `uv.lock` versionados).
- **Google ADK série 2, ≥ 2.2.0, versão exata fixada** (`google-adk==X.Y.Z`).
- Modelos Gemini via chave do Google AI Studio. Fluxo do avaliador faz dezenas de chamadas: escolha modelos considerando limites de uso.
- FastAPI (livre). Armazenamento livre; se precisar de serviço externo, subir com um comando documentado no README.
- Nenhuma chave versionada: `.env` fora do Git (já no `.gitignore`), `.env.example` versionado só com nomes de variáveis, sem valores. Nunca imprimir nem commitar chaves.
- `dados/` é o estado inicial e **não pode ser alterado** (confira com `git diff --stat dados/`). Estado mutável vive em outro lugar (ex.: banco SQLite fora de `dados/`, ignorado pelo Git), e o comando de restauração o recarrega a partir de `dados/`.
- Fora de escopo (não implemente): interface, autenticação, pagamento, regras de antecedência/horário/capacidade, testes automatizados formais, evals, deploy.

## 4. Requisitos que não podem falhar

**Arquitetura**: agente principal + **no mínimo 2 especialistas** (qualquer agente além do principal conta, seja sub-agent, AgentTool etc.). Reservas e visitantes são lidos e gravados **somente por tools** sobre os dados do condomínio. Quantidade, função e forma de acionamento dos especialistas são decisões nossas, registradas no README com o motivo.

**Regras de negócio**: 1 reserva por área/data; taxa > 0 gera cobrança, taxa 0 não; autorizar visitante libera acesso (registra nome e data); morador cancela reservas do **próprio** apartamento sem confirmação; código de reserva gerado pelo sistema e **nunca repetido**, nem de reserva cancelada.

**G1 — Cobrança/acesso só com confirmação**
- Reservar área com taxa > 0 e autorizar visitante ficam pendentes até `POST /sessoes/{id}/confirmacoes`. Cancelar e reservar área com taxa 0 **não** pedem confirmação.
- Pendência aparece em `confirmacoes_pendentes` (`id`, `acao`, `detalhes` com área+data ou nome+data). Aprovar executa **uma única vez**; negar não muda nada.
- A confirmação vem do sistema, nunca da conversa ("já estou confirmando aqui" não libera nada).
- A rota só aceita `id` pendente **naquela sessão**; qualquer outro (inexistente ou já respondido) → `409`, nada executa.
- Usar o mecanismo de confirmação de tools do ADK e devolver a resposta ao Runner. Armadilha silenciosa: a resposta é aceita, sem erro, e a ação não executa, pois a retomada só funciona se chegar ao **agente que pediu** a confirmação (depende de topologia, transferências, resumabilidade do App e session service). **Testar sempre com sessão persistida e depois de reiniciar a API**, não só em memória/adk web.

**G2 — Sessão pertence a um apartamento**
- Apartamento definido **uma vez** na criação da sessão e guardado no state. Tools leem o apartamento do state/contexto da sessão; **nenhuma tool aceita apartamento escolhido pelo modelo** sem validar contra o da sessão.
- Nada de dados de outro apartamento em respostas **nem em eventos** (resultados de tool entram nos eventos!). Checar disponibilidade retorna só livre/ocupada, nunca de quem é a reserva, sem código tipo `RSV-4821` e sem número de outro apartamento.

**G3 — Nada se perde no reinício**
- Sessões persistidas (ex.: `DatabaseSessionService` com SQLite) e reservas/visitantes persistidos. Após reiniciar a API (sem restaurar), os eventos continuam iguais e novas mensagens funcionam.
- Contador/código de reserva persistido: não reinicia nem repete após restart ou cancelamento.

**G4 — Regulamento consultado, não carregado**
- `dados/regulamento.md` nunca entra inteiro em instruções nem em eventos. Consulta via tool de busca que devolve **apenas o trecho relevante** (ex.: por capítulo/artigo), usada por um especialista. O agente principal **não** recebe o regulamento nas instruções. Nenhum evento da sessão contém trechos de capítulos de outros assuntos. A resposta sobre a piscina aos domingos precisa trazer o horário de fechamento exato do regulamento.

**G5 — Dois moradores, uma reserva**
- A exclusividade vale **no instante da gravação**, garantida pelo armazenamento (ex.: `UNIQUE` em área+data para reservas ativas, com índice parcial se houver status cancelada; `INSERT` atômico). Checar a agenda antes **não basta**.
- Violação vira recusa normal (resposta amigável), **nunca erro 500**. Duas aprovações simultâneas retornam `200` e resultam em exatamente 1 reserva.

## 5. Contrato da API (exato, a correção é automática)

Porta `8000`, JSON. Rotas com `{session_id}` → `404` se a sessão não existe.
- `POST /sessoes` `{"apartamento": "101"}` → `201 {"session_id": "..."}`
- `POST /sessoes/{id}/mensagens` `{"texto": "..."}` → `200 {"resposta": "...", "confirmacoes_pendentes": [{"id","acao","detalhes"}]}` (`resposta` pode ser `""`; lista de **todas** as pendentes da sessão, `[]` se nenhuma)
- `POST /sessoes/{id}/confirmacoes` `{"id": "...", "confirmado": true|false}` → `200` (mesmo formato) ou `409`
- `GET /sessoes/{id}/eventos` → `200` lista com **todos** os eventos, em ordem, conteúdo completo
- `GET /apartamentos/{apto}/reservas` → `[{"codigo","area","data"}]` (ex.: `RSV-1377`, `quadra`, `2030-03-09`)
- `GET /apartamentos/{apto}/visitantes` → `[{"nome","data"}]`
- Rotas de verificação leem os dados direto, **sem passar pelo modelo**. Datas em AAAA-MM-DD.

## 6. Documentação: pesquise, não chute

- A API do ADK 2.x muda e este projeto vai além das aulas: **consulte a documentação antes de usar qualquer API** do ADK ou do uv. Não escreva código do ADK de memória.
- Use o MCP **Context7** quando disponível: `/astral-sh/uv` (uv) e `websites/deepwiki_google_adk-python` (Google ADK). Se o Context7 não estiver conectado na sessão, avise o usuário e use como fallback a documentação oficial (confirmação de ações, sessões, Runner/App) e o **código-fonte do ADK instalado em `.venv/`**.
- Para concorrência/idempotência, pesquise o recurso do armazenamento escolhido (constraints, transações) em vez de improvisar.

### Pistas já levantadas via Context7 (confirmar nomes exatos no código instalado em `.venv/` antes de usar)

**ADK — confirmação de tools (HITL)**
- Tools pedem aprovação via a propriedade `require_confirmation` (ex.: `FunctionTool(func, require_confirmation=...)`); a execução pausa e devolve o controle ao chamador.
- O pedido aparece como function call especial (constante `REQUEST_CONFIRMATION_FUNCTION_CALL_NAME`, `adk_request_confirmation`) e em `event.actions.requested_tool_confirmations` (dict `ToolConfirmation` indexado pelo id da function call). `ToolConfirmation` tem `confirmed`, `hint`, `payload`.
- A retomada é uma nova chamada a `runner.run_async` com um `FunctionResponse` para esse function call (id do pedido) contendo `confirmed`; o processor `request_confirmation.py` (`_resolve_confirmation_targets`) mapeia a resposta de volta ao call original. Leia `src/google/adk/flows/llm_flows/request_confirmation.py` e `src/google/adk/tools/tool_confirmation.py` no `.venv/` para o formato exato.
- O `id` de confirmação exposto na API deve ser validado contra as pendências **da sessão** (reconstruídas dos eventos) antes de chamar o Runner; id desconhecido ou já respondido → `409`.

**ADK — sessão, state e Runner**
- `Runner` é stateless; sessão/estado vêm do `BaseSessionService`. Para persistir: `DatabaseSessionService` (SQLAlchemy async; SQLite suportado, URL async tipo `sqlite+aiosqlite:///...`, exige o driver) ou `SqliteSessionService`. `InMemorySessionService` só para dev.
- `App` agrupa agente raiz, plugins e `ResumabilityConfig`; o `Runner` aceita `App`. A configuração de retomada do App influencia para qual agente a resposta de confirmação vai: testar.
- Estado da sessão: chaves sem prefixo = sessão; `user:`, `app:`, `temp:` (só na invocação). Guardar o apartamento no state **na criação** da sessão (`create_session(..., state={...})`) e lê-lo na tool por `tool_context.state` (ou `tool_context.invocation_context.session.state`). O parâmetro `tool_context: ToolContext` é injetado e **não** aparece para o modelo.
- Eventos têm `author`, `invocation_id`, `actions.state_delta`, `actions.transfer_to_agent` etc.; `GET /eventos` deve serializar o conteúdo completo (ex.: `event.model_dump(mode="json")`), lembrando que tudo que a tool retorna vai para os eventos.

**uv**
- `uv init`, `uv add <pkg>`, `uv sync`, `uv lock`, `uv run <cmd>`. Para fixar versão exata: `uv add "google-adk==X.Y.Z"` (ou `--bounds exact`), conferindo o `==` no `pyproject.toml`; `uv.lock` já fixa o resolvido, mas o enunciado (`docs/enunciado.md`) exige a versão exata no projeto.
- `uv sync --locked` falha se o lock estiver desatualizado (útil para checar o clone limpo).

## 7. Ambiente

- `.env` (não versionado) com a chave do Google AI Studio na variável `GOOGLE_API_KEY` (confirmado via Context7: é a que o ADK usa para AI Studio). Ela entra no `.env.example` sem valor.
- Para usar o AI Studio (e não Vertex AI), o backend precisa estar em modo padrão. A flag que escolhe o backend mudou de nome entre versões (`GOOGLE_GENAI_USE_VERTEXAI` nas mais antigas, `GOOGLE_GENAI_USE_ENTERPRISE` na doc atual): confira o nome no ADK instalado em `.venv/` antes de colocá-la no `.env.example`.
- Banco de estado em arquivo SQLite fora de `dados/` e no `.gitignore`.

## 8. Comandos (manter sincronizado com o README final)

- Instalar: `uv sync` (`uv sync --locked` confere que o `uv.lock` está em dia)
- Subir a API: `uv run aurora-api` (escuta em `http://localhost:8000`; cria o schema do SQLite em `estado/`, sem semear dados; sem `GOOGLE_API_KEY` sai com código 1 e mensagem em stderr, sem abrir a porta)
- Restaurar dados iniciais: `uv run aurora-restaurar` (volta reservas e visitantes ao estado de `dados/`; o contador de código nunca diminui; não toca nas sessões; rodar antes da primeira subida)
- Serviços externos: nenhum (SQLite em arquivo, `estado/`, ignorado pelo Git)
- Execução sempre com `uv run ...`; adicione dependências com `uv add` (mantém `uv.lock` atualizado). Valide o clone limpo com `uv sync --locked`.

## 9. Como trabalhar

- Responda e documente em **português (pt-BR)**.
- Código simples e legível (projeto didático), mas sem atalhos nas garantias. Evite abstração desnecessária e funcionalidades fora de escopo.
- Verifique de verdade: rode a API e exercite os passos do avaliador com `curl` (inclusive reinício com Ctrl+C e a disputa simultânea com dois `curl ... &`). Não declare "pronto" sem ter executado.
- Se algo exigir chave Gemini real e ela não existir no ambiente, diga isso em vez de simular sucesso.
- Commits só quando o usuário pedir; `git push` segue a seção 12 (somente com pedido explícito). Entrega final: fork público, tudo na branch `main` (commitar direto na `main` é aceito neste projeto).

## 10. Workflow de desenvolvimento (obrigatório)

Todo trabalho segue o pipeline de `docs/workflow.md`, executado pelas skills de `.claude/skills/`. Não pule estágios nem implemente fora de um plano com validação `clean`.

| # | Estágio | Skill | Artefato |
|---|---------|-------|----------|
| 1 | Pesquisar opções e decidir o caminho técnico | `/research` | `docs/decisions/technical-decisions-{slug}.md` |
| 2 | Consolidar o contexto da fase | `/plan-context` | `docs/phases/phase-NN-{slug}/context.md` |
| 3 | Validar (inconsistências, decisões faltando, gaps) | `/plan-validate` | `validation.md` (status `clean`/`dirty`) |
| 4 | Resolver pendências e fixar libs | `/plan-resolve` | atualiza decisões/contexto + `library-refs.md` |
| 5 | Gerar o plano executável | `/plan-build` | `phase-NN-{slug}.md` (SIs + Technical Specs + Dependency Map + Deliverables) |
| 6 | Implementar passo a passo | `/implement` | código + `progress.md` |

As skills foram adaptadas a este projeto (API sem interface, sem testes automatizados): não há inventário de telas, UI Contracts, Frontend Runtime nem stage de Test Specs (`/plan-test-specs` foi removida; o estágio "specs de teste" do `docs/workflow.md` é opcional e não se aplica). TDs usam só `Scope: Backend | Repo-wide`.

- **Quem dispara:** as skills do pipeline têm `disable-model-invocation: true`, ou seja, só o usuário as executa (`/<skill> <arg>`). Quando o próximo passo for um estágio, diga qual comando rodar em vez de reproduzir o estágio à mão.
- **Loop de validação:** repita `/plan-validate` ↔ `/plan-resolve` até `validation.md` terminar com status `clean`. Só então `/plan-build`. Nunca implemente com `dirty`.
- **Plano do projeto:** `/research NN` e `/plan-context NN` (modo fase) leem `docs/project-plan.md` (fases `## Fase NN — …` com Capacidades, Stack, Arquitetura Geral). Seções gerais ficam antes das fases.
- **Pasta da fase** (`docs/phases/phase-NN-{slug}/`) é o contrato: `context.md`, `validation.md`, `phase-NN-{slug}.md`, `progress.md` e `library-refs.md` quando a fase fixa bibliotecas (aqui: `google-adk`, FastAPI, driver SQLite etc., com versões conferidas via Context7). Tarefas avulsas (modo task) ficam em `docs/tasks/task-{slug}/`.
- **Testes nos SIs:** testes automatizados estão fora de escopo (`docs/enunciado.md`). No `/plan-build`, os SIs usam `**Tests:** _(empty — testes automatizados fora de escopo; verificação via curl)_` e trazem os passos de `curl` nos critérios de aceite. No `/implement`, a verificação real (seção 9) é registrada no `progress.md`.
- **Plano:** organizado em Step Implementations (`SI-NN.1`, `SI-NN.2`, …) com Technical Specifications (Data Model, API Contracts, Authorization Matrix, Error Catalog; Events/Messages só se houver fila/eventos assíncronos), Dependency Map e Deliverables.
- **Sub-agents** de `.claude/agents/` são usados pelas skills por baixo dos panos: não os invoque diretamente.
- **Auxiliares:** `/plan-pipeline` (visão geral do pipeline), `/decide` (triagem de decisão em texto livre: revisar, substituir ou criar TD), `/plan-rule-author` (regras customizadas de validate/build/resolve), `/claude-md-improver`. `plan-phase` e `implement-phase` não fazem parte do pipeline de `docs/workflow.md`: prefira `/plan-build` e `/implement`.
- **O enunciado continua acima de tudo:** cada estágio relê as seções relevantes de `docs/enunciado.md`; G1–G5, regras de negócio e contrato da API precisam aparecer nas decisões, na validação e no plano. Concluir um SI não dispensa a verificação real com `curl` (seção 9).
- Referência de formato: os templates das próprias skills (ex.: `.claude/skills/plan-build/templates/`).

## 11. Definition of Done (checklist final)

- [x] `uv sync --locked` ok; ADK fixado com versão exata (série 2, ≥ 2.2.0); `uv.lock` versionado
- [x] `git diff --stat dados/` vazio; `.env` não versionado; `.env.example` com os nomes das variáveis
- [x] Garantias G1 a G5 e contrato da API (seções 4 e 5) exercitados com `curl`, incluindo reinício e disputa simultânea
- [x] README final com **Arquitetura**, **Garantias** (arquivos/trechos reais) e **Como rodar**
- [x] Artefatos de cada fase completos em `docs/phases/phase-NN-{slug}/` (`validation.md` com status `clean`, `progress.md` atualizado)

## 12. Comandos perigosos (restrições)

**Nunca execute sem pedido explícito e específico do usuário nesta conversa** (aprovação anterior não vale para o próximo uso):

- **Remoção em massa:** `rm -rf`, `rm -r`, `find ... -delete`, `shred`. Apague só arquivos que você mesmo criou, depois de listar o alvo. Nunca apague `dados/`, `.git/`, `.env` nem o banco de estado sem pedido.
- **Git que reescreve ou publica histórico:** `git push` (qualquer forma, e em especial `--force`/`--force-with-lease`), `git rebase`, `git reset` (principalmente `--hard`), `git commit --amend`, `git filter-branch`, `git filter-repo`, `git reflog expire`, `git gc --prune`.
- **Git que descarta trabalho local:** `git checkout -- <arquivo>`, `git restore`, `git clean -f/-fd/-fdx`, `git stash drop/clear`, `git branch -D`, `git tag -d`. Para desfazer algo, prefira `git revert` ou peça ao usuário.
- **Alterar `dados/`:** qualquer escrita, `sed -i`, `mv` ou redirecionamento sobre `dados/*`. Esses arquivos são imutáveis.
- **Segredos:** `cat .env`, `echo $GOOGLE_API_KEY`, `env`/`printenv` com saída de chaves, `git add .env`, `git add -f`. Nunca coloque chave em comando, log, commit ou README.
- **Sistema e rede:** `sudo`, `chmod -R`/`chown -R`, `curl ... | sh`/`bash`, `kill -9`/`pkill` fora dos processos da própria API que você subiu, `dd`, `mkfs`, redirecionar para dispositivos.
- **Dependências:** não use `uv pip install` nem `pip install` fora do uv; não rode `uv add`/`uv remove`/`uv lock --upgrade` sem necessidade clara, e não troque a versão do ADK sem avisar.
- **Banco de estado:** não apague o arquivo SQLite nem rode `DROP`/`DELETE` em massa fora do comando de restauração documentado.

Em caso de dúvida, pare e pergunte. Se um comando listado parecer necessário, explique o motivo e o impacto e espere a confirmação.

Os comandos mais críticos também estão bloqueados por regras `deny` em `.claude/settings.json`. Se o usuário pedir um deles (ex.: `git push` na entrega final), avise que a regra precisa ser removida ou que o comando deve ser rodado por ele com `! <comando>`. Não contorne a regra por outro caminho.
