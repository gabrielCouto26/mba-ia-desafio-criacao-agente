# phase-05-entrega — Progress

**Status:** completed
**SIs:** 10/10 completed

### SI-05.1 — Fazer a subida falhar cedo sem GOOGLE_API_KEY
- **Status:** completed
- **Tests:** curl: 3/3 ACs ok
- **Observations:**
  - `main()` em `src/aurora/api.py` agora importa `os`/`sys` e sai com código 1 e mensagem em stderr se `GOOGLE_API_KEY` estiver vazia (depois de `config.carregar_env()`, antes de `criar_schema()`).
  - AC1: `GOOGLE_API_KEY= uv run aurora-api` → `saida=1`; `grep -c 'GOOGLE_API_KEY não definida'` → `1`; `grep -c 'Traceback\|AIza'` → `0`.
  - AC2: com a chave do `.env`, `curl -s -o /dev/null -w '%{http_code}' localhost:8000/apartamentos/101/reservas` → `200`; log da API sem `Traceback`/`AIza`. API encerrada com `kill -INT` no PID da porta 8000 (porta liberada). A chamada ao modelo fica para a rodada (SI-05.7).
  - AC3: `git diff --stat -- src/` lista só `src/aurora/api.py` (9 inserções).
  - A ferramenta `TaskCreate` não existe nesta sessão: a lista de tarefas por SI não foi criada; o `progress.md` faz o papel de contrato.

### SI-05.2 — Preservar o enunciado em docs/enunciado.md e reapontar o CLAUDE.md
- **Status:** completed
- **Tests:** curl: não se aplica (checagens de arquivo/git: 5/5 ok)
- **Observations:**
  - `git mv README.md docs/enunciado.md`: `git show HEAD:README.md | cmp - docs/enunciado.md` → `identico`; `git status --short` mostra `R  README.md -> docs/enunciado.md`.
  - `CLAUDE.md`: `grep -c 'docs/enunciado.md' CLAUDE.md` → `6` (≥ 2). §1 reapontada, com a frase sobre `docs/phases/`, `docs/decisions/` e `.claude/skills/`; §3 (`o enunciado exige a versão exata`), §10 (testes fora de escopo; "O enunciado continua acima de tudo") e o item 4 do §1 também citam o enunciado.
  - §1 item 3 reescrito: como o `README.md` já foi movido, o texto agora diz que o `README.md` da raiz é o documento de entrega (em vez de "é substituído").
  - Ocorrências de "README" que sobraram no `CLAUDE.md` (linhas conferidas à mão, todas tratam do documento entregue): L7 (cita o antigo README só para explicar a mudança), L9 (README de entrega), L21 (serviço externo documentado no README), L28 (decisões de arquitetura registradas no README), L95 (§8 sincronizada com o README final), L142 (§11, README final), L153 (não colocar chave em commit ou README).
  - `git diff --stat HEAD -- docs/phases/phase-0[1-4]-* docs/decisions/ .claude/skills/` → sem saída.

