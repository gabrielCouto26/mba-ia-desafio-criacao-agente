<!--
RASCUNHO — derivado do README.md (enunciado, fonte da verdade). Em conflito, o README vence.

Notas de formato para o pipeline de skills (não remover):
- Cada fase começa com "## Fase NN — Título" (o sub-agent plan-reader faz grep em "^## Fase ").
  O corpo da fase vai até o próximo "## Fase" ou o fim do arquivo: seções gerais ficam ANTES das fases.
- A primeira frase após o título resume a fase (é o que os vizinhos leem).
- Os bullets de "Capacidades" são contratos e são copiados literalmente para decisões, contexto e plano.
- O /plan-context trata como escopo de interface (e aborta pedindo /screen-inventory) bullets que contenham
  "Tela", "Página", "Área", "Login" ou "UI". Este projeto não tem interface: nos bullets de Capacidades,
  use "espaço comum" em vez de "área" e evite esses termos.
-->

# Plano do projeto — Residencial Aurora

Assistente virtual do condomínio construído com Google ADK e exposto por uma API HTTP, em que o modelo conduz a conversa e o código impõe as regras: confirmação de cobrança/acesso (G1), sessão presa a um apartamento (G2), persistência no reinício (G3), regulamento consultado sob demanda (G4) e exclusividade de reserva na gravação (G5).

## Stack

Obrigatório pelo README:

- Python ≥ 3.12, projeto gerenciado por uv (`pyproject.toml` e `uv.lock` versionados).
- Google ADK série 2, ≥ 2.2.0, com versão exata fixada (`google-adk==X.Y.Z`).
- Modelos Gemini via chave do Google AI Studio (`GOOGLE_API_KEY`). O fluxo do avaliador faz algumas dezenas de chamadas: a escolha de modelo considera os limites de uso.
- Nenhuma chave versionada: `.env` fora do Git, `.env.example` só com os nomes das variáveis.

Proposto (confirmar na `/research` da fase indicada):

- API: FastAPI + uvicorn na porta 8000 (Fase 01).
- Armazenamento: um arquivo SQLite fora de `dados/` e ignorado pelo Git, com reservas, visitantes e contador de códigos; sem serviço externo (Fase 01).
- Sessões do ADK: `DatabaseSessionService` (ou `SqliteSessionService`) persistido em SQLite, com driver async (Fase 02).

## Arquitetura Geral

```
cliente HTTP (curl / avaliador)
        │
        ▼
FastAPI ── rotas de verificação ─────────────────────────┐ (leitura direta, sem modelo)
        │                                                │
        ▼                                                ▼
Runner (App do ADK) ── sessões persistidas ──► SQLite (sessões/eventos)
        │
        ▼
agente principal ──► especialistas ──► tools ──► repositório ──► SQLite (reservas, visitantes, contador)
                                         │
                                         └──► busca no regulamento (dados/regulamento.md, só leitura)
```

- `dados/` é o estado inicial e é somente leitura. O comando de restauração recarrega reservas e visitantes a partir dele.
- O apartamento é gravado no state da sessão na criação e só as tools o leem de lá. O modelo nunca escolhe o apartamento.
- Tudo que uma tool retorna entra nos eventos da sessão. Por isso as tools filtram dados de outros apartamentos antes de retornar.
- A exclusividade de reserva é imposta pelo armazenamento no instante da gravação, não por uma conferência prévia.
- As ações com cobrança (taxa > 0) ou com liberação de acesso (visitante) usam o mecanismo de confirmação de tools do ADK. A resposta volta ao Runner pela rota de confirmações.

### Subprojects

- `.` (raiz do repositório) — único subprojeto, papel **backend** (API + agentes). Não há frontend. O layout de pacotes é decidido na Fase 01.

### Princípios transversais (valem para todas as fases)

- O modelo decide o caminho, o código decide o que é permitido: nenhuma regra crítica mora só no prompt.
- Testes automatizados, evals e deploy estão fora de escopo. A verificação é manual, com `curl`, seguindo o fluxo do avaliador do README, e fica registrada no `progress.md`.
- Ao fim de cada fase, os passos do avaliador cobertos por ela precisam passar com sessão persistida, inclusive depois de reiniciar a API quando o passo envolver estado.

## Questões em aberto (resolver nas `/research` das fases)

- Fase 01: como o contador de códigos se comporta na restauração (o código nunca pode repetir um código existente ou cancelado); se a restauração também apaga as sessões; layout de pacotes e comando de subida.
- Fase 02: topologia dos agentes (sub-agents, AgentTool ou outro) e forma de acionamento dos especialistas, já considerando para qual agente o Runner devolve a resposta de confirmação na Fase 03; modelos Gemini por agente.
- Fase 03: como reconstruir as pendências da sessão (a partir dos eventos ou de registro próprio) e como mapear o `id` exposto na API para o function call de confirmação do ADK; configuração de retomada do `App`.
- Fase 04: estratégia de indexação do regulamento (capítulo/artigo) e de busca do trecho relevante.

