"""Caminhos fixos do projeto e carga do .env."""

from pathlib import Path

from dotenv import load_dotenv

# Raiz do projeto resolvida a partir deste arquivo (src/aurora/config.py), não do cwd.
RAIZ = Path(__file__).resolve().parents[2]
DADOS_DIR = RAIZ / "dados"
ESTADO_DIR = RAIZ / "estado"
CONDOMINIO_DB = ESTADO_DIR / "condominio.db"
SESSOES_DB = ESTADO_DIR / "sessoes.db"


def carregar_env() -> None:
    """Carrega o .env da raiz sem sobrescrever variáveis já definidas; .env ausente não é erro."""
    load_dotenv(RAIZ / ".env", override=False)
