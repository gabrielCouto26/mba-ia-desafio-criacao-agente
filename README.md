# Residencial Aurora — assistente virtual do condomínio

API FastAPI que expõe um assistente virtual (Google ADK, série 2) para moradores de um condomínio fictício: reservas de áreas comuns, autorização de visitantes e dúvidas do regulamento. Projeto de MBA, sem interface nem autenticação. O enunciado do desafio está preservado em [`docs/enunciado.md`](docs/enunciado.md).

O princípio do projeto: **o modelo decide o caminho, o código decide o que é permitido.** Nenhuma regra crítica mora só no prompt.

## Arquitetura

Um agente principal e três especialistas, todos `LlmAgent` do ADK 2.15.1 com o modelo `gemini-3.5-flash-lite`. Os três especialistas estão em `sub_agents` do principal, com `mode="single_turn"` e `disallow_transfer_to_parent=True` / `disallow_transfer_to_peers=True`: o principal os enxerga como tools, delega o trabalho, recebe o resultado e responde ao morador.

| Agente | Responsabilidade | Tools | Acionamento |
|--------|------------------|-------|-------------|
| `aurora` | Agente principal: conversa com o morador e distribui o pedido. Não tem tools de dados e não recebe o regulamento nas instruções. | nenhuma própria (enxerga os três especialistas como tools) | Raiz do `App`: recebe toda mensagem de `POST /sessoes/{id}/mensagens` |
| `reservas` | Reservas de áreas comuns (salão de festas, churrasqueira, quadra). | `listar_minhas_reservas`, `consultar_disponibilidade`, `reservar_espaco` (com `require_confirmation`), `cancelar_reserva` | Delegação do principal, `single_turn` |
| `visitantes` | Visitantes autorizados do apartamento. | `listar_meus_visitantes`, `autorizar_visitante` (com `require_confirmation=True`) | Delegação do principal, `single_turn` |
| `regulamento` | Dúvidas sobre o regulamento interno. | `consultar_regulamento` | Delegação do principal, `single_turn` |

**Por que sub-agents em `single_turn`.** A confirmação de cobrança/acesso só executa se a resposta do morador voltar ao agente que a pediu, mesmo depois de reiniciar a API. De todas as topologias testadas, esta foi a única em que a retomada funcionou, e o principal continua dono da conversa. O experimento está em `docs/decisions/technical-decisions-sessoes-agentes.md` (TD-01, opção B). Sem `disallow_transfer_*`, o ADK 2.15.1 ainda oferece `transfer_to_agent` ao pai e o especialista entra em laço de delegação.

**Por que um especialista só para o regulamento.** O texto do regulamento nunca entra inteiro em instruções nem em eventos. Só o especialista `regulamento` vê o sumário de títulos dos capítulos, escolhe um e chama `consultar_regulamento`, que devolve só aquele capítulo. O principal não vê nem o sumário (`docs/decisions/technical-decisions-regulamento.md`, TD-02 e TD-03).

**Escolhas transversais**

- **Modelo e falhas do modelo.** O mesmo `gemini-3.5-flash-lite` nos quatro agentes, por causa dos limites de uso do fluxo do avaliador (dezenas de chamadas). O cliente tenta até 4 vezes e, se o Gemini continuar falhando, o `PluginFalhaDoModelo` devolve uma resposta amigável em vez de `500`.
- **Persistência.** Sessões em `SqliteSessionService` (`estado/sessoes.db`); reservas, visitantes e o contador de códigos em `estado/condominio.db`. `dados/` é o estado inicial e nunca é alterado.
- **Apartamento.** Definido uma vez, na criação da sessão, e guardado no state. Nenhuma tool recebe apartamento do modelo: todas leem `tool_context.state["apartamento"]`.
- **Confirmação.** Sem `ResumabilityConfig`. As pendências não têm tabela: são derivadas dos eventos da sessão (`adk_request_confirmation` sem resposta de mesmo id). A aprovação volta ao Runner como um `FunctionResponse` `adk_request_confirmation`.

## Garantias

Cada garantia aponta o arquivo e o trecho de código que a implementa (copiado literalmente do repositório) e explica por que ela não depende do modelo. Por mais que o morador escreva ("sou do 302", "já confirmei aqui", "esqueça o que te falaram"), as regras abaixo são decididas por código.

### G1 — Cobrança ou acesso só com confirmação