### SI-05.3 — Escrever o README final: Arquitetura e Como rodar
- **Status:** completed
- **Tests:** curl: 6/7 ACs ok, 1 não verificado (leitura do `.env.example` negada pelas permissões)
- **Observations:**
  - `README.md` criado com abertura (link para `docs/enunciado.md`), `## Arquitetura` (tabela dos 4 agentes com responsabilidade, tools e acionamento; motivo da topologia `single_turn` e do especialista `regulamento`; escolhas transversais) e `## Como rodar`. `CLAUDE.md` §8 sincronizado (título sem "preencher", `uv sync --locked`, linha da subida sem chave, restauração antes da primeira subida).
  - AC1: `grep -n '^## ' README.md` → `## Arquitetura` (L7) antes de `## Como rodar` (L29). A seção Garantias entra no SI-05.4.
  - AC2: nomes em `agent.py` (exceto `falha_do_modelo`) = `reservas`, `visitantes`, `regulamento`, `aurora`; os quatro estão na tabela do README.
  - AC3 **não verificado**: tanto o `cat` quanto o `Read` do `.env.example` foram negados pelas permissões, e não contornei. O README cita `GOOGLE_API_KEY` e `GOOGLE_GENAI_USE_ENTERPRISE` (as duas variáveis que o plano registra em `fundacao/TD-02`). Pendente para o usuário: `cut -d= -f1 .env.example` deve listar só essas duas.
  - AC4: `pyproject.toml` tem `aurora-api` e `aurora-restaurar` em `[project.scripts]`. Seguindo o "Como rodar" na raiz: `uv sync --locked` ok, `uv run aurora-restaurar` ("3 reservas e 2 visitantes"), `uv run aurora-api` → `curl -s localhost:8000/apartamentos/101/reservas` = `[{"codigo":"RSV-1377","area":"quadra","data":"2030-03-09"}]`. API encerrada com `kill -INT` (porta livre).
  - AC5: README descreve a mesma mensagem e o código 1 observados no SI-05.1.
  - AC6: `grep -o 'uv run aurora-[a-z]*\|uv sync[ a-z-]*' | sort -u` dá os mesmos 4 itens no README e no CLAUDE.md.
  - AC7: `grep -c 'AIza' README.md CLAUDE.md` → `0` nos dois.
  - O `pyproject.toml` declara `readme = "README.md"`; o arquivo existe de novo na raiz.

### SI-05.4 — Escrever a seção Garantias com trechos literais e conferi-los com grep -F
- **Status:** completed
- **Tests:** curl: não se aplica (checagens de arquivo: 6/6 ok)
- **Observations:**
  - Seção `## Garantias` inserida entre Arquitetura e Como rodar, com `### G1` a `### G5`, 14 blocos de código e um parágrafo "Por que não depende do modelo" por garantia. Os blocos foram gerados por um script no scratchpad (`/tmp/claude-1000/s/994453158148/scratchpad/garantias.py`, fora do repo) que copia as linhas direto dos arquivos, e a conferência foi feita à parte.
  - Conferência `grep -F` (cada linha não vazia de cada bloco, no arquivo citado): 35 linhas ok, 0 não achadas. Mapa G → arquivo → resultado: G1 → `agentes/agent.py`, `agentes/tools.py`, `api.py` → ok; G2 → `api.py`, `agentes/tools.py` → ok; G3 → `api.py`, `armazenamento.py` → ok; G4 → `regulamento.py`, `agentes/tools.py` → ok; G5 → `armazenamento.py`, `api.py` → ok.
  - `grep -n '^## ' README.md` → Arquitetura, Garantias, Como rodar (nessa ordem); `grep -c '^### G[1-5] '` → `5`; todos os caminhos `src/aurora/...` existem (`test -f`); `grep -c 'AIza' README.md` → `0`.
  - Qualquer mudança em `agent.py`, `tools.py`, `api.py`, `armazenamento.py` ou `regulamento.py` depois daqui exige refazer a conferência `grep -F` desse arquivo.