## Fase 01 — Fundação: projeto, armazenamento e rotas de verificação

Base sem modelo: projeto uv com o ADK fixado, armazenamento persistente com exclusividade de reserva garantida na gravação, restauração a partir de `dados/` e rotas de verificação.

### Capacidades

- Projeto Python ≥ 3.12 gerenciado por uv, com `google-adk` fixado em versão exata da série 2 (≥ 2.2.0), `pyproject.toml` e `uv.lock` versionados, e `uv sync` instalando sem erro em clone limpo.
- `.env.example` versionado só com os nomes das variáveis necessárias (chave do Google AI Studio e seleção de backend conferida no ADK instalado); `.env` e o arquivo de banco fora do Git.
- Armazenamento persistente fora de `dados/` para reservas, visitantes e contador de códigos, em que a unicidade de reserva ativa por espaço comum e data é imposta pelo próprio armazenamento no instante da gravação (constraint ou índice parcial e gravação atômica), e a violação chega ao código como recusa tratável, nunca como erro 500.
- Código de reserva gerado pelo sistema a partir de contador persistido, que não reinicia com a API e nunca repete o código de outra reserva, inclusive cancelada ou dos dados iniciais (`RSV-1377`, `RSV-4821`, `RSV-2950`).
- Comando de restauração documentado que volta reservas e visitantes ao estado de `dados/` sem alterar esses arquivos.
- API FastAPI em `http://localhost:8000` com `GET /apartamentos/{apto}/reservas` (só reservas ativas) e `GET /apartamentos/{apto}/visitantes`, no formato exato do contrato do README e lendo o armazenamento direto, sem passar pelo modelo.
- Comando de subida documentado (`uv run ...`).

**Fora do escopo:** agentes, sessões, rotas de conversa e de confirmação; regras de antecedência, datas passadas, horários e capacidade.

**Entregáveis:** `pyproject.toml` + `uv.lock`, `.env.example`, módulo de armazenamento com schema e restauração, app FastAPI com as rotas de verificação, comandos de subida e restauração registrados na seção 8 do `CLAUDE.md`.

**Subprojetos:** `.` (backend).

**Cobertura:** G3 (dados persistidos e contador), G5 (exclusividade no armazenamento); passo 1 do avaliador e as verificações de versão, `dados/` e chaves do passo 15.

## Fase 02 — Sessões persistidas e agentes de reservas e visitantes

Conversa de ponta a ponta para as ações sem confirmação: sessões persistidas presas a um apartamento, agente principal com especialistas e tools que leem o apartamento do state.

### Capacidades

- `POST /sessoes` cria sessão persistida no serviço de sessões do ADK com o apartamento gravado no state uma única vez e responde `201 {"session_id": "..."}`.
- `POST /sessoes/{session_id}/mensagens` executa o Runner do ADK sobre um `App` e responde `200 {"resposta": "...", "confirmacoes_pendentes": []}`; `GET /sessoes/{session_id}/eventos` devolve todos os eventos da sessão, em ordem e com conteúdo completo; rotas com sessão inexistente respondem `404`.
- Agente principal que distribui o trabalho entre especialistas, com topologia e forma de acionamento escolhidas já considerando a retomada de confirmação da Fase 03 e registradas com o motivo.
- Tools de reservas e visitantes que obtêm o apartamento exclusivamente do state da sessão, sem nenhum parâmetro de apartamento escolhido pelo modelo sem validação: listar as próprias reservas e visitantes, consultar se um espaço comum está livre ou ocupado numa data, cancelar reserva do próprio apartamento sem confirmação e reservar espaço comum com taxa zero sem confirmação.
- Nenhuma resposta nem evento traz dados de outro apartamento: a disponibilidade retorna só livre ou ocupado, sem código de reserva alheio nem número de outro apartamento, mesmo quando o morador diz ser de outro apartamento.
- Reserva recusada pela exclusividade do armazenamento vira resposta amigável, nunca erro 500.
- Depois de reiniciar a API, a sessão devolve os mesmos eventos e aceita novas mensagens.

**Fora do escopo:** reservar espaço comum com taxa > 0, autorizar visitante e a rota de confirmações (Fase 03); regulamento (Fase 04).

**Entregáveis:** serviço de sessões persistido, definição do `App` e dos agentes, tools de reservas e visitantes, rotas de sessão, mensagens e eventos.

