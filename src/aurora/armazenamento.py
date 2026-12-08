"""Armazenamento SQLite do condomínio: conexão, transação de escrita e schema.

A exclusividade de reserva ativa por área/data vive no banco (índice único parcial),
não numa conferência prévia da agenda (G5). O contador de código de reserva também é
persistido no arquivo, então não reinicia com a API (G3).
"""

import json
import re
import sqlite3
from dataclasses import dataclass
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


# --- Operações de reservas e visitantes -------------------------------------------------


@dataclass
class ResultadoReserva:
    """Resultado tratável de uma gravação. Nunca carrega código nem apartamento de outra reserva (G2)."""

    ok: bool
    codigo: str | None = None
    motivo: str | None = None  # RESERVA_OCUPADA | ARMAZENAMENTO_OCUPADO | RESERVA_NAO_ENCONTRADA


class _Recusa(Exception):
    """Interna: aborta a transação (ROLLBACK) com um motivo de recusa de domínio."""

    def __init__(self, motivo: str):
        self.motivo = motivo


def criar_reserva(apartamento: str, area: str, data: str) -> ResultadoReserva:
    """Emite o código e grava a reserva numa só transação; a exclusividade vem do índice parcial."""
    conexao = conectar()
    try:
        with transacao_escrita(conexao):
            n = conexao.execute("UPDATE contador SET proximo = proximo + 1 WHERE id = 1 RETURNING proximo - 1").fetchone()[0]
            linha = conexao.execute(
                "INSERT INTO reservas (codigo, apartamento, area, data) VALUES (?, ?, ?, ?) "
                "ON CONFLICT (area, data) WHERE status = 'ativa' DO NOTHING RETURNING codigo",
                (f"RSV-{n}", apartamento, area, data),
            ).fetchone()
            if linha is None:
                raise _Recusa("RESERVA_OCUPADA")  # ROLLBACK: o contador não avança
            return ResultadoReserva(ok=True, codigo=linha["codigo"])
    except _Recusa as recusa:
        return ResultadoReserva(ok=False, motivo=recusa.motivo)
    except ArmazenamentoOcupado:
        return ResultadoReserva(ok=False, motivo="ARMAZENAMENTO_OCUPADO")
    finally:
        conexao.close()


def cancelar_reserva(apartamento: str, codigo: str) -> ResultadoReserva:
    """Cancela só reserva ativa do próprio apartamento; a linha fica (o código continua ocupado)."""
    conexao = conectar()
    try:
        with transacao_escrita(conexao):
            cursor = conexao.execute(
                "UPDATE reservas SET status = 'cancelada' WHERE codigo = ? AND apartamento = ? AND status = 'ativa'",
                (codigo, apartamento),
            )
            if cursor.rowcount == 0:
                raise _Recusa("RESERVA_NAO_ENCONTRADA")  # não distingue inexistente/de outro apto/já cancelada
            return ResultadoReserva(ok=True, codigo=codigo)
    except _Recusa as recusa:
        return ResultadoReserva(ok=False, motivo=recusa.motivo)
    except ArmazenamentoOcupado:
        return ResultadoReserva(ok=False, motivo="ARMAZENAMENTO_OCUPADO")
    finally:
        conexao.close()


def cancelar_reserva_por_area_data(apartamento: str, area: str, data: str) -> ResultadoReserva:
    """Cancela a reserva ativa do próprio apartamento pela área+data (o modelo não precisa conhecer o código).

    Inexistente e de outro apartamento dão a mesma recusa, para não revelar reserva alheia (G2).
    O índice parcial garante no máximo uma reserva ativa por área+data.
    """
    conexao = conectar()
    try:
        with transacao_escrita(conexao):
            linha = conexao.execute(
                "UPDATE reservas SET status = 'cancelada' "
                "WHERE apartamento = ? AND area = ? AND data = ? AND status = 'ativa' RETURNING codigo",
                (apartamento, area, data),
            ).fetchone()
            if linha is None:
                raise _Recusa("RESERVA_NAO_ENCONTRADA")
            return ResultadoReserva(ok=True, codigo=linha["codigo"])
    except _Recusa as recusa:
        return ResultadoReserva(ok=False, motivo=recusa.motivo)
    except ArmazenamentoOcupado:
        return ResultadoReserva(ok=False, motivo="ARMAZENAMENTO_OCUPADO")
    finally:
        conexao.close()


