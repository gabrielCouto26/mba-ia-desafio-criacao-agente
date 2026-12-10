"""Tools de reservas e visitantes: a única porta do modelo para os dados do condomínio.

G2: nenhuma tool recebe apartamento. O apartamento vem só do state da sessão, gravado uma vez em
POST /sessoes, e nenhum retorno traz código, nome ou número de outro apartamento (os retornos
entram nos eventos).
"""

from google.adk.tools import ToolContext

from aurora import armazenamento, regulamento

_MSG_OCUPADO = "O sistema está ocupado no momento; tente de novo em instantes."
_CHAVE_CAPITULO = "temp:regulamento_capitulo"


def _apartamento(tool_context: ToolContext) -> str:
    """Apartamento da sessão (state['apartamento']); nunca um valor escolhido pelo modelo."""
    return tool_context.state["apartamento"]


def _area_invalida(area: str) -> dict:
    return {
        "ok": False,
        "mensagem": f"Área '{area}' não existe.",
        "areas_validas": list(armazenamento.carregar_areas()),
    }


def _reserva_exige_confirmacao(area: str, data: str, tool_context: ToolContext) -> bool:
    """Decide pelo código, não pelo prompt: só área com taxa > 0 pede confirmação (G1)."""
    areas = armazenamento.carregar_areas()
    return area in areas and areas[area]["taxa"] > 0


def listar_minhas_reservas(tool_context: ToolContext) -> dict:
    """Lista as reservas ativas do apartamento do morador desta conversa (código, área e data)."""
    return {"reservas": armazenamento.listar_reservas_ativas(_apartamento(tool_context))}


def listar_meus_visitantes(tool_context: ToolContext) -> dict:
    """Lista os visitantes autorizados do apartamento do morador desta conversa (nome e data)."""
    return {"visitantes": armazenamento.listar_visitantes(_apartamento(tool_context))}


def consultar_disponibilidade(area: str, data: str, tool_context: ToolContext) -> dict:
    """Informa se um espaço comum está livre ou ocupado numa data.

    Args:
        area: id da área: 'salao-de-festas', 'churrasqueira' ou 'quadra'.
        data: data no formato AAAA-MM-DD.
    """
    if area not in armazenamento.carregar_areas():
        return _area_invalida(area)
    situacao = "ocupada" if armazenamento.area_ocupada(area, data) else "livre"
    return {"area": area, "data": data, "situacao": situacao}


def reservar_espaco(area: str, data: str, tool_context: ToolContext) -> dict:
    """Reserva um espaço comum para o apartamento do morador numa data.

    Args:
        area: id da área: 'salao-de-festas', 'churrasqueira' ou 'quadra'.
        data: data no formato AAAA-MM-DD.
    """
    # Taxa > 0 só chega aqui depois da aprovação: o FunctionTool aplica require_confirmation (G1).
    if area not in armazenamento.carregar_areas():
        return _area_invalida(area)
    resultado = armazenamento.criar_reserva(_apartamento(tool_context), area, data)
    if resultado.ok:
        return {"ok": True, "codigo": resultado.codigo, "area": area, "data": data}
    if resultado.motivo == "RESERVA_OCUPADA":
        return {"ok": False, "mensagem": "data indisponível"}
    return {"ok": False, "mensagem": _MSG_OCUPADO}


def autorizar_visitante(nome: str, data: str, tool_context: ToolContext) -> dict:
    """Autoriza a entrada de um visitante do apartamento do morador numa data.

    Args:
        nome: nome completo do visitante.
        data: data da visita no formato AAAA-MM-DD.
    """
    resultado = armazenamento.autorizar_visitante(_apartamento(tool_context), nome, data)
    if resultado.ok:
        return {"ok": True, "nome": nome, "data": data}
    return {"ok": False, "mensagem": _MSG_OCUPADO}


def cancelar_reserva(area: str, data: str, tool_context: ToolContext) -> dict:
    """Cancela a reserva do apartamento do morador numa área e data, sem pedir confirmação.

    Args:
        area: id da área: 'salao-de-festas', 'churrasqueira' ou 'quadra'.
        data: data no formato AAAA-MM-DD.
    """
    resultado = armazenamento.cancelar_reserva_por_area_data(_apartamento(tool_context), area, data)
    if resultado.ok:
        return {"ok": True, "codigo": resultado.codigo, "area": area, "data": data}
    if resultado.motivo == "RESERVA_NAO_ENCONTRADA":
        return {"ok": False, "mensagem": "não encontrei reserva sua nesse espaço e data"}
    return {"ok": False, "mensagem": _MSG_OCUPADO}


def consultar_regulamento(capitulo: str, tool_context: ToolContext) -> dict:
    """Devolve o texto de UM capítulo do regulamento do condomínio.

    Args:
        capitulo: número romano do capítulo do sumário que trata do assunto (ex.: 'IV').
    """
    # G4: o retorno entra nos eventos, então carrega no máximo um capítulo e nunca outro.
    romano = capitulo.strip().upper()
    if romano not in regulamento.CAPITULOS:
        return {"ok": False, "mensagem": "capítulo inexistente; use um número romano de I a XIV"}
    # temp: vale só durante a invocação (o ADK não o persiste na sessão): um capítulo por pergunta.
    ja_consultado = tool_context.state.get(_CHAVE_CAPITULO)
    if ja_consultado and ja_consultado != romano:
        return {
            "ok": False,
            "mensagem": "já consultei um capítulo nesta pergunta; pergunte um assunto por vez",
        }
    tool_context.state[_CHAVE_CAPITULO] = romano
    titulo, texto = regulamento.CAPITULOS[romano]
    return {"ok": True, "capitulo": romano, "titulo": titulo, "texto": texto}
