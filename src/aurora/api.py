"""API do Residencial Aurora: rotas de sessão (ADK persistido) e rotas de verificação (armazenamento direto)."""

import os
import sqlite3
import sys
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, HTTPException
from google.adk.runners import Runner
from google.adk.sessions.sqlite_session_service import SqliteSessionService
from google.genai import errors, types
from pydantic import BaseModel, Field

from aurora import armazenamento, config
from aurora.agentes import app as app_adk

# Identidade fixa das sessões no ADK (sessoes-agentes/TD-03): o morador é anônimo, o apartamento vai no state.
APP_NAME = "aurora"
USER_ID = "morador"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Cria uma única vez o serviço de sessões (SQLite em WAL) e o Runner sobre o App do ADK."""
    config.ESTADO_DIR.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(config.SESSOES_DB)
    try:
        conexao.execute("PRAGMA journal_mode=WAL")
    finally:
        conexao.close()
    app.state.session_service = SqliteSessionService(db_path=str(config.SESSOES_DB))
    app.state.runner = Runner(app=app_adk, session_service=app.state.session_service)
    yield
    await app.state.session_service.close()


app = FastAPI(title="Residencial Aurora", lifespan=lifespan)


class NovaSessao(BaseModel):
    apartamento: str = Field(min_length=1)


class NovaMensagem(BaseModel):
    texto: str


class NovaConfirmacao(BaseModel):
    id: str
    confirmado: bool


async def obter_sessao(session_id: str):
    """Sessão do ADK ou 404 (sessão inexistente)."""
    sessao = await app.state.session_service.get_session(
        app_name=APP_NAME, user_id=USER_ID, session_id=session_id
    )
    if sessao is None:
        raise HTTPException(status_code=404, detail="Sessão não encontrada")
    return sessao


@app.post("/sessoes", status_code=201)
async def criar_sessao(corpo: NovaSessao):
    """Cria a sessão fixando o apartamento no state; é a única vez que ele é escrito (G2)."""
    sessao = await app.state.session_service.create_session(
        app_name=APP_NAME, user_id=USER_ID, state={"apartamento": corpo.apartamento}
    )
    return {"session_id": sessao.id}


PEDIDO_CONFIRMACAO = "adk_request_confirmation"  # REQUEST_CONFIRMATION_FUNCTION_CALL_NAME do ADK

# Campos do call original que podem aparecer na API, por ação (G2: só área+data ou nome+data).
DETALHES_POR_ACAO = {
    "reservar_espaco": ("area", "data"),
    "autorizar_visitante": ("nome", "data"),
}


def pendencias_da_sessao(sessao) -> list[dict]:
    """Confirmações pedidas e ainda não respondidas, reconstruídas dos eventos da sessão (G1).

    Pedido = function_call `adk_request_confirmation`; resposta = function_response com o mesmo id.
    Nada é guardado à parte: a sessão persistida é a fonte da verdade, então a lista sobrevive a reinícios.
    """
    pedidos: list = []
    respondidos: set[str] = set()
    for evento in sessao.events:
        for chamada in evento.get_function_calls():
            if chamada.name == PEDIDO_CONFIRMACAO:
                pedidos.append(chamada)
        for resposta in evento.get_function_responses():
            if resposta.name == PEDIDO_CONFIRMACAO:
                respondidos.add(resposta.id)
    pendentes = []
    for pedido in pedidos:
        if pedido.id in respondidos:
            continue
        original = pedido.args["originalFunctionCall"]
        campos = DETALHES_POR_ACAO.get(original["name"], ())
        pendentes.append(
            {
                "id": pedido.id,
                "acao": original["name"],
                "detalhes": {k: v for k, v in original["args"].items() if k in campos},
            }
        )
    return pendentes


def _texto(evento) -> str:
    partes = evento.content.parts if evento.content else None
    return "".join(p.text for p in partes or [] if p.text and not p.thought)


def montar_resposta(eventos) -> str:
    """`resposta` da invocação: último final do principal com texto; senão último final com texto; senão ''."""
    finais = [e for e in eventos if e.is_final_response() and _texto(e)]
    do_principal = [e for e in finais if e.author == APP_NAME]
    escolhido = do_principal or finais
    return _texto(escolhido[-1]) if escolhido else ""


async def executar_runner(session_id: str, mensagem: types.Content) -> list:
    """Roda o Runner e devolve os eventos da invocação; lock do SQLite e falha do Gemini viram 503."""
    eventos = []
    try:
        async for evento in app.state.runner.run_async(
            user_id=USER_ID, session_id=session_id, new_message=mensagem
        ):
            eventos.append(evento)
    except sqlite3.OperationalError as erro:
        texto = str(erro).lower()
        if "locked" in texto or "busy" in texto:
            raise HTTPException(status_code=503, detail="Sistema ocupado, tente de novo em instantes")
        raise
    except errors.APIError:
        # Rede de segurança: o plugin do App já trata a falha do Gemini; isto cobre o que escapar dele.
        raise HTTPException(status_code=503, detail="Modelo indisponível, tente de novo em instantes")
    return eventos


async def responder(session_id: str, mensagem: types.Content) -> dict:
    """Roda o Runner e monta o corpo comum das rotas de mensagens e confirmações."""
    eventos = await executar_runner(session_id, mensagem)
    sessao = await obter_sessao(session_id)  # relê: as pendências são de toda a sessão, não só da invocação
    return {"resposta": montar_resposta(eventos), "confirmacoes_pendentes": pendencias_da_sessao(sessao)}


@app.post("/sessoes/{session_id}/mensagens")
async def enviar_mensagem(session_id: str, corpo: NovaMensagem):
    """Roda o Runner com a mensagem do morador; devolve a resposta e todas as confirmações pendentes."""
    await obter_sessao(session_id)  # 404 antes de tocar no modelo
    mensagem = types.Content(role="user", parts=[types.Part(text=corpo.texto)])
    return await responder(session_id, mensagem)


@app.post("/sessoes/{session_id}/confirmacoes")
async def responder_confirmacao(session_id: str, corpo: NovaConfirmacao):
    """Única porta de aprovação (G1): só aceita `id` pendente desta sessão e devolve a resposta ao Runner."""
    sessao = await obter_sessao(session_id)
    if corpo.id not in {p["id"] for p in pendencias_da_sessao(sessao)}:
        # Inexistente, de outra sessão ou já respondido: o Runner nem é chamado, nada executa.
        raise HTTPException(status_code=409, detail="Confirmação não pendente nesta sessão")
    # Resposta ao function_call `adk_request_confirmation`: o ADK acha a invocação pelo id e retoma
    # no agente que pediu (executa a tool se confirmed=true; não executa se false).
    mensagem = types.Content(
        role="user",
        parts=[
            types.Part(
                function_response=types.FunctionResponse(
                    id=corpo.id, name=PEDIDO_CONFIRMACAO, response={"confirmed": corpo.confirmado}
                )
            )
        ],
    )
    return await responder(session_id, mensagem)


@app.get("/sessoes/{session_id}/eventos")
async def eventos_da_sessao(session_id: str):
    """Todos os eventos da sessão, em ordem, no mesmo formato do api_server do ADK."""
    sessao = await obter_sessao(session_id)
    return [e.model_dump(mode="json", by_alias=True, exclude_none=True) for e in sessao.events]


class Reserva(BaseModel):
    codigo: str
    area: str
    data: str


class Visitante(BaseModel):
    nome: str
    data: str


@app.get("/apartamentos/{apto}/reservas", response_model=list[Reserva])
def reservas_do_apartamento(apto: str):
    """Reservas ativas do apartamento (apartamento inexistente ou sem reservas → [])."""
    return armazenamento.listar_reservas_ativas(apto)


@app.get("/apartamentos/{apto}/visitantes", response_model=list[Visitante])
def visitantes_do_apartamento(apto: str):
    """Visitantes autorizados do apartamento (apartamento inexistente ou sem visitantes → [])."""
    return armazenamento.listar_visitantes(apto)


def main() -> None:
    config.carregar_env()
    if not os.environ.get("GOOGLE_API_KEY", "").strip():
        print(
            "GOOGLE_API_KEY não definida: copie .env.example para .env "
            "e preencha a chave do Google AI Studio",
            file=sys.stderr,
        )
        sys.exit(1)
    armazenamento.criar_schema()  # cria o schema, mas não semeia reservas nem visitantes (G3)
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
