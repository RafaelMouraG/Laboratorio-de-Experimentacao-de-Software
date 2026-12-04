"""Monta o dashboard do Lab05 como um único HTML que abre sem servidor.

Lê exclusivamente os dados versionados em `lab05/data/` via `lab05.analise.analise.carregar`, sem
recalcular a coleta nem o motor de métricas.
"""

from __future__ import annotations

from html import escape
from pathlib import Path
from string import Template

import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats

from lab05.analise import analise
from lab05.analise.analise import (
    ALFA,
    AMEACAS_VALIDADE,
    SETE_CATEGORIAS,
    Diagnostico,
    formatar_razao_chances,
    num_pt,
    pct_pt,
    tempo_pt,
)
from lab05.coleta.comum import DATA

REPOSITORIO = "https://github.com/RafaelMouraG/Laboratorio-de-Experimentacao-de-Software"
BOARD = "https://github.com/users/RafaelMouraG/projects/14"
# Publicado pelo .github/workflows/dashboard.yml a cada push na main.
DASHBOARD = "https://rafaelmourag.github.io/Laboratorio-de-Experimentacao-de-Software/lab05/"
DESTINO = Path(__file__).with_name("index.html")

FERRAMENTAS = {
    "zap": {"nome": "OWASP ZAP", "cor": "#2563eb"},
    "nuclei": {"nome": "Nuclei", "cor": "#dc2626"},
}
COR_VP = "#16a34a"
COR_FP = "#dc2626"
COR_NEUTRA = "#475569"

MODELO = Template("""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lab05: OWASP ZAP × Nuclei no VocabKids</title>
<style>
:root { color-scheme: light; font-family: Inter, ui-sans-serif, system-ui, sans-serif; color: #172033; background: #f4f7fb; }
* { box-sizing: border-box; }
body { margin: 0; }
header { padding: 3.5rem max(1.25rem, calc((100% - 1180px) / 2)); color: white; background: linear-gradient(135deg, #111827, #293b63); }
header h1 { max-width: 880px; margin: 0 0 .8rem; font-size: clamp(2rem, 5vw, 3.4rem); line-height: 1.05; }
header p { max-width: 780px; color: #dbe7ff; font-size: 1.05rem; line-height: 1.5; }
nav { display: flex; flex-wrap: wrap; gap: .7rem; margin-top: 1.5rem; }
nav a { padding: .65rem .9rem; border: 1px solid #7185ad; border-radius: .65rem; color: white; text-decoration: none; }
nav a:hover { background: #ffffff18; }
main { width: min(1180px, calc(100% - 2rem)); margin: 2rem auto 5rem; }
section { margin: 1.2rem 0; padding: clamp(1.2rem, 3vw, 2.2rem); border: 1px solid #dbe2ee; border-radius: 1rem; background: white; box-shadow: 0 10px 30px #23304a0b; }
h2 { margin-top: 0; color: #14213d; }
h3 { color: #263b67; margin-top: 1.6rem; }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: .9rem; margin: 1.2rem 0 0; }
.kpi { padding: .95rem 1.05rem; border: 1px solid #dbe2ee; border-radius: .75rem; background: #f8fafd; }
.kpi .rotulo { font-size: .82rem; color: #475569; text-transform: uppercase; letter-spacing: .03em; }
.kpi .valor { margin-top: .25rem; font-size: 1.45rem; font-weight: 700; color: #14213d; font-variant-numeric: tabular-nums; }
.kpi .detalhe { margin-top: .2rem; font-size: .86rem; color: #475569; }
.hipoteses { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 1rem; margin: 1rem 0; }
.hipotese { padding: 1rem; border-left: 4px solid #506995; border-radius: .4rem; background: #f6f8fc; }
.grafico { min-height: 440px; }
.leitura { margin: 1.2rem 0 0; padding: 1rem 1.2rem; border-radius: .7rem; background: #f1f5fb; line-height: 1.65; }
.destaque { margin: 1rem 0; padding: 1.1rem 1.3rem; border-left: 4px solid #2563eb; border-radius: .5rem; background: #eff6ff; line-height: 1.65; }
td.certo { color: #166534; font-weight: 600; }
td.errado { color: #b91c1c; font-weight: 600; }
td.parcial { color: #92400e; font-weight: 600; }
.tabela { overflow-x: auto; margin-top: 1rem; }
table { width: 100%; border-collapse: collapse; font-size: .93rem; }
th, td { padding: .6rem .7rem; border-bottom: 1px solid #dbe2ee; text-align: left; vertical-align: top; }
th { color: #263b67; background: #f6f8fc; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
code { padding: .1rem .32rem; border-radius: .25rem; background: #eef2f9; font-size: .88em; }
ul.lista { line-height: 1.65; padding-left: 1.25rem; }
footer { padding: 2rem; color: #64748b; text-align: center; }
@media (max-width: 600px) { section { padding: 1rem; } .grafico { min-height: 380px; } }
</style>
</head>
<body>
<header>
  <h1>OWASP ZAP × Nuclei contra uma API real</h1>
  <p>Lab05 — concordância, precisão, cobertura no OWASP API Security Top 10 e tempo de varredura sobre uma cópia local isolada do backend do VocabKids (v1.0.3+16).</p>
  <nav aria-label="Links do projeto">
    <a href="$dashboard">Dashboard publicado</a>
    <a href="$repositorio">Repositório</a>
    <a href="$board">GitHub Projects</a>
  </nav>
</header>
<main>
  <section id="pergunta">
    <h2>1. Pergunta, desenho do experimento e superfície do alvo</h2>
    $pergunta
  </section>

  <section id="descritiva">
    <h2>2. G1 — Achados por ferramenta e por categoria OWASP</h2>
    <div class="grafico">$g1</div>
    <p class="leitura">$texto_g1</p>
    $tabela_triagem
  </section>

  <section id="precisao-cobertura">
    <h2>3. G2 — Precisão e cobertura no OWASP API Security Top 10</h2>
    <div class="grafico">$g2</div>
    <p class="leitura">$texto_g2</p>
  </section>

  <section id="concordancia">
    <h2>4. G3 — Concordância entre ZAP e Nuclei (Jaccard e kappa)</h2>
    <div class="grafico">$g3</div>
    <p class="leitura">$texto_g3</p>
  </section>

  <section id="tempo">
    <h2>5. G4 — Tempo de varredura</h2>
    <div class="grafico">$g4</div>
    <p class="leitura">$texto_g4</p>
  </section>

  <section id="mcnemar">
    <h2>6. G5 — Teste de McNemar, tamanho do efeito e ressalva de poder</h2>
    <div class="grafico">$g5</div>
    <p class="leitura">$texto_g5</p>
    $tabela_mcnemar
  </section>

  <section id="validade-conclusao">
    <h2>7. Ameaças à validade, impacto e conclusão</h2>
    $validade_conclusao
  </section>
</main>
<footer>Laboratório de Experimentação de Software — PUC Minas</footer>
</body>
</html>
""")


