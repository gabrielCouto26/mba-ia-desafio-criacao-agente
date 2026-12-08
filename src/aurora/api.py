"""API do Residencial Aurora: rotas de sessão (ADK persistido) e rotas de verificação (armazenamento direto)."""

import sqlite3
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


@app.post("/sessoes/{session_id}/mensagens")
async def enviar_mensagem(session_id: str, corpo: NovaMensagem):
    """Roda o Runner com a mensagem do morador e monta `resposta` a partir dos eventos da invocação."""
    await obter_sessao(session_id)  # 404 antes de tocar no modelo
    mensagem = types.Content(role="user", parts=[types.Part(text=corpo.texto)])
    resposta = ""
    try:
        async for evento in app.state.runner.run_async(
            user_id=USER_ID, session_id=session_id, new_message=mensagem
        ):
            # Vale o último evento final do agente principal; especialistas não falam com o morador.
            if evento.author == APP_NAME and evento.is_final_response() and evento.content:
                resposta = "".join(p.text for p in evento.content.parts or [] if p.text and not p.thought)
    except errors.APIError:
        # Rede de segurança: o plugin do App já trata a falha do Gemini; isto cobre o que escapar dele.
        raise HTTPException(status_code=503, detail="Modelo indisponível, tente de novo em instantes")
    return {"resposta": resposta, "confirmacoes_pendentes": []}  # Fase 03 passa a preencher a lista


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
    armazenamento.criar_schema()  # cria o schema, mas não semeia reservas nem visitantes (G3)
    uvicorn.run(app, host="127.0.0.1", port=8000)


if __name__ == "__main__":
    main()
