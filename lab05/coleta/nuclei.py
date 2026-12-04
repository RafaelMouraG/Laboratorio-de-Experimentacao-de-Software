"""Coleta com o Nuclei, por Docker, contra o alvo local.

Roda a imagem oficial fixada, aponta para o backend na máquina host, grava a saída crua (JSONL) e o
tempo, e normaliza os achados para o formato comum. Os templates ficam num volume Docker para a
versão não mudar de uma rodada para outra.

`python -m lab05.coleta.nuclei` escreve `lab05/data/nuclei/` e `lab05/data/achados_nuclei.json`.
"""

from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

from lab05.coleta.comum import DATA, achado, gravar_json
from lab05.coleta.mapa_owasp import categoria_de

IMAGEM = "projectdiscovery/nuclei:v3.11.1"
VOLUME_TEMPLATES = "lab05-nuclei-templates"
# De dentro do container, o host é host.docker.internal (Docker Desktop no macOS).
HOST_CONTAINER = "http://host.docker.internal:8000"
OPENAPI = DATA / "openapi.json"
SAIDA_DIR = DATA / "nuclei"
URLS = SAIDA_DIR / "urls.txt"
RAW = SAIDA_DIR / "nuclei.jsonl"
NORMALIZADO = DATA / "achados_nuclei.json"
TEMPO = SAIDA_DIR / "tempo.json"

SEVERIDADE = {"info": "info", "low": "baixa", "medium": "media", "high": "alta", "critical": "alta", "unknown": "info"}


def _rota(url: str) -> str:
    try:
        p = urlparse(url).path or "/"
    except ValueError:
        return "/"
    return p or "/"


def _urls_do_openapi() -> list[str]:
    """Monta a lista de URLs a varrer a partir do openapi.json, para o Nuclei ver a mesma
    superfície que o ZAP. Placeholders de id viram 1; a lista é deduplicada."""
    paths = json.loads(OPENAPI.read_text(encoding="utf-8")).get("paths", {})
    urls = {HOST_CONTAINER + "/"}
    for p in paths:
        urls.add(HOST_CONTAINER + re.sub(r"\{[^}]+\}", "1", p))
    return sorted(urls)


def rodar() -> dict:
    SAIDA_DIR.mkdir(parents=True, exist_ok=True)
    URLS.write_text("\n".join(_urls_do_openapi()) + "\n", encoding="utf-8")
    # O volume guarda os templates entre rodadas; na primeira, o nuclei os baixa (sem -duc).
    # -l aponta a lista de endpoints (mesma superfície do ZAP, via openapi).
    #
    # O alvo roda num worker só do uvicorn. Com o conjunto completo (11586 templates) o Nuclei abre
    # dezenas de milhares de conexões; requisições enfileiram, estouram o timeout e a varredura não
    # fecha (marca o host como "unresponsive" ou passa de 30min sem resultado) — falha de medição, não
    # ausência de vulnerabilidade. Correção em duas frentes, mantendo o MESMO alvo das duas ferramentas
    # (o ZAP já rodou contra ele, então não re-roda):
    #   1. Recorte por família de template (-t): misconfiguration, exposures e miscellaneous — as
    #      classes que fazem sentido na superfície de uma API (inclui o template de cabeçalhos de
    #      segurança). É o recorte apples-to-apples com a varredura de API do ZAP, e o que o grupo
    #      decidiu rodar; o conjunto completo (CVEs de WordPress, painéis, etc.) é ruído aqui.
    #   2. Concorrência estrangulada (-c 10/-rl 40/-bs 10) e -no-mhe para o Nuclei não desistir do host
    #      por causa de alguns templates lentos.
    # O recorte fica registrado no README (seção de limites) como escolha de metodologia.
    cmd = [
        "docker", "run", "--rm",
        "-v", f"{VOLUME_TEMPLATES}:/root/nuclei-templates",
        "-v", f"{SAIDA_DIR}:/wrk:rw",
        IMAGEM,
        "-l", "/wrk/urls.txt",
        "-t", "http/misconfiguration/",
        "-t", "http/exposures/",
        "-t", "http/miscellaneous/",
        "-jsonl", "-no-color",
        "-c", "10", "-rate-limit", "40", "-bulk-size", "10",
        "-retries", "1", "-timeout", "10", "-no-mhe",
    ]
    inicio = time.monotonic()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3600)
    segundos = round(time.monotonic() - inicio, 2)
    RAW.write_text(proc.stdout, encoding="utf-8")
    (SAIDA_DIR / "nuclei.stderr.txt").write_text(proc.stderr, encoding="utf-8")
    gravar_json(TEMPO, {"ferramenta": "nuclei", "segundos": segundos, "imagem": IMAGEM})
    return {"segundos": segundos, "returncode": proc.returncode}


def normalizar() -> list[dict]:
    achados = []
    for linha in RAW.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha:
            continue
        ev = json.loads(linha)
        nome = ev.get("info", {}).get("name") or ev.get("template-id", "desconhecido")
        sev = ev.get("info", {}).get("severity", "info")
        achados.append(achado(
            "nuclei",
            _rota(ev.get("matched-at") or ev.get("host", "")),
            categoria_de(nome),
            nome,
            SEVERIDADE.get(sev, "info"),
        ))
    return achados


def main() -> int:
    if not RAW.exists():
        print("rodando nuclei via docker (pode baixar templates na primeira vez)...")
        res = rodar()
        print(f"nuclei terminou em {res['segundos']}s (returncode {res['returncode']})")
    achados = normalizar()
    gravar_json(NORMALIZADO, achados)
    print(f"{len(achados)} achados normalizados -> {NORMALIZADO}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