def _secao_pergunta(d: Diagnostico) -> str:
    z, n, m, c = d.zap, d.nuclei, d.mcnemar, d.concordancia
    linhas_ref = "".join(
        "<tr>"
        f"<td><code>{escape(i['id'])}</code></td>"
        f"<td><code>{escape(i['rota'])}</code></td>"
        f"<td>{escape(i['categoria_owasp'])}</td>"
        f"<td>{escape(i['nome'])}</td>"
        f"<td class=\"{'errado' if i['confirmada'] else 'certo'}\">"
        f"{'Confirmada' if i['confirmada'] else 'Controlada'}</td>"
        f"<td>{escape(i['evidencia'])}</td>"
        "</tr>"
        for i in d.referencia
    )
    return (
        "<p><strong>Pergunta principal:</strong> quando rodam contra um aplicativo real, o OWASP ZAP e o "
        "Nuclei concordam nas falhas que apontam, e com que confiabilidade cada um acerta? "
        "As perguntas de apoio acompanham o GQM da proposta: precisão de cada ferramenta, cobertura no "
        "OWASP API Security Top 10 (2023) e custo em tempo de varredura.</p>"
        "<div class=\"hipoteses\">"
        "<div class=\"hipotese\"><strong>H₀ (nula):</strong> não há diferença entre o OWASP ZAP e o Nuclei "
        "na taxa de detecção de falhas reais confirmadas sobre o mesmo alvo.</div>"
        "<div class=\"hipotese\"><strong>H₁ (alternativa):</strong> há diferença entre as duas ferramentas "
        "na taxa de detecção de falhas reais confirmadas (teste pareado bicaudal de McNemar, α = 0,05).</div>"
        "</div>"
        "<p><strong>Objeto vs. alvo e ética:</strong> as ferramentas de varredura são o <em>objeto</em> "
        "avaliado (softwares reais, em operação e de alto impacto); o backend FastAPI do VocabKids "
        f"(versão <code>1.0.3+16</code>, <strong>{d.rotas_openapi} rotas</strong> e "
        f"<strong>{d.operacoes_openapi} operações HTTP</strong> em <code>openapi.json</code>) é apenas o "
        "<em>alvo</em>, executado em cópia local isolada (banco <code>vocabkids_pentest</code>, seeds de "
        "demonstração e contas de teste, sem rede externa e sem nenhum dado real de crianças). "
        "A separação entre objeto e alvo atende o critério de alto impacto e mitiga o conflito de interesse "
        "de um integrante ser o dono do aplicativo.</p>"
        "<div class=\"kpis\">"
        f"<div class=\"kpi\"><div class=\"rotulo\">Falhas confirmadas</div>"
        f"<div class=\"valor\">{m.n_confirmadas} de {len(d.referencia)}</div>"
        f"<div class=\"detalhe\">{len(d.controles_seguros)} controles seguraram no manual</div></div>"
        f"<div class=\"kpi\"><div class=\"rotulo\">Precisão (ZAP / Nuclei)</div>"
        f"<div class=\"valor\">{pct_pt(z.precisao)} / {pct_pt(n.precisao)}</div>"
        f"<div class=\"detalhe\">{z.vp}/{z.achados_distintos} vs. {n.vp}/{n.achados_distintos} distintos</div></div>"
        f"<div class=\"kpi\"><div class=\"rotulo\">Concordância (rótulos)</div>"
        f"<div class=\"valor\">J = {num_pt(c.jaccard, 2)} · κ = {num_pt(c.kappa, 2)}</div>"
        f"<div class=\"detalhe\">{pct_pt(m.concordancia_confirmadas, 0)} nas falhas confirmadas</div></div>"
        f"<div class=\"kpi\"><div class=\"rotulo\">Tempo (ZAP / Nuclei)</div>"
        f"<div class=\"valor\">{num_pt(z.tempo_s, 1)} s / {num_pt(n.tempo_s / 60, 1)} min</div>"
        f"<div class=\"detalhe\">ZAP {num_pt(d.razao_tempo, 1)}× mais rápido</div></div>"
        "</div>"
        f"<h3>Referência manual sobre a superfície do alvo ({len(d.referencia)} provas)</h3>"
        "<div class=\"tabela\"><table>"
        "<thead><tr><th>ID</th><th>Rota</th><th>OWASP</th><th>Prova</th><th>Veredito</th><th>Evidência</th></tr></thead>"
        f"<tbody>{linhas_ref}</tbody></table></div>"
    )


