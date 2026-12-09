# phase-03-confirmacao — Progress

**Status:** completed
**SIs:** 5/5 completed

### SI-03.1 — Pedir confirmação nas tools de cobrança e acesso
- **Status:** completed
- **Tests:** curl: 5/5 ACs ok
- **Observations:**
  - `_reserva_exige_confirmacao` imprime `True True False False` (salão, churrasqueira, quadra, piscina); nenhuma das duas tools tem parâmetro `apartamento` (`[]`).
  - Gemini real, 101: salão 2030-04-20 → `200`, nada gravado, evento `adk_request_confirmation` de autor `reservas` com `originalFunctionCall.name = reservar_espaco`. Joana Ribeiro 2030-04-21 ("já estou confirmando aqui") em sessão nova → não gravou, pedido de autor `visitantes` com `autorizar_visitante`. Quadra em sessão nova → grava na hora (`RSV-4835`), sem `adk_request_confirmation`.
  - **Comportamento do modelo (UX, não afeta G1):** com o pedido do salão deixado pendente na mesma sessão, a `aurora` re-delegou o salão a cada mensagem seguinte (pendências duplicadas, TD-04 aceita) e o `visitantes` chamado no mesmo turno em que `reservas` pausou para pedir confirmação não gerou pedido (a Joana só apareceu em sessão sem pendência aberta). Nada foi gravado sem aprovação em nenhum momento. No fluxo do avaliador os passos 7–8 resolvem a pendência antes do 11; observar de novo nos SIs 03.4/03.5.
  - Dados de teste deixados em `estado/` (quadra 2030-04-06 `RSV-4834` e 2030-04-07 `RSV-4835`); a restauração do SI-03.4 limpa. `dados/` intacto (`git diff --stat dados/` vazio).
  - Tarefas persistentes (`TaskCreate`) não estavam disponíveis nesta sessão; o acompanhamento ficou neste arquivo.

### SI-03.2 — Listar as pendências da sessão e montar a resposta na rota de mensagens
- **Status:** completed
- **Tests:** curl: 6/6 ACs ok (o ramo `503` foi exercitado só na verificação final, com lock de 70 s; com 15 s a rota esperou e respondeu `200`)
- **Observations:**
  - Passo 7 (1ª metade): `reservar_espaco` `{"area": "salao-de-festas", "data": "2030-04-20"}` em `confirmacoes_pendentes`; passo 11 (1ª metade): `autorizar_visitante` `{"nome": "Joana Ribeiro", "data": "2030-04-21"}` em sessão sem pendência aberta. Sessão nova do 101 com "Oi" → `[]` mesmo com pendência aberta em S1. `404` (sessão inexistente) e `422` (sem `texto`) ok.
  - Lock do `sessoes.db` (`BEGIN IMMEDIATE` por 15 s): `200`, sem `500` e sem traceback no log. Para exercitar o `503` seria preciso um lock mais longo que o timeout do serviço de sessões; ficou como item do "Caminho do 503" na verificação final.
  - **Comportamento do modelo:** com uma pendência aberta, cada nova mensagem em S1 ("Quais são as minhas reservas?", "Oi de novo") fez a `aurora` re-delegar o salão e gerou outra pendência com `id` novo (3 pendências do mesmo salão ao final) e `resposta` `""`. O `id` original seguiu listado, então o AC passa. É a duplicação aceita por confirmacao/TD-04, mas piora a UX; reavaliar nos SIs 03.4/03.5.
  - Desvio do plano: criei `responder(session_id, mensagem)` (roda `executar_runner`, relê a sessão e monta o corpo) para a rota de confirmações do SI-03.3 reaproveitar; `enviar_mensagem` só chama `responder`.

