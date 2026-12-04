"""Coisas que a coleta inteira compartilha: alvo, categorias do OWASP e formato dos achados.

As três coletas (manual, ZAP, Nuclei) gravam no mesmo formato, para o motor cruzar sem adivinhar.
Um achado normalizado tem: `ferramenta`, `rota`, `categoria_owasp`, `nome`, `severidade`.
A referência manual guarda, além disso, `confirmada` e a `evidencia`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
DATA = LAB / "data"
ALVO = os.environ.get("LAB05_ALVO", "http://127.0.0.1:8000")

# Categorias do OWASP API Security Top 10 (2023) usadas no estudo. A chave curta
# (API1..API10) é o que entra nos achados e no cruzamento.
OWASP_API = {
    "API1": "Broken Object Level Authorization",
    "API2": "Broken Authentication",
    "API3": "Broken Object Property Level Authorization",
    "API4": "Unrestricted Resource Consumption",
    "API5": "Broken Function Level Authorization",
    "API6": "Unrestricted Access to Sensitive Business Flows",
    "API7": "Server Side Request Forgery",
    "API8": "Security Misconfiguration",
    "API9": "Improper Inventory Management",
    "API10": "Unsafe Consumption of APIs",
}

SEVERIDADES = ("info", "baixa", "media", "alta")


def achado(ferramenta: str, rota: str, categoria_owasp: str, nome: str, severidade: str) -> dict:
    if categoria_owasp not in OWASP_API and categoria_owasp != "N/A":
        raise ValueError(f"categoria OWASP desconhecida: {categoria_owasp}")
    if severidade not in SEVERIDADES:
        raise ValueError(f"severidade desconhecida: {severidade}")
    return {
        "ferramenta": ferramenta,
        "rota": rota,
        "categoria_owasp": categoria_owasp,
        "nome": nome,
        "severidade": severidade,
    }


def gravar_json(caminho: Path, conteudo) -> Path:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(conteudo, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return caminho


def ler_json(caminho: Path):
    return json.loads(caminho.read_text(encoding="utf-8"))