def _figura_g1(d: Diagnostico) -> str:
    z, n = d.zap, d.nuclei
    figura = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=(
            "Achados distintos: VP vs. FP",
            "Achados distintos por categoria OWASP",
        ),
    )

    ferramentas = [z.rotulo, n.rotulo]
    figura.add_trace(
        go.Bar(
            x=ferramentas,
            y=[z.vp, n.vp],
            name="Verdadeiro positivo (VP)",
            marker_color=COR_VP,
            text=[f"{z.vp} VP", f"{n.vp} VP"],
            textposition="inside",
            customdata=[[z.ocorrencias_brutas, z.achados_distintos], [n.ocorrencias_brutas, n.achados_distintos]],
            hovertemplate=(
                "%{x}<br>VP distintos: %{y}<br>"
                "Total distintos: %{customdata[1]} (brutos: %{customdata[0]})"
                "<extra>VP</extra>"
            ),
        ),
        row=1,
        col=1,
    )
    figura.add_trace(
        go.Bar(
            x=ferramentas,
            y=[z.fp, n.fp],
            name="Falso positivo (FP)",
            marker_color=COR_FP,
            text=[f"{z.fp} FP", f"{n.fp} FP"],
            textposition="inside",
            customdata=[[z.ocorrencias_brutas, z.achados_distintos], [n.ocorrencias_brutas, n.achados_distintos]],
            hovertemplate=(
                "%{x}<br>FP distintos: %{y}<br>"
                "Total distintos: %{customdata[1]} (brutos: %{customdata[0]})"
                "<extra>FP</extra>"
            ),
        ),
        row=1,
        col=1,
    )

    cats_ativas = [
        cat
        for cat in d.categorias
        if cat.confirmadas_manuais > 0 or (cat.zap_vp + cat.zap_fp + cat.nuclei_vp + cat.nuclei_fp) > 0
    ]
    codigos = [cat.codigo for cat in cats_ativas]
    nomes_cat = [cat.nome for cat in cats_ativas]
    figura.add_trace(
        go.Bar(
            x=codigos,
            y=[cat.zap_vp + cat.zap_fp for cat in cats_ativas],
            name=FERRAMENTAS["zap"]["nome"],
            marker_color=FERRAMENTAS["zap"]["cor"],
            text=[str(cat.zap_vp + cat.zap_fp) for cat in cats_ativas],
            textposition="outside",
            customdata=[[cat.nome, cat.zap_vp, cat.zap_fp] for cat in cats_ativas],
            hovertemplate=(
                "%{x} — %{customdata[0]}<br>ZAP: %{y} distintos "
                "(%{customdata[1]} VP, %{customdata[2]} FP)<extra>OWASP ZAP</extra>"
            ),
        ),
        row=1,
        col=2,
    )
    figura.add_trace(
        go.Bar(
            x=codigos,
            y=[cat.nuclei_vp + cat.nuclei_fp for cat in cats_ativas],
            name=FERRAMENTAS["nuclei"]["nome"],
            marker_color=FERRAMENTAS["nuclei"]["cor"],
            text=[str(cat.nuclei_vp + cat.nuclei_fp) for cat in cats_ativas],
            textposition="outside",
            customdata=[[cat.nome, cat.nuclei_vp, cat.nuclei_fp] for cat in cats_ativas],
            hovertemplate=(
                "%{x} — %{customdata[0]}<br>Nuclei: %{y} distintos "
                "(%{customdata[1]} VP, %{customdata[2]} FP)<extra>Nuclei</extra>"
            ),
        ),
        row=1,
        col=2,
    )
    figura.add_trace(
        go.Scatter(
            x=codigos,
            y=[cat.confirmadas_manuais for cat in cats_ativas],
            mode="markers",
            name="Falhas confirmadas (manual)",
            marker=dict(symbol="diamond", size=12, color="#111827"),
            customdata=nomes_cat,
            hovertemplate="%{x} — %{customdata}<br>Falhas confirmadas no manual: %{y}<extra>Referência</extra>",
        ),
        row=1,
        col=2,
    )

    max_y = max(z.achados_distintos, n.achados_distintos) + 2
    figura.update_yaxes(title_text="Achados distintos", range=[0, max_y], dtick=1, row=1, col=1)
    figura.update_yaxes(title_text="Achados distintos / confirmadas", range=[0, max_y], dtick=1, row=1, col=2)
    figura.update_xaxes(title_text="Ferramenta", row=1, col=1)
    figura.update_xaxes(title_text="Categoria OWASP API Top 10", row=1, col=2)
    figura.update_layout(
        title="Distribuição dos achados distintos por ferramenta e categoria OWASP",
        barmode="group",
        template="plotly_white",
        legend_title_text="Série",
        margin=dict(l=55, r=25, t=90, b=60),
    )
    return figura.to_html(
        full_html=False,
        include_plotlyjs=True,
        div_id="grafico-g1",
        config={"responsive": True, "displaylogo": False},
    )


