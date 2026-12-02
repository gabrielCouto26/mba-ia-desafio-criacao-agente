"""API do Residencial Aurora. Nesta fase: só as rotas de verificação, que leem o armazenamento direto."""

import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel

from aurora import armazenamento, config

app = FastAPI(title="Residencial Aurora")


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
