"""Coleta com o OWASP ZAP, por Docker, contra o alvo local.

Usa o `zap-api-scan.py` da imagem oficial fixada, alimentado pelo OpenAPI que o FastAPI expõe, grava
o relatório cru (JSON) e o tempo, e normaliza os achados para o formato comum.

`python -m lab05.coleta.zap` escreve `lab05/data/zap/` e `lab05/data/achados_zap.json`.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

from lab05.coleta.comum import DATA, achado, gravar_json, ler_json

IMAGEM = "ghcr.io/zaproxy/zaproxy:2.16.1"
# De dentro do container, o host é host.docker.internal (Docker Desktop no macOS).
OPENAPI_CONTAINER = "http://host.docker.internal:8000/openapi.json"
SAIDA_DIR = DATA / "zap"
RELATORIO = SAIDA_DIR / "zap_report.json"
NORMALIZADO = DATA / "achados_zap.json"
TEMPO = SAIDA_DIR / "tempo.json"

# riskcode do ZAP: 0 info, 1 baixo, 2 médio, 3 alto.
SEVERIDADE = {"0": "info", "1": "baixa", "2": "media", "3": "alta"}


def _rota(uri: str) -> str:
    try:
        return urlparse(uri).path or "/"
    except ValueError:
        return "/"


def rodar() -> dict:
    SAIDA_DIR.mkdir(parents=True, exist_ok=True)
    # O zap-api-scan grava o relatório em /zap/wrk (montado na pasta de saída).
    cmd = [
        "docker", "run", "--rm",
        "-v", f"{SAIDA_DIR}:/zap/wrk:rw",
        IMAGEM,
        "zap-api-scan.py",
        "-t", OPENAPI_CONTAINER,
        "-f", "openapi",
        "-J", "zap_report.json",
    ]
    inicio = time.monotonic()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    segundos = round(time.monotonic() - inicio, 2)
    (SAIDA_DIR / "zap.stdout.txt").write_text(proc.stdout, encoding="utf-8")
    (SAIDA_DIR / "zap.stderr.txt").write_text(proc.stderr, encoding="utf-8")
    gravar_json(TEMPO, {"ferramenta": "zap", "segundos": segundos, "imagem": IMAGEM})
    # 0 = sem achado, 1 = warnings, 2 = falhas: todos são rodada válida.
    return {"segundos": segundos, "returncode": proc.returncode}


def normalizar() -> list[dict]:
    relatorio = ler_json(RELATORIO)
    achados = []
    for site in relatorio.get("site", []):
        for alerta in site.get("alerts", []):
            nome = alerta.get("name") or alerta.get("alert", "desconhecido")
            sev = SEVERIDADE.get(str(alerta.get("riskcode", "0")), "info")
            instancias = alerta.get("instances") or [{}]
            rotas = {_rota(i.get("uri", "")) for i in instancias}
            from lab05.coleta.mapa_owasp import categoria_de
            for rota in sorted(rotas):
                achados.append(achado("zap", rota, categoria_de(nome), nome, sev))
    return achados


def main() -> int:
    if not RELATORIO.exists():
        print("rodando ZAP via docker (varredura ativa de API, pode demorar)...")
        res = rodar()
        print(f"ZAP terminou em {res['segundos']}s (returncode {res['returncode']})")
    achados = normalizar()
    gravar_json(NORMALIZADO, achados)
    print(f"{len(achados)} achados normalizados -> {NORMALIZADO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