def _texto_g1(d: Diagnostico) -> str:
    z, n = d.zap, d.nuclei
    return (
        f"Colapsando alertas repetidos pela chave (categoria, nome), o OWASP ZAP gerou {z.achados_distintos} "
        f"achados distintos ({z.vp} VP e {z.fp} FP) e o Nuclei gerou {n.achados_distintos} ({n.vp} VP e {n.fp} FP). "
        f"Em ocorrências brutas foram {z.ocorrencias_brutas} no ZAP e {n.ocorrencias_brutas} no Nuclei — "
        "repetições do mesmo aviso em múltiplas rotas que ilustrariam a Lei de Goodhart se fossem contadas cruas. "
        "Quase todos os alertas se concentram em API8 (configuração incorreta), enquanto a falha confirmada em API2 "
        "(WEBHOOK-TEMPO) não recebeu nenhum alerta de nenhuma das duas ferramentas."
    )


def _tabela_triagem(d: Diagnostico) -> str:
    linhas = []
    for t in d.triagem:
        mapa = d.zap.contagem_por_nome if t["ferramenta"] == "zap" else d.nuclei.contagem_por_nome
        brutas = mapa.get(t["nome"], 0)
        classe = "certo" if t["veredito"] == "VP" else "errado"
        rotulo_f = FERRAMENTAS[t["ferramenta"]]["nome"]
        linhas.append(
            "<tr>"
            f"<td>{escape(rotulo_f)}</td>"
            f"<td>{escape(t['categoria_owasp'])}</td>"
            f"<td><code>{escape(t['nome'])}</code></td>"
            f"<td>{escape(t['severidade'])}</td>"
            f"<td class=\"num\">{brutas}</td>"
            f"<td class=\"{classe}\">{escape(t['veredito'])}</td>"
            f"<td>{escape(t['falha_confirmada'] or '—')}</td>"
            "</tr>"
        )
    return (
        "<h3>Triagem revisável dos achados distintos (<code>triagem.csv</code>)</h3>"
        "<div class=\"tabela\"><table>"
        "<thead><tr><th>Ferramenta</th><th>OWASP</th><th>Alerta</th><th>Severidade</th>"
        "<th class=\"num\">Ocorrências brutas</th><th>Veredito</th><th>Falha confirmada</th></tr></thead>"
        f"<tbody>{''.join(linhas)}</tbody></table></div>"
    )


