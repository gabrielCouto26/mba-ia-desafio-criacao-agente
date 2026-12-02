"""Comando `aurora-restaurar`: volta reservas e visitantes ao estado inicial de dados/."""

import sys

from aurora import armazenamento


def main() -> None:
    try:
        armazenamento.criar_schema()  # num clone limpo ainda não existe estado/
        reservas, visitantes = armazenamento.restaurar_dados_iniciais()
    except armazenamento.ArmazenamentoOcupado:
        print("Armazenamento ocupado por outro processo; tente novamente em instantes.", file=sys.stderr)
        sys.exit(1)
    print(f"Restaurado: {reservas} reservas e {visitantes} visitantes carregados de dados/.")


if __name__ == "__main__":
    main()