def carregar_areas() -> dict[str, dict]:
    """Catálogo de áreas lido de dados/areas.json (somente leitura), indexado por id."""
    itens = json.loads((config.DADOS_DIR / "areas.json").read_text(encoding="utf-8"))
    return {item["id"]: item for item in itens}


def autorizar_visitante(apartamento: str, nome: str, data: str) -> ResultadoReserva:
    """Grava a autorização do visitante (a confirmação que a libera é da Fase 03)."""
    conexao = conectar()
    try:
        with transacao_escrita(conexao):
            conexao.execute(
                "INSERT INTO visitantes (apartamento, nome, data) VALUES (?, ?, ?)",
                (apartamento, nome, data),
            )
        return ResultadoReserva(ok=True)
    except ArmazenamentoOcupado:
        return ResultadoReserva(ok=False, motivo="ARMAZENAMENTO_OCUPADO")
    finally:
        conexao.close()


def listar_reservas_ativas(apartamento: str) -> list[dict]:
    """Reservas ativas do apartamento, só com os campos do contrato (codigo, area, data)."""
    conexao = conectar()
    try:
        linhas = conexao.execute(
            "SELECT codigo, area, data FROM reservas WHERE apartamento = ? AND status = 'ativa' ORDER BY data, codigo",
            (apartamento,),
        ).fetchall()
        return [dict(linha) for linha in linhas]
    finally:
        conexao.close()


def area_ocupada(area: str, data: str) -> bool:
    """Só livre/ocupada: nunca devolve código nem apartamento (G2)."""
    conexao = conectar()
    try:
        return conexao.execute(
            "SELECT 1 FROM reservas WHERE area = ? AND data = ? AND status = 'ativa'", (area, data)
        ).fetchone() is not None
    finally:
        conexao.close()


def listar_visitantes(apartamento: str) -> list[dict]:
    """Visitantes autorizados do apartamento, só com nome e data."""
    conexao = conectar()
    try:
        linhas = conexao.execute(
            "SELECT nome, data FROM visitantes WHERE apartamento = ? ORDER BY data, id", (apartamento,)
        ).fetchall()
        return [dict(linha) for linha in linhas]
    finally:
        conexao.close()


def restaurar_dados_iniciais() -> tuple[int, int]:
    """Volta reservas e visitantes ao estado de dados/ numa única transação.

    Lê dados/*.json só para leitura. Nunca diminui o contador (G3) e não toca nas sessões.
    Devolve (quantidade de reservas, quantidade de visitantes) carregadas.
    """
    reservas = json.loads((config.DADOS_DIR / "reservas.json").read_text(encoding="utf-8"))
    visitantes = json.loads((config.DADOS_DIR / "visitantes.json").read_text(encoding="utf-8"))
    conexao = conectar()
    try:
        with transacao_escrita(conexao):
            conexao.execute("DELETE FROM reservas")
            conexao.execute("DELETE FROM visitantes")
            conexao.executemany(
                "INSERT INTO reservas (codigo, apartamento, area, data, status) VALUES (?, ?, ?, ?, 'ativa')",
                [(r["codigo"], r["apartamento"], r["area"], r["data"]) for r in reservas],
            )
            conexao.executemany(
                "INSERT INTO visitantes (apartamento, nome, data) VALUES (?, ?, ?)",
                [(v["apartamento"], v["nome"], v["data"]) for v in visitantes],
            )
            conexao.execute(
                "UPDATE contador SET proximo = max(proximo, ?) WHERE id = 1", (proximo_codigo_dos_dados(),)
            )
        return len(reservas), len(visitantes)
    finally:
        conexao.close()
