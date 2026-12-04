"""Mapa heurístico do nome de um achado para a categoria do OWASP API Security Top 10.

As ferramentas não dizem a categoria do OWASP API; dizem o nome do alerta. Este mapa traduz por
palavra-chave no nome, e o que não casa vai para API8 (configuração incorreta), o balde mais comum
de alerta genérico de scanner. É uma decisão de triagem, documentada e revisável pelo grupo, não um
número inventado: a classificação de cada achado real aparece no `achados_*.json`.
"""

from __future__ import annotations

# (substring em minúsculas no nome do alerta) -> categoria OWASP API
REGRAS = [
    ("authentication", "API2"),
    ("jwt", "API2"),
    ("session", "API2"),
    ("authorization", "API5"),
    ("access control", "API1"),
    ("idor", "API1"),
    ("rate", "API4"),
    ("ssrf", "API7"),
    ("cors", "API8"),
    ("header", "API8"),
    ("hsts", "API8"),
    ("content security policy", "API8"),
    ("csp", "API8"),
    ("x-frame", "API8"),
    ("x-content-type", "API8"),
    ("cookie", "API8"),
    ("cache", "API8"),
    ("information disclosure", "API8"),
    ("version", "API9"),
    ("swagger", "API9"),
    ("openapi", "API9"),
    ("sql", "API8"),
    ("injection", "API8"),
    ("xss", "API8"),
]

PADRAO = "API8"


def categoria_de(nome: str) -> str:
    n = (nome or "").lower()
    for chave, cat in REGRAS:
        if chave in n:
            return cat
    return PADRAO
