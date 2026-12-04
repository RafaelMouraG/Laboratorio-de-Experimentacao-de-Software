"""Testes do motor de métricas com um exemplo pequeno montado à mão.

O cenário tem duas falhas confirmadas (API8 e API2). O ZAP pega a de API8 e erra um FP em API9; o
Nuclei pega as duas. Dá para conferir cada métrica na mão.
"""

import math

import pytest

from lab05.coleta.comum import achado
from lab05.analise import metricas


CONFIRMADAS = [
    {"id": "H", "categoria_owasp": "API8", "nome": "cabeçalhos ausentes", "confirmada": True,
     "palavras_chave": ["header", "x-content-type"]},
    {"id": "W", "categoria_owasp": "API2", "nome": "webhook sem tempo constante", "confirmada": True,
     "palavras_chave": ["webhook", "timing"]},
]
ZAP = [
    achado("zap", "/", "API8", "X-Content-Type-Options Header Missing", "baixa"),      # casa H
    achado("zap", "/v1/me", "API8", "X-Content-Type-Options Header Missing", "baixa"), # repetido, colapsa
    achado("zap", "/", "API9", "Version Disclosure", "info"),                          # FP
]
NUCLEI = [
    achado("nuclei", "/", "API8", "X-Content-Type-Options Header Missing", "baixa"),   # igual ao do ZAP, casa H
    achado("nuclei", "/v1/assinatura/webhook", "API2", "Webhook secret timing issue", "media"),  # casa W
]


def test_triagem_vp_fp_precisao_cobertura():
    zap = metricas.triar(ZAP, CONFIRMADAS)
    nuc = metricas.triar(NUCLEI, CONFIRMADAS)
    assert len(zap.achados) == 2          # o repetido colapsou
    assert (zap.vp, zap.fp) == (1, 1)
    assert zap.precisao == 0.5
    assert zap.cobertura == 1
    assert (nuc.vp, nuc.fp) == (2, 0)
    assert nuc.precisao == 1.0
    assert nuc.cobertura == 2


def test_deteccao_das_confirmadas():
    zap = metricas.triar(ZAP, CONFIRMADAS)
    nuc = metricas.triar(NUCLEI, CONFIRMADAS)
    assert zap.detecta == {"H"}
    assert nuc.detecta == {"H", "W"}


def test_jaccard():
    assert metricas.jaccard(ZAP, NUCLEI) == pytest.approx(1 / 3)


def test_kappa_cohen():
    extra = {(c["categoria_owasp"], c["id"]) for c in CONFIRMADAS}
    assert metricas.kappa_cohen(ZAP, NUCLEI, extra) == pytest.approx(0.1667, abs=1e-3)


def test_mcnemar_discordantes_e_efeito():
    zap = metricas.triar(ZAP, CONFIRMADAS)
    nuc = metricas.triar(NUCLEI, CONFIRMADAS)
    m = metricas.mcnemar(CONFIRMADAS, zap, nuc)
    assert (m["b_so_zap"], m["c_so_nuclei"]) == (0, 1)
    assert m["p_valor"] == pytest.approx(1.0)
    assert m["razao_de_chances"] == 0.0


def test_achado_rejeita_categoria_e_severidade_invalidas():
    with pytest.raises(ValueError):
        achado("zap", "/", "API99", "x", "baixa")
    with pytest.raises(ValueError):
        achado("zap", "/", "API8", "x", "critica")


def test_mcnemar_sem_discordantes_da_p_um():
    zap = metricas.triar(ZAP, CONFIRMADAS)
    m = metricas.mcnemar(CONFIRMADAS, zap, zap)
    assert m["discordantes"] == 0
    assert m["p_valor"] == 1.0