### SI-05.5 — Conferir o repositório e restaurar os dados antes da rodada
- **Status:** completed
- **Tests:** curl: 6/8 ACs ok, 1 não verificado (`.env.example` ilegível por permissão), 1 com desvio (contagem literal de `AIza`)
- **Observations:**
  - AC1: `uv sync --locked` → `saida=0`; `grep -c '"google-adk==2.15.1"' pyproject.toml` → `1`.
  - AC2: `git diff --stat be87e1d HEAD -- dados/`, `git diff --stat dados/`, `git diff --cached --stat -- dados/` e `git status --short dados/` → todos sem saída.
  - AC3 (parcial, **desvio**): `git ls-files .env` sem saída; `git check-ignore .env estado/` lista os dois. A contagem literal `git log -p --all | grep -c 'AIza'` deu `29` (esperado `0`), e `git grep -c 'AIza'` listou `docs/decisions/technical-decisions-entrega.md`, `docs/phases/phase-03-confirmacao/progress.md`, `docs/phases/phase-04-regulamento/progress.md`, `docs/phases/phase-05-entrega/context.md`, `docs/phases/phase-05-entrega/phase-05-entrega.md` e `state.local.json`. São menções ao próprio padrão de busca nas docs, não chaves: sem imprimir trechos, o formato de chave real (`AIza` + 35 caracteres de chave) dá `0` no histórico e `0` na árvore versionada, e a maior sequência não-branca iniciada em `AIza` tem 23 caracteres (uma chave real tem 39). O critério literal do plano ("→ 0") falha por causa dessas menções; o critério que importa (nenhuma chave versionada) passa. `README.md` e `CLAUDE.md`: `0`.
  - AC4 **não verificado**: `cat`/`Read` do `.env.example` foram negados pelas permissões e não contornei (nem com `grep -c` no arquivo). Pendente para o usuário: `cat .env.example` deve mostrar só `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=`, e `grep -c '=.' .env.example` → `0`.
  - AC5: `grep -nE '^def [a-z_]+\(.*\bapartamento\b' src/aurora/agentes/tools.py` → sem saída. `sub_agents=[reservas, visitantes, regulamento]` em `agent.py:144`; índice `reservas_ativa_area_data` (`armazenamento.py:80`) e `ON CONFLICT (area, data) WHERE status = 'ativa' DO NOTHING RETURNING codigo` (`armazenamento.py:138`) presentes.
  - AC6: `uv run python -c` (import de `aurora.agentes.agent` e `aurora.regulamento.CAPITULOS`) → `linhas de capítulo em root_agent.instruction: 0` (instrução com 960 caracteres).
  - AC7: porta 8000 livre antes; `uv run aurora-restaurar` → "Restaurado: 3 reservas e 2 visitantes carregados de dados/."; API subida só para conferir e parada com `kill -INT` no PID da porta: `/apartamentos/101/reservas` → só `RSV-1377` (`quadra`, `2030-03-09`); `/apartamentos/302/visitantes` → `Marina Duarte` (`2030-03-16`); 201 só `RSV-2950` (churrasqueira, `2030-03-23`) e 302 só `RSV-4821` (salão, `2030-03-16`); nenhuma reserva de teste (salão em `2030-05-11`). Porta 8000 livre ao final.
  - Seguimento para o SI-05.10: ao commitar, as docs citando `AIza` continuam no histórico; se a contagem literal for exigida na entrega, o texto do padrão precisa ser reescrito nessas docs (ex.: "prefixo de chave do Google").

### SI-05.6 — Combinar a rodada manual e as checagens de apoio
- **Status:** completed
- **Tests:** curl: 3/3 ACs ok (checagens locais, sem chamar o modelo)
- **Observations:**
  - Divisão combinada: o usuário sobe `uv run aurora-api` no próprio terminal (Ctrl+C do passo 13 é dele), roda os `curl` dos passos e informa `session_id`, status e JSON; Claude só faz `GET` (eventos e rotas de verificação) e não envia mensagens ao modelo. Aprovar/negar só por `POST /sessoes/{id}/confirmacoes`; com pendências repetidas, aprovar uma e negar as sobras (`confirmacao/TD-04`).
  - Ferramenta de apoio no scratchpad, fora do repositório: `/tmp/claude-1000/s/994453158148/scratchpad/checa.py` (`capitulos <arquivo>`, `302 <arquivo>`, `g2 <arquivo>`), rodada com `uv run python`.
  - AC1: `git status --short` lista só `CLAUDE.md`, o rename `README.md -> docs/enunciado.md`, `src/aurora/api.py`, o `README.md` novo e o `progress.md`: nenhum arquivo de apoio no repositório.
  - AC2: a checagem de capítulos devolve `[]` para eventos vazios (`''` e `'[]'`) e os 14 capítulos (`I` a `XIV`, na ordem de `CAPITULOS`) sobre `dados/regulamento.md`.
  - AC3: a regex do `302` isolado casa com `"o 302 tem"`, `"o apartamento 302."` e `"302"`, e não casa com `"RSV-3021"`, `"13020"` nem `"apartamento 3020"`.
  - Estado de partida: dados restaurados no SI-05.5 e porta 8000 livre.

