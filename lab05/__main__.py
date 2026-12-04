"""`python -m lab05`, da raiz do repositório: gera o dashboard dos dados versionados."""

from __future__ import annotations

from lab05.dashboard.pagina import gerar


def main() -> int:
    print(f"dashboard em {gerar()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