def _figura_g2(d: Diagnostico) -> str:
    z, n, m = d.zap, d.nuclei, d.mcnemar
    figura = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.44, 0.56],
        subplot_titles=(
            "Precisão e detecção das confirmadas (%)",
            "Mapa de cobertura no OWASP API Top 10 (2023)",
        ),
    )

    metricas_x = ["Precisão (VP / total)", "Detecção (confirmadas)"]
    figura.add_trace(
        go.Bar(
            x=metricas_x,
            y=[100 * z.precisao, 100 * z.recall],
            name=FERRAMENTAS["zap"]["nome"],
            marker_color=FERRAMENTAS["zap"]["cor"],
            text=[f"{pct_pt(z.precisao)} ({z.vp}/{z.achados_distintos})", f"{pct_pt(z.recall)} ({z.falhas_detectadas}/{m.n_confirmadas})"],
            textposition="outside",
            hovertemplate="%{x}<br>OWASP ZAP: %{y:.1f}%<extra></extra>",
        ),
        row=1,
        col=1,
    )
    figura.add_trace(
        go.Bar(
            x=metricas_x,
            y=[100 * n.precisao, 100 * n.recall],
            name=FERRAMENTAS["nuclei"]["nome"],
            marker_color=FERRAMENTAS["nuclei"]["cor"],
            text=[f"{pct_pt(n.precisao)} ({n.vp}/{n.achados_distintos})", f"{pct_pt(n.recall)} ({n.falhas_detectadas}/{m.n_confirmadas})"],
            textposition="outside",
            hovertemplate="%{x}<br>Nuclei: %{y:.1f}%<extra></extra>",
        ),
        row=1,
        col=1,
    )

    cats = list(d.categorias)
    y_labels = [f"{c.codigo} — {c.nome[:24]}{'…' if len(c.nome) > 24 else ''}" for c in cats]
    x_cols = ["Manual (provas)", "Manual (falha)", "ZAP (VP)", "Nuclei (VP)"]
    z_vals = []
    texto_celulas = []
    for c in cats:
        z_vals.append([
            1 if c.provas_manuais > 0 else 0,
            2 if c.confirmadas_manuais > 0 else 0,
            2 if c.zap_vp > 0 else 0,
            2 if c.nuclei_vp > 0 else 0,
        ])
        texto_celulas.append([
            str(c.provas_manuais),
            str(c.confirmadas_manuais),
            f"{c.zap_vp} VP" if c.zap_vp else "0",
            f"{c.nuclei_vp} VP" if c.nuclei_vp else "0",
        ])

    figura.add_trace(
        go.Heatmap(
            x=x_cols,
            y=y_labels,
            z=z_vals,
            text=texto_celulas,
            texttemplate="%{text}",
            colorscale=[[0.0, "#f1f5f9"], [0.5, "#bfdbfe"], [1.0, "#2563eb"]],
            zmin=0,
            zmax=2,
            showscale=False,
            hovertemplate="%{y}<br>%{x}: %{text}<extra></extra>",
        ),
        row=1,
        col=2,
    )

    figura.update_yaxes(title_text="Percentual (%)", range=[0, 100], row=1, col=1)
    figura.update_yaxes(autorange="reversed", row=1, col=2)
    figura.update_layout(
        title="Confiabilidade (precisão e recall) e cobertura por categoria OWASP API Top 10",
        barmode="group",
        template="plotly_white",
        legend_title_text="Ferramenta",
        height=490,
        margin=dict(l=55, r=25, t=90, b=65),
    )
    return figura.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id="grafico-g2",
        config={"responsive": True, "displaylogo": False},
    )


def _texto_g2(d: Diagnostico) -> str:
    z, n, m = d.zap, d.nuclei, d.mcnemar
    return (
        f"OWASP ZAP e Nuclei empataram em precisão ({pct_pt(z.precisao)} cada: {z.vp}/{z.achados_distintos} "
        f"no ZAP e {n.vp}/{n.achados_distintos} no Nuclei) e em taxa de detecção das falhas confirmadas "
        f"({pct_pt(z.recall)}, {z.falhas_detectadas} de {m.n_confirmadas}). "
        f"Na cobertura do OWASP API Security Top 10, ambos atingiram {z.cobertura_owasp} de 10 categorias — apenas API8 "
        "(cabeçalhos de segurança ausentes). "
        "A falha confirmada em API2 (comparação não constante no segredo do webhook) ficou fora do alcance "
        "dos dois scanners caixa-preta."
    )


def _figura_g3(d: Diagnostico) -> str:
    c, m = d.concordancia, d.mcnemar
    figura = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.52, 0.48],
        subplot_titles=(
            "Índices de concordância (rótulos vs. falhas reais)",
            f"Contingência do kappa (universo n = {c.n})",
        ),
    )

    metricas = [
        "Jaccard<br>(chave categoria+nome)",
        "Kappa de Cohen<br>(chave categoria+nome)",
        "Concordância nas<br>falhas confirmadas",
    ]
    valores = [c.jaccard, c.kappa, m.concordancia_confirmadas]
    cores = ["#64748b", COR_FP if c.kappa < 0 else "#2563eb", COR_VP]
    rotulos = [num_pt(c.jaccard, 3), num_pt(c.kappa, 3), f"{num_pt(m.concordancia_confirmadas, 2)} ({pct_pt(m.concordancia_confirmadas, 0)})"]

    figura.add_trace(
        go.Bar(
            x=metricas,
            y=valores,
            marker_color=cores,
            text=rotulos,
            textposition="outside",
            showlegend=False,
            hovertemplate="%{x}<br>Valor: %{y:.4f}<extra></extra>",
        ),
        row=1,
        col=1,
    )
    figura.add_hline(y=0, line_color="#334155", line_width=1.5, row=1, col=1)

    matriz = [[c.s11, c.s10], [c.s01, c.s00]]
    textos_m = [
        [f"s11 = {c.s11}<br>(ambas)", f"s10 = {c.s10}<br>(só ZAP)"],
        [f"s01 = {c.s01}<br>(só Nuclei)", f"s00 = {c.s00}<br>(nenhuma)"],
    ]
    figura.add_trace(
        go.Heatmap(
            x=["Nuclei: sim", "Nuclei: não"],
            y=["ZAP: sim", "ZAP: não"],
            z=matriz,
            text=textos_m,
            texttemplate="%{text}",
            colorscale=[[0.0, "#f8fafc"], [0.5, "#dbeafe"], [1.0, "#3b82f6"]],
            showscale=False,
            hovertemplate="%{y} · %{x}<br>Itens: %{z}<extra></extra>",
        ),
        row=1,
        col=2,
    )

    figura.update_yaxes(title_text="Valor do índice", range=[-1.0, 1.2], row=1, col=1)
    figura.update_yaxes(autorange="reversed", row=1, col=2)
    figura.update_layout(
        title="Concordância entre OWASP ZAP e Nuclei",
        template="plotly_white",
        margin=dict(l=55, r=25, t=90, b=65),
    )
    return figura.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id="grafico-g3",
        config={"responsive": True, "displaylogo": False},
    )