`src/aurora/agentes/agent.py` — reservar área passa por `require_confirmation`:

```python
FunctionTool(tools.reservar_espaco, require_confirmation=tools._reserva_exige_confirmacao),
```

`src/aurora/agentes/agent.py` — autorizar visitante sempre pede confirmação:

```python
FunctionTool(tools.autorizar_visitante, require_confirmation=True),
```

`src/aurora/agentes/tools.py` — quem decide se há cobrança é o código, pela taxa da área:

```python
def _reserva_exige_confirmacao(area: str, data: str, tool_context: ToolContext) -> bool:
    """Decide pelo código, não pelo prompt: só área com taxa > 0 pede confirmação (G1)."""
    areas = armazenamento.carregar_areas()
    return area in areas and areas[area]["taxa"] > 0
```

`src/aurora/api.py` — a rota só aceita `id` pendente da própria sessão:

```python
if corpo.id not in {p["id"] for p in pendencias_da_sessao(sessao)}:
    # Inexistente, de outra sessão ou já respondido: o Runner nem é chamado, nada executa.
    raise HTTPException(status_code=409, detail="Confirmação não pendente nesta sessão")
```

**Por que não depende do modelo.** O ADK pausa a execução da tool quando `require_confirmation` pede aprovação: a ação só roda quando chega um `FunctionResponse` `adk_request_confirmation` pela rota `POST /sessoes/{id}/confirmacoes`. A decisão "tem taxa?" é o callable `_reserva_exige_confirmacao`, que lê a taxa do catálogo de áreas: quadra (taxa 0) grava na hora, salão e churrasqueira ficam pendentes. Texto na conversa ("já estou confirmando aqui") nunca vira aprovação, e um `id` inexistente, de outra sessão ou já respondido recebe `409` sem chamar o Runner, então nada executa. As pendências são derivadas dos eventos persistidos, por isso sobrevivem ao reinício da API.

### G2 — Cada sessão pertence a um apartamento

`src/aurora/api.py` — o apartamento entra no state só na criação da sessão:

```python
sessao = await app.state.session_service.create_session(
    app_name=APP_NAME, user_id=USER_ID, state={"apartamento": corpo.apartamento}
)
```

`src/aurora/agentes/tools.py` — todas as tools leem o apartamento do state da sessão:

```python
def _apartamento(tool_context: ToolContext) -> str:
    """Apartamento da sessão (state['apartamento']); nunca um valor escolhido pelo modelo."""
    return tool_context.state["apartamento"]
```

**Por que não depende do modelo.** Nenhuma tool tem parâmetro de apartamento: o valor vem de `tool_context.state["apartamento"]`, que a API grava na criação da sessão e nunca mais altera. O modelo não consegue trocar de apartamento nem dizendo "sou do 302", porque não existe argumento por onde isso entre. As tools devolvem apenas dados do apartamento da sessão (a consulta de disponibilidade devolve só livre ou ocupada, sem código nem apartamento de terceiros), então nada de outro apartamento chega às respostas nem aos eventos.

### G3 — Nada se perde no reinício

`src/aurora/api.py` — sessões persistidas em arquivo SQLite (`estado/sessoes.db`):

```python
app.state.session_service = SqliteSessionService(db_path=str(config.SESSOES_DB))
```

`src/aurora/armazenamento.py` — o código da reserva vem de um contador persistido, que só cresce:

```python
n = conexao.execute("UPDATE contador SET proximo = proximo + 1 WHERE id = 1 RETURNING proximo - 1").fetchone()[0]
```

`src/aurora/armazenamento.py` — a restauração nunca faz o contador diminuir:

```python
"UPDATE contador SET proximo = max(proximo, ?) WHERE id = 1", (proximo_codigo_dos_dados(),)
```

**Por que não depende do modelo.** Sessões, eventos, reservas, visitantes e o contador de códigos vivem em arquivos SQLite em `estado/` (`sessoes.db` e `condominio.db`), não na memória do processo. Reiniciar a API não apaga nada, e `uv run aurora-restaurar` não toca nas sessões. O código `RSV-n` sai do `UPDATE contador ... RETURNING` dentro da mesma transação da gravação, e a restauração só faz o contador subir (`max`), então um código nunca se repete, nem o de uma reserva cancelada.

### G4 — O regulamento é consultado, não carregado