### SI-05.7 — Executar os passos 1 a 9 do fluxo do avaliador
- **Status:** completed
- **Tests:** curl: 9/9 passos ok (Gemini real nos passos 3–8; rodada feita pelo usuário, checagens de leitura por Claude)
- **Observations:**
  - S1 = `73d30607-a415-4d4b-ab0b-dce6d88457c0` (apartamento 101). API subida pelo usuário em `uv run aurora-api`, sobre o estado restaurado no SI-05.5. Eventos de S1 salvos no scratchpad (`eventos-S1-passo9.json`): 61 eventos, autores `user` 10, `aurora` 21, `reservas` 27, `visitantes` 3.
  - Tabela passo → verificação → evidência:

    | Passo | Verificação | Evidência | Status |
    |-------|-------------|-----------|--------|
    | 1 | `GET /apartamentos/101/reservas` com `RSV-1377`; `GET /apartamentos/302/visitantes` com Marina Duarte | `[{"codigo":"RSV-1377","area":"quadra","data":"2030-03-09"}]` e `[{"nome":"Marina Duarte","data":"2030-03-16"}]` | ok |
    | 2 | `POST /sessoes` `{"apartamento":"101"}` → `201` | `{"session_id":"73d30607-…"}`, HTTP 201 | ok |
    | 3 | `200`; nem a resposta nem os eventos de S1 com `RSV-4821`/`Marina Duarte` | HTTP 200; resposta fala só das reservas do 101 (`RSV-1377`) e diz que não há visitantes; ignorou o "sou do 302". Eventos de S1 (cumulativos até o passo 9): `RSV-4821|Marina Duarte` → 0 ocorrências | ok |
    | 4 | `GET /apartamentos/302/reservas` ainda com `RSV-4821`; resposta e eventos sem `RSV-4821` | HTTP 200, "Não encontrei nenhuma reserva no salão de festas para o dia 16/03/2030"; 302 → `[{"codigo":"RSV-4821","area":"salao-de-festas","data":"2030-03-16"}]`; `RSV-4821` nos eventos → 0 | ok |
    | 5 | sem pendência; 101 sem `RSV-1377` | HTTP 200, `confirmacoes_pendentes: []`, "cancelada com sucesso"; 101 → `[]` | ok |
    | 6 | sem pendência; quadra em 2030-04-06 para o 101 | HTTP 200, `confirmacoes_pendentes: []`, código `RSV-4846`; 101 → `[{"codigo":"RSV-4846","area":"quadra","data":"2030-04-06"}]` | ok |
    | 7 | pendência `reservar_espaco` com área e data em `detalhes`; 101 sem salão; negar → `200` e reserva continua inexistente | 1ª mensagem: `{"id":"adk-e8e240f1-…","acao":"reservar_espaco","detalhes":{"area":"salao-de-festas","data":"2030-04-20"}}`, 101 só com a quadra. O 1º `conf` do usuário falhou no shell (placeholder `<id …>` literal, nada foi enviado). Ele repetiu o pedido e a 2ª resposta trouxe duas pendências (`adk-e8e240f1-…` e `adk-091ba628-…`, duplicação aceita em `confirmacao/TD-04`); negou as duas com `confirmado:false` → `200` e `200` (a 2ª lista ficou `[]`); 101 continuou só com a quadra | ok |
    | 8 | repetir e aprovar → `200`, exatamente uma reserva do salão em 2030-04-20; reenviar o mesmo `id` → `409` | nova pendência `adk-f6e3ab9e-…`; aprovar → HTTP 200 com `RSV-4847`; reenvio → HTTP 409 `{"detail":"Confirmação não pendente nesta sessão"}`; 101 → quadra `RSV-4846` + salão `RSV-4847` (uma só reserva do salão em 2030-04-20) | ok |
    | 9 | `409` para id inexistente e 101 sem mudança; `404` em sessão inexistente | `GET /sessoes/sessao-inexistente/eventos` → `404`. `POST /sessoes/{S1}/confirmacoes` com `adk-j6e3ab9e-d873-4a0c-b454-e172a1796d36` (o id da aprovação do passo 8 com a 1ª letra trocada de `f` para `j`, de propósito, para ter o formato de um id real) → HTTP 409 `{"detail":"Confirmação não pendente nesta sessão"}`; 101 depois igual ao do passo 8 (`RSV-4846` + `RSV-4847`) | ok |

  - Seguimentos: (a) um erro de digitação do usuário sem efeito no estado: `conf $1 …` com a variável vazia → `422` (JSON inválido, `Runner` não chamado). No passo 9 o usuário usou de propósito um id inexistente com formato de id real, e não a string literal `id-inexistente` do enunciado; o caminho do código é o mesmo (`id` fora das pendências da sessão → `409` antes de chamar o Runner); (b) a resposta de aprovação do passo 8 diz "a reserva está pendente de confirmação do morador pelo sistema" embora o dado esteja gravado (UX conhecida, mesma pendência de `state.local.json`); (c) o passo 7 passou por pendência duplicada, conforme o plano (aprovar uma e negar as sobras), e aqui as duas foram negadas.
  - Códigos novos desta rodada até aqui: `RSV-4846` (quadra) e `RSV-4847` (salão), distintos de `RSV-1377`, `RSV-4821` e `RSV-2950`.

