"""Índice em memória do regulamento do condomínio, recortado por capítulo (G4).

O arquivo ``dados/regulamento.md`` é lido uma única vez, na importação. Cada
capítulo (``## Capítulo <romano>: <título>``) vira uma entrada independente:
quem consulta recebe um capítulo por vez, nunca o documento inteiro.
Sem dependência do ADK.
"""

import re

from aurora.config import DADOS_DIR

_CABECALHO_CAPITULO = re.compile(r"^## Capítulo ([IVXLC]+): (.+)$")


def _indexar(conteudo: str) -> dict[str, tuple[str, str]]:
    """Monta ``romano -> (titulo, texto)``, na ordem do arquivo."""
    capitulos: dict[str, tuple[str, str]] = {}
    romano = titulo = None
    linhas: list[str] = []

    def fechar() -> None:
        if romano is not None:
            capitulos[romano] = (titulo, "\n".join(linhas).strip())

    for linha in conteudo.splitlines():
        if linha.startswith("## "):
            # Qualquer "## " encerra o capítulo anterior; só os capítulos viram entrada.
            fechar()
            romano = titulo = None
            linhas = []
            achado = _CABECALHO_CAPITULO.match(linha)
            if achado:
                romano, titulo = achado.group(1), achado.group(2).strip()
        elif romano is not None:
            linhas.append(linha)
    fechar()
    return capitulos


CAPITULOS: dict[str, tuple[str, str]] = _indexar(
    (DADOS_DIR / "regulamento.md").read_text(encoding="utf-8")
)

if not CAPITULOS:
    raise RuntimeError(
        "Nenhum capítulo '## Capítulo <romano>: <título>' encontrado em dados/regulamento.md"
    )


def sumario() -> str:
    """Uma linha '<romano> — <título>' por capítulo, só para a instrução do especialista."""
    return "\n".join(f"{romano} — {titulo}" for romano, (titulo, _) in CAPITULOS.items())