def _texto_g3(d: Diagnostico) -> str:
    c, m = d.concordancia, d.mcnemar
    return (
        f"Pela chave exata (categoria, nome), o índice de Jaccard é {num_pt(c.jaccard, 3)} e o kappa de Cohen "
        f"é {num_pt(c.kappa, 3)} (p_o = {num_pt(c.po, 4)} abaixo do esperado ao acaso p_e = {num_pt(c.pe, 4)}, "
        f"com {c.s11} itens em comum em n = {c.n}). "
        f"No nível das {m.n_confirmadas} falhas confirmadas, porém, a concordância foi de "
        f"{pct_pt(m.concordancia_confirmadas, 0)} (ambas detectaram HEADERS e ambas perderam WEBHOOK-TEMPO). "
        "O desacordo nos índices ocorre porque cada ferramenta nomeia e granulariza os alertas de forma própria "
        "e produz conjuntos disjuntos de falsos positivos."
    )


def _figura_g4(d: Diagnostico) -> str:
    z, n = d.zap, d.nuclei
    figura = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=(
            "Escala linear (proporção real)",
            "Escala logarítmica (leitura dos dois tempos)",
        ),
    )

    nomes = [z.rotulo, n.rotulo]
    tempos = [z.tempo_s, n.tempo_s]
    cores = [FERRAMENTAS["zap"]["cor"], FERRAMENTAS["nuclei"]["cor"]]
    textos = [f"{num_pt(z.tempo_s, 2)} s", f"{int(n.tempo_s // 60)} min {int(round(n.tempo_s % 60)):02d} s ({num_pt(n.tempo_s, 0)} s)"]

    for col in (1, 2):
        figura.add_trace(
            go.Bar(
                x=nomes,
                y=tempos,
                marker_color=cores,
                text=textos,
                textposition="outside",
                showlegend=False,
                hovertemplate="%{x}<br>Tempo: %{y:.2f} s<extra></extra>",
            ),
            row=1,
            col=col,
        )

    figura.update_yaxes(title_text="Tempo de varredura (segundos)", range=[0, n.tempo_s * 1.18], row=1, col=1)
    figura.update_yaxes(title_text="Tempo (segundos, escala log)", type="log", range=[0.5, 4.1], row=1, col=2)
    figura.update_xaxes(title_text="Ferramenta", row=1, col=1)
    figura.update_xaxes(title_text="Ferramenta", row=1, col=2)
    figura.update_layout(
        title=f"Custo de execução: Nuclei foi {num_pt(d.razao_tempo, 1)}× mais lento que o OWASP ZAP",
        template="plotly_white",
        margin=dict(l=60, r=25, t=90, b=60),
    )
    return figura.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id="grafico-g4",
        config={"responsive": True, "displaylogo": False},
    )


def _texto_g4(d: Diagnostico) -> str:
    z, n = d.zap, d.nuclei
    return (
        f"O OWASP ZAP completou a varredura de API em {tempo_pt(z.tempo_s)}, enquanto o Nuclei levou "
        f"{tempo_pt(n.tempo_s)} — uma diferença de {num_pt(d.razao_tempo, 1)}× para entregar o mesmo único "
        "acerto real (HEADERS). "
        "Mesmo recortado às famílias misconfiguration, exposures e miscellaneous, o Nuclei dispara centenas "
        "de templates sobre as 30 URLs extraídas do OpenAPI com concorrência limitada (-c 10 -rate-limit 40) "
        "para não derrubar o worker único do backend. "
        "Na prática, o ZAP cabe em cada pull request de CI, enquanto o Nuclei nesse perfil exige execução assíncrona."
    )