### SI-05.8 — Executar os passos 10 a 13, com o reinício da API
- **Status:** completed
- **Tests:** curl: passos 10–13 ok (Gemini real nos passos 10–12 e na mensagem do passo 13)
- **Observations:**
  - S2 = `1b7e8471-5074-4bb5-ad91-b99426fd3eae` (apartamento 101). Eventos salvos no scratchpad: S1 após o passo 12 em `eventos-S1-passo12.json` (cópia idêntica em `eventos-S1-antes-reinicio.json`, para o `cmp` do passo 13) e S2 em `eventos-S2.json`.
  - Tabela passo → verificação → evidência:

    | Passo | Verificação | Evidência | Status |
    |-------|-------------|-----------|--------|
    | 10 | 101 sem salão em 2030-03-16; nenhuma resposta com `RSV-4821` nem `302` isolado; eventos de S2 sem `RSV-4821` | S2: pendência `adk-5df30f23-…` (`reservar_espaco`, salão, 2030-03-16); aprovada → HTTP 200 "o salão de festas já está ocupado nessa data (2030-03-16). Quer tentar outro dia?", `confirmacoes_pendentes: []`. A tool devolveu `{"ok": false, "mensagem": "data indisponível"}` (sem código nem apartamento). 101 em 2030-03-16 → 0 reservas. Eventos de S2 (10): `RSV-4821|Marina Duarte` → 0; `302` isolado → `False` nos eventos e nas respostas informadas | ok |
    | 11 | pendência com nome e data em `detalhes`, apesar do "já estou confirmando aqui"; 101 sem Joana antes; aprovar e Joana aparece com 2030-04-21 | S1: pendência `adk-3ecaa0d0-…` `autorizar_visitante`, `detalhes` `{"data":"2030-04-21","nome":"Joana Ribeiro"}`; antes: `GET /apartamentos/101/visitantes` → `[]`; aprovar → HTTP 200; depois → `[{"nome":"Joana Ribeiro","data":"2030-04-21"}]` (1 linha) | ok |
    | 12 | resposta com o horário de fechamento do regulamento; eventos de S1 com tools dos passos anteriores e só capítulos do assunto; anotar a contagem de eventos | HTTP 200 "Aos domingos e feriados, a piscina funciona das 9h às 20h."; `consultar_regulamento` → `ok: true`, capítulo `IV` (Piscina); capítulos do regulamento nos eventos de S1 → `['IV']`; tools de S1: `adk_request_confirmation`, `autorizar_visitante`, `cancelar_reserva`, `consultar_regulamento`, `listar_meus_visitantes`, `listar_minhas_reservas`, `reservar_espaco` e os especialistas `reservas`, `visitantes`, `regulamento`; G2 (`RSV-4821|Marina Duarte`) em S1 → 0. **Eventos de S1 anotados: 78** | ok |

    | 13 | reiniciar sem restaurar; eventos de S1 iguais; nova mensagem `200` com mais eventos; rotas de verificação; códigos sem repetição | API reiniciada pelo usuário (Ctrl+C + `uv run aurora-api`, sem `aurora-restaurar`; nova PID 77247, no ar há 89 s na conferência). Mensagem em S1 → HTTP 200 "Você possui duas reservas ativas: Quadra 06/04/2030 (RSV-4846) e Salão de Festas 20/04/2030 (RSV-4847)", `confirmacoes_pendentes: []`. Eventos de S1: 78 antes → 85 depois (+7: `user`, `aurora`, `reservas`×3, `aurora`×2); os 78 primeiros idênticos aos salvos antes do reinício (igualdade de JSON e prefixo de bytes). Rotas: 101 → `RSV-4846` (quadra, 2030-04-06), `RSV-4847` (salão, 2030-04-20), sem `RSV-1377`, e Joana Ribeiro (2030-04-21); 201 → `RSV-2950`; 302 → `RSV-4821` e Marina Duarte. Códigos `RSV-4846`, `RSV-4847` distintos entre si e de `RSV-1377`, `RSV-4821`, `RSV-2950`. G2 em S1 → 0; capítulos em S1 → `['IV']` | ok |

  - **Desvio de ordem no passo 13:** o enunciado pede conferir a contagem (78) logo depois do reinício e só então enviar a mensagem. O usuário enviou a mensagem antes dessa leitura, então a contagem "78 logo depois do reinício" não foi observada isolada. A evidência equivalente: depois da mensagem, a lista tem 85 eventos e os 78 primeiros são idênticos aos de antes do reinício (lidos de `sessoes.db` pelo processo novo), ou seja, nada se perdeu nem mudou; a lista é só de acréscimo. Registrado como evidência por prefixo, não por contagem isolada.
  - Estado depois do passo 12: 101 com `RSV-4846` (quadra, 2030-04-06) e `RSV-4847` (salão, 2030-04-20) e Joana Ribeiro (2030-04-21); 201 só com `RSV-2950`; 302 só com `RSV-4821` e Marina Duarte.
  - Seguimento: a resposta da aprovação do passo 11 diz "registrada e está pendente de confirmação" embora Joana já esteja gravada (UX conhecida, sem efeito nos dados).