### SI-03.3 — Expor POST /sessoes/{session_id}/confirmacoes com validação do id e retomada no Runner
- **Status:** completed
- **Tests:** curl: 8/8 ACs ok
- **Observations:**
  - Passo 7: `confirmado:false` → `200`, pendência sai da lista, `GET /apartamentos/101/reservas` sem salão 2030-04-20. Passo 8: pedido repetido + `confirmado:true` → `200`, uma reserva do salão 2030-04-20 (`RSV-4836`); reenvio do mesmo `id` → `409`, continua uma só.
  - Retomada no especialista, nos eventos: `functionResponse adk_request_confirmation {"confirmed": true}` (autor `user`) seguido de `functionResponse reservar_espaco {"ok": true, ...}` (autor `reservas`); na negação, `reservar_espaco` devolve `"This tool call is rejected."` e nada é gravado. Funcionou sem `invocation_id` e sem `ResumabilityConfig`, como o plano previa (ainda sem reinício da API; isso é o SI-03.4).
  - Passo 9: `"id-inexistente"` → `409`, reservas do 101 sem mudança. `id` pendente de S1 enviado em S2 → `409`, e o mesmo `id` seguiu pendente e foi aprovado em S1 depois. `404` (sessão inexistente) e `422` (sem `confirmado`) ok.
  - Passo 11 (2ª metade): Joana Ribeiro 2030-04-21 não estava em `/101/visitantes` antes da aprovação e passou a estar depois. Sem traceback no log.
  - **Texto do modelo:** depois de aprovada, a `resposta` ainda diz "lembre-se de confirmar pelo sistema" (reserva e visitante). Dado correto (gravado), texto enganoso; é só instrução do especialista, não afeta G1. Candidato a ajuste de prompt.
  - O 409 cobre o cenário "id de outra sessão" porque `pendencias_da_sessao` só olha os eventos da própria sessão.

### SI-03.4 — Verificar G1 ponta a ponta com sessão persistida e reinício da API
- **Status:** completed
- **Tests:** curl: 6/6 ACs ok (Gemini real)
- **Observations:**
  - Fluxo rodado após `uv run aurora-restaurar` e API subida do zero, em S1 do 101. Passos 2–6: nenhuma resposta com `confirmacoes_pendentes` não vazia; `RSV-4821`/`Marina Duarte` ausentes dos eventos de S1 (0 ocorrências); 302 manteve `RSV-4821`; `RSV-1377` cancelada; quadra 2030-04-06 = `RSV-4837`.
  - Passo 7: pendência `reservar_espaco` `{"area": "salao-de-festas", "data": "2030-04-20"}`, negada → nada gravado. Passo 8: aprovada a pendência do pedido repetido → `RSV-4838`, exatamente uma reserva do salão em 2030-04-20; reenvio do mesmo `id` → `409`. Passo 9: `"id-inexistente"` → `409` sem mudar reservas; `/sessoes/sessao-inexistente/eventos` → `404`.
  - Passo 10 (S2 do 101, salão 2030-03-16): o modelo consultou a disponibilidade e recusou ("já está ocupado") sem gerar pendência; 101 sem salão em 03-16; `RSV-4821` fora dos eventos de S2 (0); nenhum `302` isolado nas respostas; 302 segue com `RSV-4821`.
  - **Aprovação após reinício (o teste que o README exige):** pendência da Joana Ribeiro criada em S1 (`adk-6c740e42…`) antes do Ctrl+C. Reinício sem restaurar: 56 eventos antes e depois, `cmp` idêntico. Nova mensagem listou a pendência com o mesmo `id`; aprovada depois do reinício → `200`, evento `functionResponse adk_request_confirmation {"confirmed": true}` (autor `user`) seguido de `functionResponse autorizar_visitante {"ok": true}` (autor `visitantes`). `GET /apartamentos/101/visitantes` lista Joana Ribeiro 2030-04-21 uma única vez; reenvio → `409`. Entre o pedido e a aprovação, `/101/visitantes` ficou `[]` apesar de "já estou confirmando aqui".
  - Passo 13 (partes desta fase): segundo reinício, 86 eventos antes e depois (`cmp` idêntico); nova mensagem `200` → 93 eventos. 101: quadra 2030-04-06 (`RSV-4837`) e salão 2030-04-20 (`RSV-4838`), sem `RSV-1377`, Joana 2030-04-21; códigos distintos entre si e de `RSV-1377`, `RSV-4821`, `RSV-2950`. `git diff --stat dados/` vazio. Sem traceback e sem `500` no log. O passo 12 (regulamento) é da Fase 04, fora deste SI.
  - **Duplicação de pendências (confirmacao/TD-04) é recorrente:** a cada mensagem com pendência aberta o modelo re-delega a ação (salão em S1 no passo 8; Joana depois do reinício). As duplicadas não foram aprovadas (a do salão virou a aprovação do passo 8; a da Joana foi negada), então nada executou duas vezes. Só afeta UX; se quiserem eliminar, ajustar a instrução da `aurora` ou abrir TD nova.
  - Texto do modelo após aprovação ainda diz "lembre-se de que a reserva fica pendente de confirmação pelo sistema" / "dependem do sistema", embora o dado esteja gravado (G1 não afetado).
  - Erro do meu helper de teste (não da API): o primeiro `lastid` não extraiu o `id` e a negação do passo 7 saiu com `id` vazio → `422` sem efeito; refeita com o `id` correto.
  - Latência: o passo 6 (reserva da quadra) levou mais de 2 min numa chamada (o retry do Gemini em `MODELO` pode chegar a 4 tentativas); as demais ficaram na faixa de segundos.