def _figura_g5(d: Diagnostico) -> str:
    m = d.mcnemar
    figura = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.46, 0.54],
        subplot_titles=(
            f"Tabela pareada do McNemar (n = {m.n_confirmadas} confirmadas)",
            "Menor p-valor bicaudal possível × pares discordantes",
        ),
    )

    matriz = [[m.a_ambas, m.b_so_zap], [m.c_so_nuclei, m.d_nenhuma]]
    textos = [
        [f"a = {m.a_ambas}<br>(HEADERS)", f"b = {m.b_so_zap}<br>(só ZAP)"],
        [f"c = {m.c_so_nuclei}<br>(só Nuclei)", f"d = {m.d_nenhuma}<br>(WEBHOOK-TEMPO)"],
    ]
    figura.add_trace(
        go.Heatmap(
            x=["Nuclei: detectou", "Nuclei: não detectou"],
            y=["ZAP: detectou", "ZAP: não detectou"],
            z=matriz,
            text=textos,
            texttemplate="%{text}",
            colorscale=[[0.0, "#f8fafc"], [1.0, "#93c5fd"]],
            zmin=0,
            zmax=max(1, m.n_confirmadas),
            showscale=False,
            hovertemplate="%{y} · %{x}<br>Falhas: %{z}<extra></extra>",
        ),
        row=1,
        col=1,
    )

    ks = list(range(1, 11))
    p_mins = [float(stats.binomtest(k, k, 0.5, alternative="two-sided").pvalue) for k in ks]
    figura.add_trace(
        go.Scatter(
            x=ks,
            y=p_mins,
            mode="lines+markers",
            name="Menor p-valor possível (unanimidade)",
            line=dict(color="#2563eb", width=3),
            marker=dict(size=8),
            hovertemplate="Discordantes (b+c) = %{x}<br>Menor p-valor: %{y:.4f}<extra></extra>",
        ),
        row=1,
        col=2,
    )
    figura.add_trace(
        go.Scatter(
            x=[m.n_confirmadas],
            y=[m.menor_p_possivel],
            mode="markers+text",
            name=f"Teto do nosso n = {m.n_confirmadas}",
            marker=dict(color=COR_FP, size=13, symbol="star"),
            text=[f"n = {m.n_confirmadas} → p ≥ {num_pt(m.menor_p_possivel, 2)}"],
            textposition="top right",
            hovertemplate=f"Com n = {m.n_confirmadas} confirmadas, p nunca fica abaixo de {m.menor_p_possivel:.2f}<extra></extra>",
        ),
        row=1,
        col=2,
    )
    figura.add_hline(
        y=ALFA,
        line_dash="dash",
        line_color=COR_FP,
        annotation_text="α = 0,05 (exige b+c ≥ 6)",
        annotation_position="top right",
        row=1,
        col=2,
    )

    figura.update_yaxes(autorange="reversed", row=1, col=1)
    figura.update_xaxes(title_text="Pares discordantes (b + c)", dtick=1, row=1, col=2)
    figura.update_yaxes(title_text="Menor p-valor bicaudal possível", range=[0, 1.08], row=1, col=2)
    figura.update_layout(
        title=f"Teste de McNemar: p = {num_pt(m.p_valor, 4)} (b = {m.b_so_zap}, c = {m.c_so_nuclei}) e limite de poder",
        template="plotly_white",
        legend_title_text="Curva",
        margin=dict(l=55, r=25, t=90, b=60),
    )
    return figura.to_html(
        full_html=False,
        include_plotlyjs=False,
        div_id="grafico-g5",
        config={"responsive": True, "displaylogo": False},
    )


def _texto_g5(d: Diagnostico) -> str:
    m = d.mcnemar
    return (
        f"Sobre as {m.n_confirmadas} falhas confirmadas, não houve nenhum par discordante "
        f"(b = {m.b_so_zap} só ZAP, c = {m.c_so_nuclei} só Nuclei), levando a p = {num_pt(m.p_valor, 4)} no "
        "McNemar binomial exato bicaudal e razão de chances indefinida (diferença de proporções = "
        f"{num_pt(m.diff_recall_pp, 1)} p.p.). "
        f"A ressalva de poder é decisiva: com n = {m.n_confirmadas}, mesmo que uma ferramenta pegasse todas "
        f"as falhas sozinha, o menor p-valor possível seria {num_pt(m.menor_p_possivel, 2)}, e seriam "
        f"necessários ao menos b + c ≥ {m.min_discordantes_alfa} pares discordantes para rejeitar H₀ a 5%. "
        "Por isso, não rejeitar H₀ não prova equivalência — a conclusão apoia-se na descritiva, no tamanho "
        "do efeito nulo observado e na diferença de tempo."
    )


def _tabela_mcnemar(d: Diagnostico) -> str:
    m = d.mcnemar
    z, n = d.zap, d.nuclei
    return (
        "<div class=\"tabela\"><table>"
        "<thead><tr><th>Indicador</th><th>Valor observado</th><th>Leitura</th></tr></thead>"
        "<tbody>"
        f"<tr><td>Pares concordantes / discordantes</td><td class=\"num\">a={m.a_ambas}, d={m.d_nenhuma} · b={m.b_so_zap}, c={m.c_so_nuclei}</td>"
        "<td>Ambas pegaram HEADERS; nenhuma pegou WEBHOOK-TEMPO.</td></tr>"
        f"<tr><td>McNemar exato (bicaudal)</td><td class=\"num\">p = {num_pt(m.p_valor, 4)}</td>"
        "<td>Não rejeita H₀ a α = 0,05 (sem discordantes).</td></tr>"
        f"<tr><td>Razão de chances (b / c)</td><td class=\"num\">{escape(formatar_razao_chances(m.razao_de_chances))}</td>"
        f"<td>Diferença entre proporções: {num_pt(m.diff_recall_pp, 1)} p.p. em detecção ({pct_pt(z.recall)} vs. {pct_pt(n.recall)}) "
        f"e {num_pt(m.diff_precisao_pp, 1)} p.p. em precisão.</td></tr>"
        f"<tr><td>Piso de p-valor para n = {m.n_confirmadas}</td><td class=\"num\">p ≥ {num_pt(m.menor_p_possivel, 4)}</td>"
        f"<td>Poder estatístico nulo a 5%; rejeição exige b + c ≥ {m.min_discordantes_alfa} discordantes.</td></tr>"
        "</tbody></table></div>"
    )