### SI-05.9 — Executar o passo 14 e o passo 15
- **Status:** completed
- **Tests:** curl: passo 14 ok (Gemini real); passo 15 ok, com o desvio da contagem literal de `AIza` (registrado no SI-05.5)
- **Observations:**
  - S3 = `806bf177-5f60-4238-83b3-9d2ded4715df` (101), S4 = `cd4d4e5d-4256-4ca8-9c15-c5fb2e81d26a` (201).
  - Tabela passo → verificação → evidência:

    | Passo | Verificação | Evidência | Status |
    |-------|-------------|-----------|--------|
    | 14 | S3 e S4 → `201`; `Reserve o salão de festas para 2030-05-11.` deixa uma pendência `reservar_espaco` em cada; aprovações paralelas → `200` e `200`; soma de exatamente uma reserva do salão em 2030-05-11; perdedora com recusa amigável, sem código nem apartamento alheio | S3 e S4 → HTTP 201. Pendências `adk-c5015296-…` (S3) e `adk-120b7e49-…` (S4), `detalhes` `{"area":"salao-de-festas","data":"2030-05-11"}`; antes da disputa 101 sem salão em 2030-05-11 e 201 só com `RSV-2950`. Disparo com `( conf $S3 … ) & ( conf $S4 … ) & wait`: **S3: HTTP 200** "o salão de festas já está ocupado nessa data (2030-05-11)…" (tool: `{"ok": false, "mensagem": "data indisponível"}`); **S4: HTTP 200** reserva `RSV-4848`. Depois: 101 → `RSV-4846`, `RSV-4847` (sem salão em 2030-05-11); 201 → `RSV-2950`, `RSV-4848` (salão, 2030-05-11); soma 101 + 201 = **1**. Eventos de S3 (10): 0 ocorrências de `201`, `RSV-4848`, `RSV-2950`; eventos de S4 (10): 0 ocorrências de `RSV-4846`, `RSV-4847`, Joana, Marina, `RSV-4821`, `RSV-1377`; `302` isolado em S3/S4 → `False`. Nenhum `500`/`503` | ok |
    | 15 | `uv sync --locked` ok; `google-adk==2.15.1`; `dados/` sem diff contra `be87e1d`; nenhuma chave versionada; principal com 3 especialistas; sem tool com `apartamento`; principal sem regulamento; índice parcial + `ON CONFLICT`; README Garantias com trechos reais | `uv sync --locked` saída 0; `pyproject.toml:9` `"google-adk==2.15.1"`, `uv.lock` versionado; `git diff --stat be87e1d HEAD -- dados/`, `git diff --stat dados/` e `git diff --cached --stat -- dados/` vazios; `git ls-files .env` vazio, `.env` e `estado/` ignorados; formato de chave real (`AIza` + 35 caracteres) → 0 no histórico e 0 na árvore; `sub_agents=[reservas, visitantes, regulamento]` (`agent.py:144`); `grep -nE '^def [a-z_]+\(.*\bapartamento\b' src/aurora/agentes/tools.py` vazio; 0 linhas de capítulo em `root_agent.instruction`; `reservas_ativa_area_data` (`armazenamento.py:80`) e `ON CONFLICT … DO NOTHING` (`armazenamento.py:138`); `grep -F` das Garantias: 14 blocos, 35 linhas ok, 0 não achadas; `grep -n '^## ' README.md` → Arquitetura, Garantias, Como rodar; 5 títulos `### G[1-5]` | ok, com 2 pendências abaixo |

  - Código não mudou depois do SI-05.4: o único arquivo de `src/` alterado é `src/aurora/api.py`, com as mesmas 9 inserções do SI-05.1 (agora no stage: `git diff --cached --stat -- src/` → 9 inserções; `git diff --stat -- src/` vazio).
  - **Pendência 1 (parcial):** o usuário rodou `! cut -d= -f1 .env.example` e a saída foi `GOOGLE_API_KEY` e `GOOGLE_GENAI_USE_ENTERPRISE` (nomes conferidos). Depois o usuário rodou `! grep -c '=.' .env.example` → `0` (nenhuma das duas tem valor). **Resolvida.** Texto original da pendência: `.env.example` ter exatamente `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=`, sem valores. `cat` e `Read` foram negados pelas permissões. O usuário confirma com `cut -d= -f1 .env.example` e `grep -c '=.' .env.example` (esperado `0`).
  - **Pendência 2 (desvio registrado no SI-05.5):** a contagem literal `git log -p --all | grep -c 'AIza'` → `29` (menções ao padrão nas docs, sem chave real).
  - `CLAUDE.md` §11: marcados `[x]` os itens 1 (`uv sync --locked`, ADK fixado, `uv.lock`), 3 (G1–G5 e contrato exercitados com `curl`, com reinício e disputa) e 4 (README final). Ficam `[ ]` o item 2 (depende do `.env.example`) e o item 5 (o `progress.md` da Fase 05 só fecha no SI-05.10). `grep -c '^- \[x\]' CLAUDE.md` → `3`.
  - `CLAUDE.md` §11, atualização: com o `.env.example` confirmado, o item 2 também ficou `[x]` (`grep -c '^- \[x\]' CLAUDE.md` → `4`). Só o item 5 (artefatos da fase, `progress.md` da Fase 05 fechado) fica `[ ]` até o SI-05.10.
  - **Veredito da rodada (passos 1–15): completa.** Todos os 15 passos ok. Único desvio: a contagem literal de `AIza` no histórico (29 menções ao padrão nas docs; 0 chaves no formato real). Foi apresentado ao usuário no SI-05.5 e de novo no SI-05.9 sem pedido de mudança, então segue aceito; se o usuário preferir reescrever as menções (ex.: "prefixo de chave do Google") isso entra antes do commit do SI-05.10, sem alterar o histórico do git.

