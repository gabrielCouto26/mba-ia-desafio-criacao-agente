"""Armazenamento SQLite do condomínio: conexão, transação de escrita e schema.

A exclusividade de reserva ativa por área/data vive no banco (índice único parcial),
não numa conferência prévia da agenda (G5). O contador de código de reserva também é
persistido no arquivo, então não reinicia com a API (G3).
"""

import json
import re
import sqlite3
from contextlib import contextmanager

from aurora import config


class ArmazenamentoOcupado(Exception):
    """Lock do SQLite esgotado (timeout) ao escrever; as operações viram a recusa ARMAZENAMENTO_OCUPADO."""


def conectar() -> sqlite3.Connection:
    """Abre uma conexão nova (uma por operação), com transações explícitas e linhas acessíveis por nome."""
    config.ESTADO_DIR.mkdir(parents=True, exist_ok=True)
    conexao = sqlite3.connect(config.CONDOMINIO_DB, timeout=5.0, isolation_level=None)
    conexao.row_factory = sqlite3.Row
    return conexao


def _e_lock(erro: sqlite3.OperationalError) -> bool:
    mensagem = str(erro).lower()
    return "locked" in mensagem or "busy" in mensagem


@contextmanager
def transacao_escrita(conexao: sqlite3.Connection):
    """BEGIN IMMEDIATE ... COMMIT; ROLLBACK em qualquer exceção.

    Lock esgotado vira ArmazenamentoOcupado (nunca exceção crua para a rota).
    """
    try:
        conexao.execute("BEGIN IMMEDIATE")
        try:
            yield conexao
            conexao.execute("COMMIT")
        except BaseException:
            if conexao.in_transaction:
                conexao.execute("ROLLBACK")
            raise
    except sqlite3.OperationalError as erro:
        if _e_lock(erro):
            raise ArmazenamentoOcupado(str(erro)) from erro
        raise


def proximo_codigo_dos_dados() -> int:
    """Maior número de código RSV-{n} em dados/reservas.json + 1 (somente leitura de dados/)."""
    itens = json.loads((config.DADOS_DIR / "reservas.json").read_text(encoding="utf-8"))
    numeros = [int(m.group(1)) for item in itens if (m := re.fullmatch(r"RSV-(\d+)", item["codigo"]))]
    return max(numeros, default=0) + 1


def criar_schema() -> None:
    """Cria tabelas, índice parcial e semeia o contador. Idempotente; não semeia reservas nem visitantes."""
    conexao = conectar()
    try:
        conexao.execute("PRAGMA journal_mode=WAL")
        with transacao_escrita(conexao):
            conexao.execute(
                """
                CREATE TABLE IF NOT EXISTS reservas (
                    codigo TEXT PRIMARY KEY NOT NULL,
                    apartamento TEXT NOT NULL,
                    area TEXT NOT NULL,
                    data TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'ativa' CHECK (status IN ('ativa', 'cancelada'))
                )
                """
            )
            conexao.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS reservas_ativa_area_data "
                "ON reservas(area, data) WHERE status = 'ativa'"
            )
            conexao.execute("CREATE INDEX IF NOT EXISTS reservas_apartamento ON reservas(apartamento)")
            conexao.execute(
                """
                CREATE TABLE IF NOT EXISTS visitantes (
                    id INTEGER PRIMARY KEY,
                    apartamento TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    data TEXT NOT NULL
                )
                """
            )
            conexao.execute("CREATE INDEX IF NOT EXISTS visitantes_apartamento ON visitantes(apartamento)")
            conexao.execute(
                """
                CREATE TABLE IF NOT EXISTS contador (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    proximo INTEGER NOT NULL
                )
                """
            )
            conexao.execute(
                "INSERT OR IGNORE INTO contador (id, proximo) VALUES (1, ?)",
                (proximo_codigo_dos_dados(),),
            )
    finally:
        conexao.close()
