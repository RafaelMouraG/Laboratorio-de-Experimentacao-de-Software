import json
import re
import subprocess

import pytest

from lab05.analise import metricas
from lab05.coleta import nuclei, zap
from lab05.dashboard.pagina import BOARD, DASHBOARD, REPOSITORIO, gerar


@pytest.fixture(scope="module")
def html(tmp_path_factory):
    return gerar(tmp_path_factory.mktemp("dashboard") / "index.html").read_text(encoding="utf-8")


def _secao(html: str, id_secao: str) -> str:
    inicio = html.index(f'<section id="{id_secao}">')
    return html[inicio:html.index("</section>", inicio)]


def _leitura(html: str, id_secao: str) -> str:
    trecho = _secao(html, id_secao)
    inicio = trecho.index('<p class="leitura">') + len('<p class="leitura">')
    return trecho[inicio:trecho.index("</p>", inicio)]


def test_gera_a_pagina_com_links_no_topo(html):
    assert REPOSITORIO in html and BOARD in html and DASHBOARD in html
    assert html.index(DASHBOARD) < html.index(REPOSITORIO) < html.index(BOARD) < html.index("</body>")


def test_pagina_tem_as_sete_secoes_na_ordem_e_sem_placeholders(html):
    ids = [
        "pergunta",
        "descritiva",
        "precisao-cobertura",
        "concordancia",
        "tempo",
        "mcnemar",
        "validade-conclusao",
    ]
    posicoes = [html.index(f'<section id="{id_secao}">') for id_secao in ids]
    assert posicoes == sorted(posicoes)

    sem_scripts = re.sub(r"<script.*?</script>", "", html, flags=re.S)
    assert "pendente" not in sem_scripts.lower()
    assert "TODO" not in sem_scripts


def test_graficos_g1_a_g5_sao_plotly_autocontidos_e_rotulados(html):
    for grafico in ("g1", "g2", "g3", "g4", "g5"):
        assert f'id="grafico-{grafico}"' in html
    assert "plotly.js" in html.lower()
    for rotulo in [
        "Achados distintos",
        "OWASP ZAP",
        "Nuclei",
        "Tempo de varredura (segundos)",
        "Pares discordantes (b + c)",
        "α = 0,05 (exige b+c ≥ 6)",
    ]:
        assert rotulo in html or json.dumps(rotulo)[1:-1] in html


@pytest.mark.parametrize("secao", ["descritiva", "precisao-cobertura", "concordancia", "tempo", "mcnemar"])
def test_textos_dos_graficos_tem_de_2_a_4_frases(html, secao):
    texto = _leitura(html, secao).replace("p.p.", "pp")
    frases = [f for f in re.split(r"[.?!](?=\s|$)", texto) if f.strip()]
    assert 2 <= len(frases) <= 4


def test_textos_e_secoes_batem_com_os_dados_versionados(html):
    assert "29 rotas" in _secao(html, "pergunta")
    assert "32 operações HTTP" in _secao(html, "pergunta")
    assert "110 no ZAP e 302 no Nuclei" in _leitura(html, "descritiva")
    assert "33,3%" in _leitura(html, "precisao-cobertura")
    assert "1 de 10 categorias" in _leitura(html, "precisao-cobertura")
    assert "0,000" in _leitura(html, "concordancia")
    assert "-0,571" in _leitura(html, "concordancia")
    assert "10,52 s" in _leitura(html, "tempo")
    assert "54 min 35 s" in _leitura(html, "tempo")
    assert "311,3×" in _leitura(html, "tempo")
    assert "p = 1,0000" in _leitura(html, "mcnemar")
    assert "b + c ≥ 6" in _leitura(html, "mcnemar")

    validade = _secao(html, "validade-conclusao")
    for ameaca in [
        "Validade de conclusão",
        "Validade interna",
        "Validade de construto",
        "Validade externa",
        "Conflito de interesse",
    ]:
        assert ameaca in validade


def test_resumo_abre_a_pagina_respondendo_as_duas_perguntas_do_enunciado(html):
    assert html.index('<section id="resumo">') < html.index('<section id="pergunta">')
    resumo = _secao(html, "resumo")
    assert "O que o estudo mostrou" in resumo
    assert "O que isso significa para quem usa" in resumo


def test_secao_pergunta_traz_alto_impacto_com_fonte_e_reaproveitamento(html):
    pergunta = _secao(html, "pergunta")
    assert "6,2 milhões" in pergunta and "https://www.zaproxy.org/docs/statistics/bar-charts/#zap-starts" in pergunta
    assert "33,5 mil" in pergunta and "https://github.com/projectdiscovery/nuclei" in pergunta
    for lab in ("Lab01", "Lab02", "Lab04"):
        assert lab in pergunta


def test_gqm_completo_abre_a_secao_pergunta(html):
    pergunta = _secao(html, "pergunta")
    assert pergunta.index("Objetivo (GQM, template de Basili)") < pergunta.index("Hipóteses")
    for termo in ("Analisar", "com o propósito de", "com respeito a", "do ponto de vista do", "no contexto de"):
        assert termo in pergunta
    for rotulo in ("Principal", "Apoio (i)", "Apoio (ii)", "Apoio (iii)", "Apoio (iv)"):
        assert f"<strong>{rotulo}</strong>" in pergunta


def test_validade_traz_impacto_e_o_que_nao_da_para_afirmar(html):
    validade = _secao(html, "validade-conclusao")
    assert "Impacto para quem mantém uma API" in validade
    assert "O que não dá para afirmar" in validade
    for categoria in ("Natureza", "Objetivos", "Abordagem", "Procedimentos", "Tempo", "Controle", "Nível de evidência"):
        assert categoria in validade


def test_tabelas_densas_ficam_recolhidas(html):
    assert "<details>" in _secao(html, "descritiva")
    assert "<details>" in _secao(html, "mcnemar")
    assert _secao(html, "validade-conclusao").count("<details>") == 2


def test_gerar_nao_recalcula_coleta_nem_metricas(tmp_path, monkeypatch):
    def falhar(*args, **kwargs):
        raise AssertionError("o dashboard não deve recalcular coleta nem métricas")

    monkeypatch.setattr(metricas, "calcular", falhar)
    monkeypatch.setattr(zap, "rodar", falhar)
    monkeypatch.setattr(nuclei, "rodar", falhar)
    monkeypatch.setattr(subprocess, "run", falhar)

    destino = gerar(tmp_path / "index.html")
    assert destino.exists()


def test_gerar_de_novo_sobrescreve_igual(tmp_path):
    destino = tmp_path / "index.html"
    primeira = gerar(destino).read_text(encoding="utf-8")
    assert gerar(destino).read_text(encoding="utf-8") == primeira
