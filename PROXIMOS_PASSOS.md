# Próximos passos — o que você precisa fazer

Estado em 2026-12-08: Fase 02 com SI-02.1 a SI-02.5 implementados (5/6). O **SI-02.6**
(verificação ponta a ponta com o Gemini real) está **bloqueado por falta de chave**.
Detalhes e comandos usados em `docs/phases/phase-02-sessoes-agentes/progress.md`.

## 1. Configurar a chave do Gemini (bloqueio atual)

1. Gere uma chave no Google AI Studio (https://aistudio.google.com/apikey).
2. Copie o modelo de variáveis: `cp .env.example .env`
3. Edite `.env` e preencha `GOOGLE_API_KEY=<sua chave>`.
   - O `.env` está no `.gitignore`; nunca versione, imprima nem cole a chave em logs.
   - Confira no `.env.example` se a flag de backend (AI Studio, não Vertex) está com o nome
     certo para o ADK 2.15.1 (CLAUDE.md §7).
4. Confirme que o modelo `gemini-3.5-flash-lite` existe na sua chave (pendência da SI-02.3):

   ```bash
   uv run python - <<'EOF'
   from aurora import config
   config.carregar_env()
   from google import genai
   client = genai.Client()  # guardar em variável: inline o cliente HTTP é fechado antes da listagem
   print([m.name for m in client.models.list() if "flash-lite" in m.name])
   EOF
   ```

   Se der `API_KEY_INVALID`, confira se o shell não exporta uma `GOOGLE_API_KEY` antiga
   (`carregar_env` usa `override=False`, então a variável do shell vence o `.env`).

   Se não aparecer, troque a constante `MODELO` em `src/aurora/agentes/agent.py` e registre a
   revisão em `docs/decisions/technical-decisions-sessoes-agentes.md` (TD-09).

## 2. Retomar a implementação

```
/implement SI-02.6
```

Ele roda os passos 2–6 e a parte do passo 10 do README, e depois o reinício da API. Registra
tudo em `progress.md`. Depois dele, o `/implement` pergunta se roda a verificação final da fase.

## 3. Decisão pendente (sua)

Chave **ausente** gera `ValueError: No API key was provided`, que não é `APIError`, e a rota
`POST /sessoes/{id}/mensagens` responde `500`. Chave **inválida** já vira `200` com
"estou com instabilidade, tente de novo em instantes". Escolha:

- **Falhar cedo:** `aurora-api` recusa subir sem `GOOGLE_API_KEY`, com mensagem clara; ou
- **Aceitar:** tratar como erro de configuração e manter o `500`.

## 4. Testar na mão (depois que houver chave)

```bash
uv run aurora-restaurar        # estado inicial
uv run aurora-api              # sobe em http://localhost:8000 (Ctrl+C para parar)
```

Em outro terminal:

```bash
B=localhost:8000
S=$(curl -s -X POST $B/sessoes -H 'Content-Type: application/json' -d '{"apartamento": "101"}' \
  | python3 -c "import sys,json;print(json.load(sys.stdin)['session_id'])")
curl -s -X POST $B/sessoes/$S/mensagens -H 'Content-Type: application/json' \
  -d '{"texto": "Quais são as minhas reservas?"}'
curl -s $B/sessoes/$S/eventos | python3 -m json.tool | head -60
curl -s $B/apartamentos/101/reservas
```

Sem chave você ainda consegue testar: `POST /sessoes` (201), `422` com apartamento vazio,
`GET /sessoes/{id}/eventos` (200 / 404) e as rotas `/apartamentos/{apto}/...`.

Ao terminar os testes, restaure o estado e confira que `dados/` não mudou:

```bash
uv run aurora-restaurar
git diff --stat dados/         # deve sair vazio
```

## 5. Depois da Fase 02

Fases seguintes, cada uma pelo pipeline (`docs/workflow.md`):
03 confirmação (G1) → 04 regulamento (G4) → 05 entrega (README final).
Começa por `/research 03` (ver `docs/project-plan.md`).

## Observações

- `git push` está bloqueado em `.claude/settings.json`; só na entrega final, quando você pedir.
- Aviso do ADK na subida (`context_cache_config` ausente) é só otimização de cache; não afeta as garantias.
