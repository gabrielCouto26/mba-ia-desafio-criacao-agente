## Workflow

O projeto foi desenvolvido por um workflow de planejamento em pipeline, e você deve segui-lo. Cada estágio é uma skill do projeto e gera um artefato:

- Pesquisar opções e decidir o caminho técnico — **skill research** — artefato docs/decisions/technical-decisions-{slug}.md
- Consolidar o contexto da fase — **skill plan-context** — artefato docs/phases/phase-NN-{slug}/context.md
- Validar (inconsistências, decisões faltando, gaps) — **skill plan-validate** — artefato validation.md (veredito clean/dirty)
- Resolver pendências e fixar libs — **skill plan-resolve** — atualiza decisões/contexto + library-refs.md
- Gerar o plano executável — **skill plan-build** — artefato phase-NN-{slug}.md (SIs + Technical Specs + Dependency Map + Deliverables)
- Gerar specs de teste (opcional) — **skill plan-test**-specs — artefato specs de teste
- Implementar passo a passo — **skill implement** — artefato código + progress.md

Pontos do formato que você precisa respeitar:

- A fase é uma pasta (docs/phases/phase-NN-{slug}/) com context.md, validation.md, o plano phase-NN-{slug}.md e o progress.md — mais o library-refs.md quando a fase fixa bibliotecas novas. Use os templates das próprias skills (ex.: .claude/skills/plan-build/templates/) como referência de formato.
- O plano é organizado em Step Implementations (SI-NN.1, SI-NN.2, …) com as Technical Specifications (Data Model, API Contracts, Authorization Matrix, Error Catalog e, quando houver fila ou mensageria, Events/Messages), o Dependency Map e os Deliverables.
- O validation.md precisa terminar com status clean antes de implementar.
- Os sub-agents de leitura (.claude/agents/) são usados pelas skills por baixo dos panos: você não os invoca diretamente.
- Para quem usa outra ferramenta: produza os mesmos artefatos (decisões, contexto, validação, plano com SIs e Technical Specs, progresso), seguindo o mesmo encadeamento. O formato da pasta da fase é o contrato; a skill que o gera é detalhe da ferramenta.