**Subprojetos:** `.` (backend).

**Sequenciamento:** a topologia definida aqui precisa permitir que a resposta de confirmação chegue ao agente que a pediu (Fase 03). A `/research` desta fase deve validar isso com sessão persistida antes de fechar a decisão.

**Cobertura:** G2, G3 (sessões); passos 2, 3, 4, 5, 6 e a parte de sessão do passo 13; parte do passo 15 (agente principal + especialistas, tools, apartamento vindo da sessão).

## Fase 03 — Confirmação de cobrança e acesso

Ações que geram cobrança ou liberam acesso ficam pendentes pelo mecanismo de confirmação de tools do ADK e só executam pela rota de confirmações, inclusive depois de reiniciar a API e com aprovações simultâneas.

### Capacidades

- Reservar espaço comum com taxa maior que zero e autorizar visitante (nome e data) usam o mecanismo de confirmação de tools do ADK e ficam pendentes; nada é gravado antes da aprovação, mesmo que o morador escreva que já confirmou.
- `confirmacoes_pendentes` lista todas as confirmações pendentes da sessão com `id`, `acao` e `detalhes` (espaço comum e data, ou nome e data), nas respostas de mensagens e de confirmações.
- `POST /sessoes/{session_id}/confirmacoes` aceita apenas `id` pendente naquela sessão; `id` inexistente, de outra sessão ou já respondido recebe `409` e nada é executado.
- Aprovar devolve a resposta ao Runner, a execução retoma no agente que pediu a confirmação e a ação executa uma única vez; negar não grava nada.
- A aprovação funciona com sessão persistida e depois de reiniciar a API.
- Duas aprovações simultâneas para o mesmo espaço comum e data, em sessões diferentes, respondem `200` e resultam em exatamente uma reserva; a perdedora recebe recusa amigável.
- Pedido de reserva com taxa para data já ocupada por outro apartamento não cria reserva e não expõe o código nem o número do outro apartamento nas respostas ou nos eventos.

**Fora do escopo:** duas respostas simultâneas para a mesma confirmação; nova mensagem enviada com confirmação pendente (comportamento livre, desde que nada execute sem confirmação); pagamento e estorno.

**Entregáveis:** tools com confirmação, reconstrução das pendências da sessão, rota de confirmações com validação de `id` e retomada no Runner.

**Subprojetos:** `.` (backend).

**Cobertura:** G1, G5 (aprovações simultâneas), G3 (retomada após reinício); passos 7, 8, 9, 10, 11, 13 e 14.

## Fase 04 — Regulamento consultado sob demanda

Dúvidas sobre o regulamento respondidas por um especialista que consulta só o trecho relevante de `dados/regulamento.md`.

### Capacidades

- Tool de busca sobre `dados/regulamento.md` que devolve apenas o trecho relevante (capítulo ou artigo), nunca o documento inteiro nem trechos de capítulos de outros assuntos.
- Especialista de regulamento que usa essa tool; o agente principal não recebe o regulamento nas instruções.
- A resposta sobre o horário de funcionamento da piscina aos domingos traz o horário exato de fechamento que consta no regulamento.
- Nenhum evento da sessão contém trechos de capítulos do regulamento que tratam de outros assuntos.

**Fora do escopo:** alterar `dados/regulamento.md`; aplicar regras do regulamento (antecedência, horários, capacidade) às reservas.

**Entregáveis:** índice/busca do regulamento, especialista de regulamento integrado à topologia da Fase 02.

**Subprojetos:** `.` (backend).

**Cobertura:** G4; passo 12 e a verificação de instruções do agente principal no passo 15.

## Fase 05 — Entrega e verificação final

README final e execução completa do fluxo do avaliador em clone limpo.

### Capacidades

- `README.md` substituído pelas seções Arquitetura (cada agente, responsabilidade, forma de acionamento e motivo), Garantias (para G1 a G5, arquivo e trecho de código que existem e por que não dependem do modelo) e Como rodar (pré-requisitos, variáveis do `.env`, comando de subida, comando de restauração e serviços externos, se houver).
- Os 15 passos do fluxo do avaliador executados de ponta a ponta com `curl` em clone limpo, incluindo reinício da API e a disputa simultânea, com o resultado registrado.
- `uv sync --locked` sem erro, `git diff --stat dados/` vazio e nenhuma chave versionada.

**Fora do escopo:** novas funcionalidades; testes automatizados, evals e deploy.

**Entregáveis:** `README.md` final, `CLAUDE.md` (seções 8 e 11) sincronizado, registro da verificação final.

**Subprojetos:** `.` (backend).

**Cobertura:** todos os critérios de aceite; passos 1 a 15.
