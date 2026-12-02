---
kind: phase
name: phase-01-fundacao
sources_mtime:
  docs/project-plan.md: "2026-12-01T23:26:38.539827116-03:00"
  docs/decisions/technical-decisions-fundacao.md: "2026-12-02T15:04:17.747716219-03:00"
  docs/decisions/technical-decisions-http-erros-concorrencia.md: "2026-12-02T15:04:17.809601380-03:00"
  docs/phases/phase-01-fundacao/library-refs.md: "2026-12-02T15:05:06.137827836-03:00"
---

# phase-01-fundacao — Context

## Scope

**Phase name:** Fundação: projeto, armazenamento e rotas de verificação

**Capabilities** (literal, `docs/project-plan.md`):

- Projeto Python ≥ 3.12 gerenciado por uv, com `google-adk` fixado em versão exata da série 2 (≥ 2.2.0), `pyproject.toml` e `uv.lock` versionados, e `uv sync` instalando sem erro em clone limpo.
- `.env.example` versionado só com os nomes das variáveis necessárias (chave do Google AI Studio e seleção de backend conferida no ADK instalado); `.env` e o arquivo de banco fora do Git.
- Armazenamento persistente fora de `dados/` para reservas, visitantes e contador de códigos, em que a unicidade de reserva ativa por espaço comum e data é imposta pelo próprio armazenamento no instante da gravação (constraint ou índice parcial e gravação atômica), e a violação chega ao código como recusa tratável, nunca como erro 500.
- Código de reserva gerado pelo sistema a partir de contador persistido, que não reinicia com a API e nunca repete o código de outra reserva, inclusive cancelada ou dos dados iniciais (`RSV-1377`, `RSV-4821`, `RSV-2950`).
- Comando de restauração documentado que volta reservas e visitantes ao estado de `dados/` sem alterar esses arquivos.
- API FastAPI em `http://localhost:8000` com `GET /apartamentos/{apto}/reservas` (só reservas ativas) e `GET /apartamentos/{apto}/visitantes`, no formato exato do contrato do README e lendo o armazenamento direto, sem passar pelo modelo.
- Comando de subida documentado (`uv run ...`).

**Out of scope:** agentes, sessões, rotas de conversa e de confirmação; regras de antecedência, datas passadas, horários e capacidade.

**Deliverables:** `pyproject.toml` + `uv.lock`, `.env.example`, módulo de armazenamento com schema e restauração, app FastAPI com as rotas de verificação, comandos de subida e restauração registrados na seção 8 do `CLAUDE.md`.

**Affected subprojects:** `.` (backend)

**Deferred subprojects:** _None._

**Sequencing notes:** Base sem modelo: projeto uv com o ADK fixado, armazenamento persistente com exclusividade de reserva garantida na gravação, restauração a partir de `dados/` e rotas de verificação. **Cobertura:** G3 (dados persistidos e contador), G5 (exclusividade no armazenamento); passo 1 do avaliador e as verificações de versão, `dados/` e chaves do passo 15.

**Neighbors (for boundary detection only):**

- **Phase 00:** _Não existe (a Fase 01 é a primeira)._
- **Phase 02:** Sessões persistidas e agentes de reservas e visitantes — conversa de ponta a ponta para as ações sem confirmação: sessões persistidas presas a um apartamento, agente principal com especialistas e tools que leem o apartamento do state.

## Decisions Index

