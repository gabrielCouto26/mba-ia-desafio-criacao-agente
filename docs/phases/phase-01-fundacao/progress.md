# phase-01-fundacao — Progress

**Status:** in_progress
**SIs:** 5/5 completed

### SI-01.1 — Inicializar o projeto uv e a configuração
- **Status:** completed
- **Tests:** 5/5 ACs ok (conteúdo do `.env.example` não lido por mim; ver observação)
- **Observations:**
  - `.env.example` foi criado pelo usuário (o Write e o `cat` foram negados por regra de permissão em `.env*`, não contornado). Existe, aparece como não rastreado (não está ignorado), mas o conteúdo (`GOOGLE_API_KEY=` e `GOOGLE_GENAI_USE_ENTERPRISE=`, sem valores) não foi conferido por mim; o usuário pode confirmar com `! cat .env.example`.
  - `uv init` gerou `requires-python = ">=3.15"` e `.python-version` `3.15`; ajustado para `>=3.12`, `.python-version` mantido conforme o plano. Removido o bloco `authors` gerado (continha e-mail pessoal; fork público).

### SI-01.2 — Infra: criar o schema e a conexão do armazenamento
- **Status:** completed
- **Tests:** curl: 5/5 ACs ok (verificação por comandos `uv run python`, sem API nem Gemini)
- **Observations:**
  - Criado `src/aurora/armazenamento.py` com `conectar()`, `transacao_escrita()`, `ArmazenamentoOcupado`, `proximo_codigo_dos_dados()` e `criar_schema()`; `estado/condominio.db` criado (ignorado pelo Git).
  - Verificado: `criar_schema()` duas vezes sem erro; `journal_mode=wal`; índice `UNIQUE … ON reservas(area, data) WHERE status = 'ativa'`; `contador.proximo = 4822` estável; `IntegrityError` com duas ativas e sucesso com a primeira cancelada (tudo em `ROLLBACK`, 0 linhas); `git diff --stat dados/` vazio.
  - Extra verificado: com outra conexão segurando `BEGIN IMMEDIATE`, `transacao_escrita` (timeout 0,2s) levanta `ArmazenamentoOcupado`.
  - Adicionados índices simples opcionais em `apartamento` (reservas e visitantes), previstos no Data Model.
  - Ferramentas `TaskCreate`/`TaskUpdate` indisponíveis nesta sessão; progresso acompanhado só pelo `progress.md`.

### SI-01.3 — Implementar as operações de reservas e visitantes
- **Status:** completed
- **Tests:** curl: 7/7 ACs ok (verificação por comandos `uv run python`, sem API nem Gemini; o último AC é a restauração do SI-01.4, ainda não rodada)
- **Observations:**
  - Adicionados em `src/aurora/armazenamento.py`: `ResultadoReserva`, `criar_reserva`, `cancelar_reserva`, `autorizar_visitante`, `listar_reservas_ativas`, `area_ocupada`, `listar_visitantes`. A recusa que exige ROLLBACK usa a exceção interna `_Recusa` (levantada dentro de `transacao_escrita`), para o ROLLBACK acontecer e o COMMIT não falhar.
  - `autorizar_visitante` reutiliza `ResultadoReserva` (sem `codigo`) como resultado tratável.
  - Verificado: reserva `RSV-4822` e segunda recusada `RESERVA_OCUPADA` (sem código/apto); disputa com dois processos `&` → um `ok` e outro `RESERVA_OCUPADA`, 1 reserva ativa, e o contador não avançou para a perdedora (4823 seguiu 4822); cancelamento de outro apto/duplo → `RESERVA_NAO_ENCONTRADA`; recriar após cancelar → `RSV-4825` (diferente do cancelado `RSV-4822`, que permanece `cancelada`); lock segurado por 8 s → `ARMAZENAMENTO_OCUPADO` após 5,0 s sem traceback e nada gravado.
  - O banco `estado/condominio.db` tem agora dados de teste (reservas `RSV-4822..4825`, visitante de teste); serão descartados por `uv run aurora-restaurar` (SI-01.4).

### SI-01.4 — Implementar o comando de restauração
- **Status:** completed
- **Tests:** curl: 5/5 ACs ok (comandos `uv run aurora-restaurar` + consultas SQLite, sem API nem Gemini)
- **Observations:**
  - Criado `src/aurora/restaurar.py` (`main()`); adicionado `restaurar_dados_iniciais()` em `src/aurora/armazenamento.py` (uma `transacao_escrita`, devolve contagens). `uv sync` não precisou rodar de novo; o script `aurora-restaurar` já estava no `pyproject.toml` do SI-01.1.
  - Verificado: 3 reservas (`RSV-1377`, `RSV-2950`, `RSV-4821`, todas `ativa`) e 2 visitantes (Marina Duarte, Paulo Nogueira); sujar (cancelar `RSV-1377`, criar `RSV-4826`, visitante de teste) e restaurar volta ao estado inicial; contador 4827 antes e depois (não diminui), próximo código `RSV-4827`; `git diff --stat dados/` vazio.
  - Clone limpo: `estado/` movido (não apagado) para o scratchpad, `aurora-restaurar` recriou o banco com schema, 3 reservas, 2 visitantes, `proximo = 4822`, `wal`. Depois o `estado/` original foi recolocado; o banco novo ficou no scratchpad.
  - Extra verificado: com outro processo segurando `BEGIN IMMEDIATE`, o comando imprime mensagem clara e sai com código 1, sem traceback.
  - Estado final do `estado/condominio.db`: restaurado, com contador em 4828 (as reservas de teste não voltam, mas o contador não diminui, como previsto).

### SI-01.5 — Expor as rotas de verificação e o comando de subida
- **Status:** completed
- **Tests:** curl: 5/5 ACs ok
- **Observations:**
  - Criado `src/aurora/api.py` (`app`, `Reserva`, `Visitante`, as duas rotas com `def`, `main()` com `carregar_env` + `criar_schema` + `uvicorn.run` em `127.0.0.1:8000`). Seção 8 do `CLAUDE.md` preenchida (`uv run aurora-api`, `uv run aurora-restaurar`, serviços externos: nenhum).
  - Verificado com a API no ar: `101/reservas` → `[{"codigo":"RSV-1377","area":"quadra","data":"2030-03-09"}] 200`; `302/visitantes` → `[{"nome":"Marina Duarte","data":"2030-03-16"}] 200`; apto `999` → `[] 200` nas duas rotas; após cancelar `RSV-1377` e criar `RSV-4828`, só a nova aparece, só com `codigo`/`area`/`data`.
  - G3 dos dados: Ctrl+C (SIGINT) encerrou sem traceback; subir de novo sem restaurar devolveu a mesma lista e o próximo código foi `RSV-4829` (não repetiu). Processos da API encerrados (porta 8000 livre).
  - Estado final: `uv run aurora-restaurar` rodado depois dos testes; contador segue acima de 4829.