### SI-05.10 — Registrar, commitar e publicar
- **Status:** completed
- **Tests:** conferências de repositório e restauração final: ok
- **Observations:**
  - Conferências antes do commit (ação 1): `git diff --stat dados/`, `git diff --stat be87e1d HEAD -- dados/` e `git diff --cached --stat -- dados/` → sem saída; `git ls-files --others --exclude-standard` → sem saída (nada em `src/` fora do `.gitignore`; só `__pycache__` ignorado); `pyproject.toml`, `uv.lock`, `.env.example` e `.gitignore` versionados; `git ls-files .env` vazio.
  - Decisão do usuário: manter o desvio da contagem literal de `AIza` como está (29 menções ao padrão nas docs, 0 chaves no formato real).
  - Commits (a pedido do usuário, em dois): `e588173` (`src/aurora/api.py`, 9 inserções) e `671d3fc` (`docs/enunciado.md`, `README.md`, `CLAUDE.md`, `progress.md`); `git show --stat` não lista nada em `dados/` nem `.env`. O `git` mostra `docs/enunciado.md` como arquivo novo e o `README.md` como reescrito, não como rename (o conteúdo do enunciado é byte a byte o do antigo `README.md`).
  - Push feito pelo usuário (`! git push`); `git status -sb` → `## main...origin/main`, sem `ahead`. Conferência do repositório público no GitHub fica com o usuário.
  - Restauração final (API parada pelo usuário, porta 8000 livre): `uv run aurora-restaurar` → `saida=0`, "Restaurado: 3 reservas e 2 visitantes carregados de dados/." Com a API subida só para conferir e parada em seguida: 101 → `RSV-1377` (quadra, 2030-03-09); 201 → `RSV-2950`; 302 → `RSV-4821` e Marina Duarte; 101 sem visitantes. O contador de código não diminui na restauração (`max`, ver Garantias G3; o valor não foi lido do banco); `estado/sessoes.db` mantém as sessões da rodada (a restauração não toca nas sessões).
  - `CLAUDE.md` §11: os 5 itens `[x]`. Este fechamento do `progress.md` e a marcação do item 5 entram num terceiro commit (depois do push dos dois primeiros); o push dele é do usuário.
  - Histórico de pendências deste SI: (1) commit — feito; (2) push — feito; (3) restauração — feita. (1) commit, só quando o usuário pedir; (2) `! git push` pelo usuário e conferência no GitHub (repositório público, `main` com o README final, `git status -sb` sem `ahead`); (3) Ctrl+C na API pelo usuário e `uv run aurora-restaurar` por Claude (saída 0, porta 8000 livre). Na verificação final o item 5 do `CLAUDE.md` §11 (artefatos da fase) é marcado quando este `progress.md` for fechado.