| Ref | Source | Scope | Topic | Status | Decision | Libraries |
|-----|--------|-------|-------|--------|----------|-----------|
| fundacao/TD-01 | phase | Repo-wide | Versão exata do `google-adk` | decided | C | google-adk==2.15.1 |
|     └─ Last revision: 2026-12-02 — `Libraries` preenchido com `google-adk==2.15.1` para gerar o `library-refs.md`… | | | | | | |
| fundacao/TD-02 | phase | Repo-wide | Variáveis do `.env.example` e seleção de backend (AI Studio… | decided | A | — |
|     └─ Last revision: 2026-12-02 — `.env.example` tem exatamente duas linhas, sem valores: `GOOGLE_API_KEY=` e… | | | | | | |
| fundacao/TD-03 | phase | Backend | Motor de armazenamento e camada de acesso aos dados do cond… | decided | A | — |
| fundacao/TD-04 | phase | Backend | Modelo de cancelamento e exclusividade da reserva na gravação | decided | A | — |
| fundacao/TD-05 | phase | Backend | Geração do código de reserva e comportamento do contador n… | decided | A | — |
| fundacao/TD-06 | phase | Backend | Escopo da restauração (apagar ou não as sessões) e separaçã… | decided | A | — |
|     └─ Last revision: 2026-12-02 — Pasta de estado = `estado/` na raiz do repositório, com `estado/condominio.db`… | | | | | | |
| fundacao/TD-07 | phase | Repo-wide | Layout de pacotes e comandos de subida e restauração | decided | A | — |
|     └─ Last revision: 2026-12-02 — Comandos literais: `uv run aurora-api` (`uvicorn.run(..., host="127.0.0.1",… | | | | | | |
| http-erros-concorrencia/TD-01 | ad-hoc | Repo-wide | Declaração das dependências diretas da pilha HTTP (`fastapi… | decided | A | fastapi, uvicorn, python-dotenv |
|     └─ Last revision: 2026-12-02 — `Libraries` preenchido com `fastapi, uvicorn, python-dotenv` (limite inferior… | | | | | | |
| http-erros-concorrencia/TD-02 | ad-hoc | Backend | Formato das respostas de erro HTTP | decided | A | — |
| http-erros-concorrencia/TD-03 | ad-hoc | Backend | Rotas de verificação com apartamento inexistente | decided | A | — |
| http-erros-concorrencia/TD-04 | ad-hoc | Backend | Política de concorrência do SQLite (modo de journal, espera… | decided | A | — |

_Source files:_

- fundacao — `docs/decisions/technical-decisions-fundacao.md` (scope_type: phase, related_phases: [1])
- http-erros-concorrencia — `docs/decisions/technical-decisions-http-erros-concorrencia.md` (scope_type: ad-hoc, related_phases: [1])

## Capability Coverage

| Capability (from project-plan.md) | Covered by |
|-----------------------------------|------------|
| Projeto Python ≥ 3.12 gerenciado por uv, com `google-adk` fixado em versão exata da série 2 (≥ 2.2.0), `pyproject.toml` e `uv.lock` versionados, e `uv sync` instalando sem erro em clone limpo. | fundacao/TD-01, fundacao/TD-07, http-erros-concorrencia/TD-01 |
| `.env.example` versionado só com os nomes das variáveis necessárias (chave do Google AI Studio e seleção de backend conferida no ADK instalado); `.env` e o arquivo de banco fora do Git. | fundacao/TD-02 |
| Armazenamento persistente fora de `dados/` para reservas, visitantes e contador de códigos, em que a unicidade de reserva ativa por espaço comum e data é imposta pelo próprio armazenamento no instante da gravação (constraint ou índice parcial e gravação atômica), e a violação chega ao código como recusa tratável, nunca como erro 500. | fundacao/TD-03, fundacao/TD-04, http-erros-concorrencia/TD-04 |
| Código de reserva gerado pelo sistema a partir de contador persistido, que não reinicia com a API e nunca repete o código de outra reserva, inclusive cancelada ou dos dados iniciais (`RSV-1377`, `RSV-4821`, `RSV-2950`). | fundacao/TD-05 |
| Comando de restauração documentado que volta reservas e visitantes ao estado de `dados/` sem alterar esses arquivos. | fundacao/TD-05, fundacao/TD-06, fundacao/TD-07, http-erros-concorrencia/TD-04 |
| API FastAPI em `http://localhost:8000` com `GET /apartamentos/{apto}/reservas` (só reservas ativas) e `GET /apartamentos/{apto}/visitantes`, no formato exato do contrato do README e lendo o armazenamento direto, sem passar pelo modelo. | fundacao/TD-04, http-erros-concorrencia/TD-01, http-erros-concorrencia/TD-02, http-erros-concorrencia/TD-03 |
| Comando de subida documentado (`uv run ...`). | fundacao/TD-07 |

## Decisions Detail

### fundacao/TD-01

**Recommendation:** A validação da confirmação com sessão persistida já é obrigatória na Fase 02 para qualquer versão, e a 2.15.1 é a que bate com a documentação do Context7 que o `CLAUDE.md` manda consultar. Se a validação da Fase 02 falhar nela, recuar para 2.9.1 (a versão que o README cita como testada) é uma revisão barata. Python: `requires-python = ">=3.12"` e `.python-version` fixado pelo `uv init`. Há wheels cp313 e cp315 das dependências nativas (`pydantic-core`, `grpcio`), então a versão de Python não bloqueia.
**Libraries:** google-adk==2.15.1

**Revisions:**
- 2026-12-02 — `Libraries` preenchido com `google-adk==2.15.1` para gerar o `library-refs.md` da fase (IC-1). Rationale: Lib decidida pela TD, mas não registrada no campo Libraries.

### fundacao/TD-02

**Recommendation:** Option A, se TD-01 ficar em 2.9.1 ou 2.15.1; Option C só se TD-01 ficar em 2.2.0. O `.env` é carregado pelo próprio app com `python-dotenv` (já dependência do ADK), porque o carregamento automático do `adk web` não vale para a nossa API.
**Libraries:** —

**Revisions:**
- 2026-12-02 — `.env.example` tem exatamente duas linhas, sem valores: `GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=` (vazia = AI Studio). Nenhuma variável de caminho de banco: os caminhos são fixos no código (ver TD-06) (AMB-1). Rationale: Lista literal explicitada a partir da Option A decidida.

### fundacao/TD-03

**Recommendation:** Ela atende G3 e G5 sem dependência nem serviço externo, e a exclusividade fica com o índice do SQLite, não com o driver. A Option B é equivalente em garantia e vale a pena se a Fase 02 decidir que as tools serão `async`: trocar `sqlite3` por `aiosqlite` não muda schema nem SQL.
**Libraries:** —

### fundacao/TD-04

**Recommendation:** É a única em que o SQLite rejeita sozinho tanto a reserva duplicada (índice parcial) quanto o código repetido de reserva cancelada (`UNIQUE(codigo)`), sem depender de disciplina do código. `ON CONFLICT DO NOTHING RETURNING` transforma a disputa do passo 14 numa recusa normal (`200` + mensagem), sem `IntegrityError` chegando como `500`.
**Libraries:** —

### fundacao/TD-05

**Recommendation:** É a única que deixa a regra "nunca repetir, nem depois de restaurar" explícita e verificável no passo 13. A restauração atualiza o contador para `max(contador, maior código de dados/ + 1)` e nunca o zera.
**Libraries:** —

### fundacao/TD-06

**Recommendation:** Ela cumpre o README ao pé da letra, não destrói conversas e separa os arquivos, reduzindo a contenção de lock na disputa do passo 14. Nota para a Fase 02: a URL do serviço de sessões aponta para o arquivo de sessões, não para o do condomínio.
**Libraries:** —

**Revisions:**
- 2026-12-02 — Pasta de estado = `estado/` na raiz do repositório, com `estado/condominio.db` e `estado/sessoes.db`. O caminho é fixo no código e resolvido a partir da raiz do projeto (não do diretório corrente), sem variável de ambiente. O `.gitignore` ganha `estado/`, o que cobre também os arquivos `-wal`/`-shm` do modo WAL (AMB-3). Rationale: Caminhos e entradas do .gitignore explicitados a partir da Option A decidida.

### fundacao/TD-07

**Recommendation:** Comandos curtos reduzem erro de digitação do avaliador nos passos 1 e 13, e o README fica imune a refatorações. Para manter o `adk web` utilizável, os agentes da Fase 02 ficam num subpacote com `root_agent` (a forma exata é da Fase 02). A subida cria o schema se ele faltar (idempotente), mas não semeia os dados: isso é papel do comando de restauração, para que reiniciar nunca desfaça reservas (G3).
**Libraries:** —

**Revisions:**
- 2026-12-02 — Comandos literais: `uv run aurora-api` (`uvicorn.run(..., host="127.0.0.1", port=8000)`) e `uv run aurora-restaurar`. Tanto a subida quanto a restauração criam o schema de forma idempotente, porque no passo 1 do avaliador a restauração roda antes da primeira subida, num clone limpo. Árvore inicial: `src/aurora/{config,armazenamento,api,restaurar}.py`, com os agentes num subpacote a partir da Fase 02 (AMB-2). Rationale: Host, módulos e criação do schema explicitados a partir da Option A decidida.

### http-erros-concorrencia/TD-01

**Recommendation:** Deixa a pilha HTTP explícita e o `python-dotenv` declarado (fecha a parte de dependência do `IC-1`), enquanto o `uv.lock` já garante a reprodutibilidade exigida no clone limpo. Versão exata fica reservada ao ADK, como pede o README.
**Libraries:** fastapi, uvicorn, python-dotenv

**Revisions:**
- 2026-12-02 — `Libraries` preenchido com `fastapi, uvicorn, python-dotenv` (limite inferior no `pyproject.toml`, versão exata só no `uv.lock`) para gerar o `library-refs.md` da fase (IC-1). Rationale: Libs decididas pela TD, mas não registradas no campo Libraries.

### http-erros-concorrencia/TD-02

**Recommendation:** O contrato corrigido automaticamente olha os status, e o padrão do FastAPI entrega JSON sem nenhum código a manter, o que combina com um projeto didático.
**Libraries:** —

### http-erros-concorrencia/TD-03

**Recommendation:** É o comportamento mais simples que cumpre o contrato, e o README declara o caso fora de escopo. Validar apartamento na criação da sessão continua sendo uma escolha livre da Fase 02.
**Libraries:** —

### http-erros-concorrencia/TD-04

**Recommendation:** A garantia de G5 continua no índice parcial, e WAL + timeout + `BEGIN IMMEDIATE` só ordenam os escritores. Transformar o esgotamento do lock em recusa de domínio fecha o último caminho até `500` exigido pela capacidade. A Option B é equivalente em garantia, e a diferença é só a contenção de leitura. O modo de journal do `sessoes.db` (ADK) é da Fase 02.
**Libraries:** —

## Inherited Decisions Detail

_No inherited TD details._

## Inherited Conventions

_None — Phase 01 is the first phase._

## Testing Requirements

### . (backend)

_No testing guide available — layer requirements deferred to implementation._ Testes automatizados estão fora de escopo (README); a verificação é feita com `curl` e registrada no `progress.md`.
