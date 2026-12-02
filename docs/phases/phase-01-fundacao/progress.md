# phase-01-fundacao — Progress

**Status:** in_progress
**SIs:** 2/5 completed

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
- **Status:** pending
- **Tests:** no checks yet
- **Observations:** none

### SI-01.4 — Implementar o comando de restauração
- **Status:** pending
- **Tests:** no checks yet
- **Observations:** none

### SI-01.5 — Expor as rotas de verificação e o comando de subida
- **Status:** pending
- **Tests:** no checks yet
- **Observations:** none