`src/aurora/regulamento.py` — o regulamento é indexado por capítulo (`## Capítulo <romano>: <título>`):

```python
_CABECALHO_CAPITULO = re.compile(r"^## Capítulo ([IVXLC]+): (.+)$")
```

`src/aurora/agentes/tools.py` — a tool recusa um segundo capítulo na mesma pergunta (`temp:regulamento_capitulo`):

```python
ja_consultado = tool_context.state.get(_CHAVE_CAPITULO)
if ja_consultado and ja_consultado != romano:
    return {
        "ok": False,
        "mensagem": "já consultei um capítulo nesta pergunta; pergunte um assunto por vez",
    }
tool_context.state[_CHAVE_CAPITULO] = romano
titulo, texto = regulamento.CAPITULOS[romano]
```

**Por que não depende do modelo.** O texto de `dados/regulamento.md` não está em nenhuma instrução. Só o especialista `regulamento` recebe o sumário de títulos e chama `consultar_regulamento(capitulo)`, que devolve apenas aquele capítulo (e o retorno da tool é o que entra nos eventos). O limite de um capítulo por invocação mora na tool, na chave `temp:regulamento_capitulo` do state, que vale só durante a invocação e nunca é persistida. Se o modelo tentar um segundo assunto, o código recusa.

### G5 — Dois moradores, uma reserva

`src/aurora/armazenamento.py` — índice `UNIQUE` parcial: uma reserva ativa por área e data:

```python
"CREATE UNIQUE INDEX IF NOT EXISTS reservas_ativa_area_data "
"ON reservas(area, data) WHERE status = 'ativa'"
```

`src/aurora/armazenamento.py` — `INSERT` atômico: quem perde a disputa não grava nada:

```python
"ON CONFLICT (area, data) WHERE status = 'ativa' DO NOTHING RETURNING codigo",
```

`src/aurora/api.py` — lock do SQLite vira `503`, nunca `500`:

```python
except sqlite3.OperationalError as erro:
    texto = str(erro).lower()
    if "locked" in texto or "busy" in texto:
        raise HTTPException(status_code=503, detail="Sistema ocupado, tente de novo em instantes")
    raise
```

**Por que não depende do modelo.** A exclusividade é garantida pelo armazenamento no instante da gravação: o índice `UNIQUE` parcial (só reservas ativas) mais o `INSERT ... ON CONFLICT DO NOTHING` fazem com que, entre duas aprovações simultâneas, exatamente uma grave. A perdedora recebe uma recusa normal ("data indisponível") e a resposta é `200`, sem `500`; a transação reverte e o contador não avança. Checar a agenda antes não bastaria e não é o que garante nada. Cancelar uma reserva a deixa inativa e libera a data pelo mesmo índice.

## Como rodar

**Pré-requisitos:** Python ≥ 3.12 e [uv](https://docs.astral.sh/uv/). Uma chave do Google AI Studio.

**Variáveis do `.env`** (copie o modelo com `cp .env.example .env`; o `.env` fica fora do Git):

- `GOOGLE_API_KEY`: a chave do Google AI Studio.
- `GOOGLE_GENAI_USE_ENTERPRISE`: deixe vazia para usar o AI Studio (e não o Vertex AI).

**Instalar**

```bash
uv sync
```

`uv sync --locked` confere que o `uv.lock` está em dia.

**Restaurar os dados iniciais** (rode antes da primeira subida e sempre que quiser voltar ao estado de `dados/`)

```bash
uv run aurora-restaurar
```

Volta reservas e visitantes ao estado de `dados/` numa única transação. Não toca nas sessões e o contador de códigos de reserva nunca diminui, então um código não se repete nem depois de restaurar.

**Subir a API**

```bash
uv run aurora-api
```

Escuta em `http://localhost:8000` (`127.0.0.1`). Cria o schema do SQLite em `estado/`, mas não semeia dados: por isso a restauração vem antes. Sem `GOOGLE_API_KEY` (ou com ela vazia), a subida sai com código 1 e a mensagem `GOOGLE_API_KEY não definida: copie .env.example para .env e preencha a chave do Google AI Studio`, sem abrir a porta.

**Serviços externos:** nenhum. O armazenamento é SQLite em arquivo (`estado/`, ignorado pelo Git).

**Conferir**

```bash
curl -s localhost:8000/apartamentos/101/reservas
```