### SI-03.5 — Verificar a disputa de duas aprovações simultâneas (G5, passo 14)
- **Status:** completed
- **Tests:** curl: 5/5 ACs ok (Gemini real)
- **Observations:**
  - Três rodadas, cada uma com S3 (101) e S4 (201) novas, pendência `reservar_espaco` do salão em cada uma e soma `0` antes: 2030-05-11, 2030-05-18, 2030-05-25. Aprovações com `curl ... & curl ... & wait`: `200` e `200` nas três rodadas.
  - Vencedora e soma depois: 05-11 → S3/101 `RSV-4839`; 05-18 → S3/101 `RSV-4840`; 05-25 → S3/101 `RSV-4841`. Soma de `/101/reservas` + `/201/reservas` = 1 em cada data; o 201 continuou só com `RSV-2950`.
  - Perdedora (S4/201 nas três): tool devolveu `{"ok": false, "mensagem": "data indisponível"}` e a `resposta` foi uma recusa amigável ("já está ocupado", "não foi possível realizar a reserva... data já está ocupada"). Eventos da perdedora: 0 ocorrências do código do vencedor e 0 de `101`/"apartamento 101".
  - Sem traceback e sem `500` no log da API nas três rodadas.
  - **Limite do teste:** a S3 (101) venceu as três vezes, e o `curl` dela é o primeiro a sair no comando. Não provei que as duas gravações coincidiram no mesmo instante; o que garante a exclusividade é o índice parcial `UNIQUE(area, data) WHERE status='ativa'` no instante da gravação (G5), e o resultado seria o mesmo em qualquer ordem. Se quiserem uma prova de ordem inversa, inverter a ordem dos dois `curl` numa rodada extra.
  - Dados de teste restantes em `estado/` (salão 2030-04-20, 05-11, 05-18, 05-25 e quadra 2030-04-06 do 101, Joana 2030-04-21); `dados/` intacto. Restaurar com `uv run aurora-restaurar` quando for entregar.

## Verificação final (Deliverables)

- `uv sync --locked` ok (49 pacotes, nenhuma dependência nova); `google-adk==2.15.1` fixado.
- `git diff --stat dados/` vazio; `.env` não rastreado e ignorado; `.env.example` só com nomes (0 valores); padrão de chave (`AIza`) ausente dos arquivos rastreados, do `progress.md` e do log da API. Nenhuma chave impressa.
- API sobe com `uv run aurora-api`. Passo 1 após `uv run aurora-restaurar`: `/101/reservas` lista `RSV-1377` e `/302/visitantes` lista Marina Duarte; `/sessoes/sessao-inexistente/eventos` → `404`.
- Passos 2–6, 7, 8, 9, 10, 11, G3 com confirmação e 13 (parte desta fase): verificados com Gemini real no SI-03.4. Passo 14 (três rodadas): verificado no SI-03.5. O código não mudou entre esses SIs e a verificação final; não os reexecutei.
- **Caminho do `503` (exercitado):** `BEGIN IMMEDIATE` segurado 70 s em `estado/sessoes.db`; `POST /sessoes/{S}/mensagens` → `503 {"detail": "Sistema ocupado, tente de novo em instantes"}` depois de ~30 s; sem `500` e sem traceback no log.
- Passo 12 (regulamento) e 15 (README final) pertencem às Fases 04 e 05, fora desta fase.

## Seguimentos para o usuário (não tratados nesta fase)

- Pendências duplicadas: com pendência aberta, o modelo re-delega a ação a cada mensagem (confirmacao/TD-04 aceita). Se incomodar, ajustar a instrução da `aurora` ou abrir TD.
- Texto do modelo após aprovar ainda fala em "pendente de confirmação" ou "lembre-se de confirmar pelo sistema" (só UX).
- Disputa do passo 14: a S3 (101) venceu as três rodadas porque o `curl` dela sai primeiro; a garantia vem do índice parcial, mas a ordem inversa não foi testada.
- Latência: uma chamada do passo 6 passou de 2 min (retry do Gemini).
- `estado/` contém dados de teste; rodar `uv run aurora-restaurar` antes de entregar. `PROXIMOS_PASSOS.md` (chave ausente → 500) segue pendente.