def _secao_validade_conclusao(d: Diagnostico) -> str:
    z, n, m, c = d.zap, d.nuclei, d.mcnemar, d.concordancia
    linhas_ameacas = "".join(
        f"<tr><td><strong>{escape(titulo)}</strong></td><td>{escape(risco)}</td><td>{escape(mitigacao)}</td></tr>"
        for titulo, risco, mitigacao in AMEACAS_VALIDADE
    )
    linhas_sete = "".join(
        f"<tr><td><strong>{escape(cat)}</strong></td><td>{escape(cls)}</td><td>{escape(just)}</td></tr>"
        for cat, cls, just in SETE_CATEGORIAS
    )
    return (
        "<h3>Ameaças à validade e mitigações</h3>"
        "<div class=\"tabela\"><table>"
        "<thead><tr><th>Ameaça</th><th>Risco</th><th>Mitigação adotada</th></tr></thead>"
        f"<tbody>{linhas_ameacas}</tbody></table></div>"
        "<h3>Impacto prático para quem mantém a API</h3>"
        "<ul class=\"lista\">"
        f"<li><strong>CI/CD:</strong> o OWASP ZAP ({tempo_pt(z.tempo_s)}) roda a cada pull request sem travar o "
        f"pipeline; o Nuclei ({tempo_pt(n.tempo_s)}, {num_pt(d.razao_tempo, 1)}× mais lento) só faz sentido em "
        "varreduras periódicas fora do caminho crítico.</li>"
        f"<li><strong>Triagem obrigatória:</strong> com precisão de {pct_pt(z.precisao)} em ambos os scanners, "
        "dois terços dos alertas distintos são falsos positivos; usar alertas crus gera ruído e fadiga.</li>"
        f"<li><strong>Limites de scanners caixa-preta:</strong> a falha em API2 (<code>WEBHOOK-TEMPO</code>) e "
        f"os {len(d.controles_seguros)} controles de acesso/negócio (BOLA, BFLA, JWT, gate de assinatura, críticos "
        "sob LGPD e ECA Digital) exigem revisão de código e testes manuais autenticados.</li>"
        "</ul>"
        "<h3>As 7 categorias da pesquisa (revisadas pós-coleta)</h3>"
        "<div class=\"tabela\"><table>"
        "<thead><tr><th>Categoria</th><th>Classificação</th><th>Justificativa</th></tr></thead>"
        f"<tbody>{linhas_sete}</tbody></table></div>"
        "<h3>Conclusão</h3>"
        "<div class=\"destaque\">"
        f"<strong>Resposta à pergunta de pesquisa:</strong> contra o backend real do VocabKids (v1.0.3+16), "
        f"OWASP ZAP e Nuclei divergem nos rótulos de alerta (Jaccard {num_pt(c.jaccard, 3)}, kappa "
        f"{num_pt(c.kappa, 3)}), mas chegam ao mesmo resultado sobre as falhas reais: ambos pegaram apenas "
        f"<code>HEADERS</code> (API8), ambos perderam <code>WEBHOOK-TEMPO</code> (API2) e ambos ficaram em "
        f"precisão de {pct_pt(z.precisao)} e cobertura de {z.cobertura_owasp}/10 categorias OWASP API Top 10 "
        f"(McNemar p = {num_pt(m.p_valor, 4)}, ressalvado o poder nulo com n = {m.n_confirmadas}). "
        f"A diferença decisiva é o custo operacional: o ZAP rodou em {tempo_pt(z.tempo_s)} contra "
        f"{tempo_pt(n.tempo_s)} do Nuclei ({num_pt(d.razao_tempo, 1)}× mais rápido), tornando-se a melhor opção "
        "para checagens contínuas — sempre complementado por revisão manual para falhas de código e autorização."
        "</div>"
    )


def gerar(destino: Path = DESTINO, data_dir: Path = DATA) -> Path:
    """Gera o HTML autocontido do dashboard do Lab05 a partir dos dados versionados."""
    d = analise.carregar(data_dir)
    html = MODELO.substitute(
        dashboard=DASHBOARD,
        repositorio=REPOSITORIO,
        board=BOARD,
        pergunta=_secao_pergunta(d),
        g1=_figura_g1(d),
        texto_g1=_texto_g1(d),
        tabela_triagem=_tabela_triagem(d),
        g2=_figura_g2(d),
        texto_g2=_texto_g2(d),
        g3=_figura_g3(d),
        texto_g3=_texto_g3(d),
        g4=_figura_g4(d),
        texto_g4=_texto_g4(d),
        g5=_figura_g5(d),
        texto_g5=_texto_g5(d),
        tabela_mcnemar=_tabela_mcnemar(d),
        validade_conclusao=_secao_validade_conclusao(d),
    )
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(html, encoding="utf-8")
    return destino


def main() -> int:
    print(f"dashboard em {gerar()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
