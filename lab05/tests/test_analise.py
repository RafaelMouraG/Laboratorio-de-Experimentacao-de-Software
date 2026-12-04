import json
import shutil

import pytest

from lab05.analise import analise, graficos_relatorio
from lab05.coleta.comum import DATA


def test_carregar_bate_com_csv_e_json():
    d = analise.carregar()
    assert d.rotas_openapi == 29
    assert d.operacoes_openapi == 32
    assert len(d.referencia) == 9
    assert len(d.confirmadas) == 2
    assert len(d.controles_seguros) == 7

    assert (d.zap.ocorrencias_brutas, d.zap.achados_distintos, d.zap.vp, d.zap.fp) == (110, 6, 2, 4)
    assert (d.nuclei.ocorrencias_brutas, d.nuclei.achados_distintos, d.nuclei.vp, d.nuclei.fp) == (302, 3, 1, 2)
    assert d.zap.precisao == pytest.approx(1 / 3)
    assert d.nuclei.precisao == pytest.approx(1 / 3)
    assert d.zap.cobertura_owasp == 1
    assert d.nuclei.cobertura_owasp == 1
    assert d.zap.recall == pytest.approx(0.5)
    assert d.nuclei.recall == pytest.approx(0.5)
    assert d.zap.tempo_s == pytest.approx(10.52)
    assert d.nuclei.tempo_s == pytest.approx(3275.09)
    assert d.razao_tempo == pytest.approx(3275.09 / 10.52)

    assert d.concordancia.jaccard == pytest.approx(0.0)
    assert d.concordancia.kappa == pytest.approx(-4 / 7)
    assert (d.concordancia.s11, d.concordancia.s10, d.concordancia.s01, d.concordancia.s00, d.concordancia.n) == (
        0, 6, 3, 2, 11
    )


def test_mcnemar_piso_de_poder_e_minimo_discordantes():
    d = analise.carregar()
    m = d.mcnemar
    assert (m.a_ambas, m.b_so_zap, m.c_so_nuclei, m.d_nenhuma) == (1, 0, 0, 1)
    assert m.discordantes == 0
    assert m.p_valor == pytest.approx(1.0)
    assert m.razao_de_chances is None
    assert m.diff_recall_pp == pytest.approx(0.0)
    assert m.diff_precisao_pp == pytest.approx(0.0)
    assert m.menor_p_possivel == pytest.approx(0.5)
    assert m.min_discordantes_alfa == 6
    assert m.concordancia_confirmadas == pytest.approx(1.0)


def test_carregar_detecta_divergencia_entre_csv_e_json(tmp_path):
    copia = tmp_path / "data"
    shutil.copytree(DATA, copia)
    resumo_path = copia / "resumo.json"
    resumo = json.loads(resumo_path.read_text(encoding="utf-8"))
    resumo["zap"]["vp"] = 99
    resumo_path.write_text(json.dumps(resumo), encoding="utf-8")

    with pytest.raises(ValueError, match="Divergência"):
        analise.carregar(copia)


def test_gerar_markdown_contem_respostas_ameacas_e_bate_com_versionado(tmp_path):
    gerado = analise.gerar_markdown(tmp_path / "analise.md")
    texto = gerado.read_text(encoding="utf-8")

    for trecho in [
        "0,000",
        "-0,571",
        "33,3%",
        "1/10",
        "10,52 s",
        "54 min 35 s",
        "311,3×",
        "p = 1,0000",
        "b + c ≥ 6",
        "Validade de conclusão",
        "Validade interna",
        "Validade de construto",
        "Validade externa",
        "Conflito de interesse",
        "As 7 categorias da pesquisa",
    ]:
        assert trecho in texto

    # O arquivo versionado em lab05/analise.md precisa estar sincronizado com o código.
    assert analise.DESTINO_MD.read_text(encoding="utf-8") == texto


def test_gerar_figuras_estaticas_do_relatorio(tmp_path):
    geradas = graficos_relatorio.gerar_todas(tmp_path)
    assert len(geradas) == 5
    for caminho in geradas:
        assert caminho.exists()
        assert caminho.stat().st_size > 10_000
