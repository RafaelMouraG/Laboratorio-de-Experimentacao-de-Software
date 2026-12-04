"""Monta o dashboard do Lab05 como um único HTML que abre sem servidor.

Lê exclusivamente os dados versionados em `lab05/data/` via `lab05.analise.analise.carregar`, sem
recalcular a coleta nem o motor de métricas.

A página é o fundo da apresentação de 10 minutos (`lab05/apresentacao.md`): a leitura principal fica
curta e em linguagem simples, e o detalhe (evidências, triagem, tabelas completas) fica recolhido em
blocos "ver detalhes". O relatório completo está em `lab05/relatorio/`.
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

# Evidências públicas de alto impacto (critério 2a do enunciado). Números com fonte e data de consulta.
IMPACTO_FERRAMENTAS = [
    {
        "nome": "OWASP ZAP",
        "numero": "6,2 milhões",
        "unidade": "de inicializações em novembro de 2025",
        "detalhe": "Mantido pela OWASP, com releases em 2026; usamos a versão 2.16.1.",
        "fonte": "Telemetria oficial do ZAP",
        # A série mensal "ZAP Starts" (soma das versões) dá 6.240.175 em 2025-11. A página-resumo
        # /docs/statistics/ mostra só o mês mais recente, por isso o link aponta para o gráfico mensal.
        "url": "https://www.zaproxy.org/docs/statistics/bar-charts/#zap-starts",
    },
    {
        "nome": "Nuclei",
        "numero": "33,5 mil",
        "unidade": "estrelas no GitHub (consulta em dez. 2026)",
        "detalhe": "Mantido pela ProjectDiscovery, com commits diários; usamos a versão 3.11.1.",
        "fonte": "Repositório oficial do Nuclei",
        "url": "https://github.com/projectdiscovery/nuclei",
    },
]

# GQM no template de Basili, Caldiera e Rombach, igual ao do relatório (lab05/relatorio/relatorio.tex).
GQM_OBJETIVO = [
    ("Analisar", "ferramentas automáticas de varredura de segurança (OWASP ZAP e Nuclei)"),
    ("com o propósito de", "avaliar"),
    ("com respeito a", "concordância, precisão, cobertura e custo em tempo"),
    ("do ponto de vista do", "desenvolvedor que mantém o aplicativo"),
    ("no contexto de", "um teste de invasão sobre um backend FastAPI real em ambiente local"),
]

# (rótulo, pergunta, métricas, escala, âncora da seção onde a resposta aparece)
GQM_PERGUNTAS = [
    (
        "Principal",
        "Quando rodam contra um aplicativo real, o OWASP ZAP e o Nuclei concordam nas falhas que apontam, "
        "e com que confiabilidade cada um acerta?",
        "Índice de Jaccard; kappa de Cohen; concordância nas falhas confirmadas",
        "Razão (0 a 1); intervalar (−1 a 1); razão (0 a 100%)",
        "concordancia",
    ),
    (
        "Apoio (i)",
        "Qual é a precisão de cada ferramenta frente à referência manual?",
        "Precisão = VP / (VP + FP) sobre alertas distintos; detecção = falhas confirmadas detectadas / total",
        "Razão (0 a 100%)",
        "precisao-cobertura",
    ),
    (
        "Apoio (ii)",
        "Qual é a cobertura no OWASP API Security Top 10 (2023)?",
        "Categorias API1 a API10 com ao menos um VP",
        "Contagem absoluta (0 a 10)",
        "precisao-cobertura",
    ),
    (
        "Apoio (iii)",
        "Qual é o custo em tempo de varredura?",
        "Tempo de relógio de ponta a ponta do container",
        "Razão (segundos)",
        "tempo",
    ),
    (
        "Apoio (iv)",
        "O teste pareado de McNemar indica diferença na taxa de detecção das falhas confirmadas?",
        "p-valor do McNemar exato; razão de chances b / c; diferença de proporções",
        "Nominal (detectou / não detectou), pareada por falha",
        "mcnemar",
    ),
]

# O que veio dos laboratórios anteriores e o que é novo (seção 4 do enunciado).
REAPROVEITADO = [
    ("Lab01", "Coleta automatizada, dados versionados no repositório e Kanban no GitHub Projects."),
    ("Lab02", "Ferramenta automática comparada com uma referência humana (lá, LLM × codificação manual; aqui, scanner × pentest manual)."),
    ("Lab04", "Escolha do teste de hipótese, erro tipo I, poder estatístico e dashboard interativo."),
    ("Novo", "Pentest manual com evidência, scanners em Docker contra um alvo isolado, concordância (Jaccard e kappa) e McNemar pareado."),
]

# Resumo de uma linha por ameaça; o texto completo (risco e mitigação) fica em AMEACAS_VALIDADE.
AMEACAS_CURTAS = {
    "Validade de conclusão": "Só 2 falhas reais: o teste estatístico quase não tem poder.",
    "Validade interna": "Versões e configurações mudam o resultado; fixamos tudo e documentamos.",
    "Validade de construto": "Contar alertas crus engana; medimos acerto contra o pentest manual.",
    "Validade externa": "Um único backend FastAPI; o resultado não vale para qualquer API.",
    "Conflito de interesse": "Um integrante é dono do app; avaliamos as ferramentas, não o app.",
}

# Nome curto, em português, de cada categoria do OWASP API Security Top 10 (2023).
OWASP_CURTO = {
    "API1": "Objeto de outro usuário",
    "API2": "Autenticação",
    "API3": "Propriedade de objeto",
    "API4": "Consumo de recursos",
    "API5": "Função restrita",
    "API6": "Fluxo de negócio",
    "API7": "SSRF",
    "API8": "Configuração",
    "API9": "Inventário da API",
    "API10": "APIs de terceiros",
}

FERRAMENTAS = {
    "zap": {"nome": "OWASP ZAP", "cor": "#2563eb"},
    "nuclei": {"nome": "Nuclei", "cor": "#d97706"},
}
COR_VP = "#16a34a"
COR_FP = "#94a3b8"
COR_ALERTA = "#dc2626"
CONFIG_PLOTLY = {"responsive": True, "displaylogo": False}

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
header { padding: 3rem max(1.25rem, calc((100% - 1180px) / 2)); color: white; background: linear-gradient(135deg, #111827, #293b63); }
header h1 { max-width: 880px; margin: 0 0 .8rem; font-size: clamp(2rem, 5vw, 3.2rem); line-height: 1.05; }
header p { max-width: 760px; color: #dbe7ff; font-size: 1.05rem; line-height: 1.5; }
nav { display: flex; flex-wrap: wrap; gap: .7rem; margin-top: 1.4rem; }
nav a { padding: .65rem .9rem; border: 1px solid #7185ad; border-radius: .65rem; color: white; text-decoration: none; }
nav a:hover { background: #ffffff18; }
main { width: min(1180px, calc(100% - 2rem)); margin: 2rem auto 5rem; }
section { margin: 1.2rem 0; padding: clamp(1.2rem, 3vw, 2.2rem); border: 1px solid #dbe2ee; border-radius: 1rem; background: white; box-shadow: 0 10px 30px #23304a0b; }
h2 { margin-top: 0; color: #14213d; }
h3 { color: #263b67; margin-top: 1.6rem; }
p { line-height: 1.6; }
.respostas { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
.resposta { padding: 1.1rem 1.3rem; border-radius: .7rem; background: #eff6ff; border-left: 4px solid #2563eb; line-height: 1.6; }
.resposta.uso { background: #f0fdf4; border-left-color: #16a34a; }
.resposta h3 { margin: 0 0 .4rem; font-size: 1.05rem; }
.resposta p { margin: 0; }
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: .9rem; margin: 1.2rem 0 0; }
.kpi { padding: .95rem 1.05rem; border: 1px solid #dbe2ee; border-radius: .75rem; background: #f8fafd; }
.kpi .rotulo { font-size: .82rem; color: #475569; text-transform: uppercase; letter-spacing: .03em; }
.kpi .valor { margin-top: .25rem; font-size: 1.45rem; font-weight: 700; color: #14213d; font-variant-numeric: tabular-nums; }
.kpi .detalhe { margin-top: .2rem; font-size: .86rem; color: #475569; }
.cartoes { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 1rem; margin: 1rem 0; }
.cartao { padding: 1rem 1.1rem; border: 1px solid #dbe2ee; border-radius: .75rem; background: #f8fafd; line-height: 1.5; }
.cartao .titulo { font-weight: 700; color: #14213d; }
.cartao .numero { margin-top: .3rem; font-size: 1.35rem; font-weight: 700; color: #263b67; }
.cartao .texto { margin-top: .2rem; font-size: .92rem; color: #475569; }
.cartao a { font-size: .86rem; color: #2563eb; }
.gqm { display: grid; grid-template-columns: max-content 1fr; gap: .45rem 1.2rem; margin: 1rem 0; padding: 1.1rem 1.3rem; border-left: 4px solid #506995; border-radius: .5rem; background: #f6f8fc; line-height: 1.5; }
.gqm dt { color: #475569; font-style: italic; }
.gqm dd { margin: 0; font-weight: 600; color: #14213d; }
@media (max-width: 600px) { .gqm { grid-template-columns: 1fr; gap: .1rem; } .gqm dd { margin-bottom: .5rem; } }
.hipoteses { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 1rem; margin: 1rem 0; }
.hipotese { padding: 1rem; border-left: 4px solid #506995; border-radius: .4rem; background: #f6f8fc; line-height: 1.55; }
.grafico { min-height: 440px; }
.leitura { margin: 1.2rem 0 0; padding: 1rem 1.2rem; border-radius: .7rem; background: #f1f5fb; line-height: 1.65; }
.destaque { margin: 1rem 0; padding: 1.1rem 1.3rem; border-left: 4px solid #2563eb; border-radius: .5rem; background: #eff6ff; line-height: 1.65; }
td.certo { color: #166534; font-weight: 600; }
td.errado { color: #b91c1c; font-weight: 600; }
.tabela { overflow-x: auto; margin-top: 1rem; }
table { width: 100%; border-collapse: collapse; font-size: .93rem; }
th, td { padding: .6rem .7rem; border-bottom: 1px solid #dbe2ee; text-align: left; vertical-align: top; }
th { color: #263b67; background: #f6f8fc; }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
code { padding: .1rem .32rem; border-radius: .25rem; background: #eef2f9; font-size: .88em; }
ul.lista { line-height: 1.65; padding-left: 1.25rem; }
details { margin-top: 1rem; border: 1px solid #dbe2ee; border-radius: .7rem; background: #fbfcfe; }
details > summary { padding: .75rem 1rem; cursor: pointer; color: #263b67; font-weight: 600; }
details[open] > summary { border-bottom: 1px solid #dbe2ee; }
details > .tabela, details > p { margin: 0; padding: .4rem 1rem 1rem; }
footer { padding: 2rem; color: #64748b; text-align: center; }
@media (max-width: 600px) { section { padding: 1rem; } .grafico { min-height: 380px; } }
</style>
</head>
<body>
<header>
  <h1>OWASP ZAP × Nuclei contra uma API real</h1>
  <p>Lab05: duas ferramentas populares de teste de segurança rodaram contra a mesma API, uma cópia isolada do backend do VocabKids, e foram comparadas com um pentest manual feito pelo grupo.</p>
  <nav aria-label="Links do projeto">
    <a href="$dashboard">Dashboard publicado</a>
    <a href="$repositorio">Repositório</a>
    <a href="$board">GitHub Projects</a>
  </nav>
</header>
<main>
  <section id="resumo">
    <h2>Em resumo</h2>
    $resumo
  </section>

  <section id="pergunta">
    <h2>1. O que testamos e por quê</h2>
    $pergunta
  </section>

  <section id="descritiva">
    <h2>2. Quantos alertas cada ferramenta gerou</h2>
    <div class="grafico">$g1</div>
    <p class="leitura">$texto_g1</p>
    $tabela_triagem
  </section>

  <section id="precisao-cobertura">
    <h2>3. Quanto cada ferramenta acerta</h2>
    <div class="grafico">$g2</div>
    <p class="leitura">$texto_g2</p>
  </section>

  <section id="concordancia">
    <h2>4. As duas ferramentas concordam?</h2>
    <div class="grafico">$g3</div>
    <p class="leitura">$texto_g3</p>
  </section>

  <section id="tempo">
    <h2>5. Quanto tempo cada uma leva</h2>
    <div class="grafico">$g4</div>
    <p class="leitura">$texto_g4</p>
  </section>

  <section id="mcnemar">
    <h2>6. Dá para dizer que uma é melhor? (teste de McNemar)</h2>
    <div class="grafico">$g5</div>
    <p class="leitura">$texto_g5</p>
    $tabela_mcnemar
  </section>

  <section id="validade-conclusao">
    <h2>7. Impacto, limites e conclusão</h2>
    $validade_conclusao
  </section>
</main>
<footer>Laboratório de Experimentação de Software — PUC Minas · <a href="$repositorio/tree/main/lab05/relatorio">relatório completo</a></footer>
</body>
</html>
""")


def _detalhes(resumo: str, conteudo: str) -> str:
    return f"<details><summary>{escape(resumo)}</summary>{conteudo}</details>"


def _horas_pt(segundos: float) -> str:
    if segundos < 3600:
        return f"{num_pt(segundos / 60, 1)} min"
    return f"{num_pt(segundos / 3600, 0)} h"


def _secao_resumo(d: Diagnostico) -> str:
    z, n, m, c = d.zap, d.nuclei, d.mcnemar, d.concordancia
    return (
        "<div class=\"respostas\">"
        "<div class=\"resposta\"><h3>O que o estudo mostrou</h3><p>"
        f"ZAP e Nuclei não tiveram nenhum alerta em comum, mas chegaram ao mesmo resultado nas "
        f"{m.n_confirmadas} falhas reais: as duas acharam os cabeçalhos de segurança ausentes e as duas "
        f"perderam a falha do webhook. Acertam igual ({pct_pt(z.precisao)} dos alertas), cobrem igual "
        f"({z.cobertura_owasp} de 10 categorias OWASP) e só diferem no tempo: {tempo_pt(z.tempo_s).split(' (')[0]} "
        f"contra {tempo_pt(n.tempo_s).split(' (')[0]}."
        "</p></div>"
        "<div class=\"resposta uso\"><h3>O que isso significa para quem usa</h3><p>"
        "Para checar uma API a cada mudança de código, o ZAP entrega o mesmo resultado em segundos. "
        "Nenhum dos dois dispensa revisão humana: 2 em cada 3 alertas são alarmes falsos, e falhas de "
        "lógica e de autorização só aparecem com revisão de código e testes manuais."
        "</p></div>"
        "</div>"
        "<div class=\"kpis\">"
        f"<div class=\"kpi\"><div class=\"rotulo\">Falhas reais no alvo</div>"
        f"<div class=\"valor\">{m.n_confirmadas} de {len(d.referencia)} testes</div>"
        f"<div class=\"detalhe\">{len(d.controles_seguros)} defesas funcionaram no pentest manual</div></div>"
        f"<div class=\"kpi\"><div class=\"rotulo\">Alertas corretos</div>"
        f"<div class=\"valor\">{pct_pt(z.precisao)} nas duas</div>"
        "<div class=\"detalhe\">2 em cada 3 alertas são alarme falso</div></div>"
        f"<div class=\"kpi\"><div class=\"rotulo\">Alertas em comum</div>"
        f"<div class=\"valor\">{c.s11} de {c.s11 + c.s10 + c.s01}</div>"
        f"<div class=\"detalhe\">mas {pct_pt(m.concordancia_confirmadas, 0)} de acordo nas falhas reais</div></div>"
        f"<div class=\"kpi\"><div class=\"rotulo\">Tempo de varredura</div>"
        f"<div class=\"valor\">{num_pt(z.tempo_s, 1)} s × {num_pt(n.tempo_s / 60, 1)} min</div>"
        f"<div class=\"detalhe\">ZAP {num_pt(d.razao_tempo, 1)}× mais rápido</div></div>"
        "</div>"
    )


def _secao_pergunta(d: Diagnostico) -> str:
    cartoes_impacto = "".join(
        "<div class=\"cartao\">"
        f"<div class=\"titulo\">{escape(f['nome'])}</div>"
        f"<div class=\"numero\">{escape(f['numero'])}</div>"
        f"<div class=\"texto\">{escape(f['unidade'])}. {escape(f['detalhe'])}</div>"
        f"<a href=\"{escape(f['url'])}\">Fonte: {escape(f['fonte'])}</a>"
        "</div>"
        for f in IMPACTO_FERRAMENTAS
    )
    cartao_alvo = (
        "<div class=\"cartao\">"
        "<div class=\"titulo\">VocabKids (só o alvo)</div>"
        f"<div class=\"numero\">{d.rotas_openapi} rotas</div>"
        f"<div class=\"texto\">e {d.operacoes_openapi} operações HTTP no backend FastAPI (v1.0.3+16). "
        "App do grupo, atacado numa cópia local isolada, sem rede externa e sem dados reais de crianças.</div>"
        "</div>"
    )
    cartoes_reaproveitado = "".join(
        f"<div class=\"cartao\"><div class=\"titulo\">{escape(lab)}</div>"
        f"<div class=\"texto\">{escape(texto)}</div></div>"
        for lab, texto in REAPROVEITADO
    )

    linhas_curta = "".join(
        "<tr>"
        f"<td><code>{escape(i['id'])}</code></td>"
        f"<td>{escape(i['nome'])}</td>"
        f"<td>{escape(i['categoria_owasp'])}</td>"
        f"<td class=\"{'errado' if i['confirmada'] else 'certo'}\">"
        f"{'Falha confirmada' if i['confirmada'] else 'Defesa funcionou'}</td>"
        "</tr>"
        for i in d.referencia
    )
    linhas_evidencia = "".join(
        "<tr>"
        f"<td><code>{escape(i['id'])}</code></td>"
        f"<td><code>{escape(i['rota'])}</code></td>"
        f"<td>{escape(i['evidencia'])}</td>"
        "</tr>"
        for i in d.referencia
    )

    objetivo = "".join(f"<dt>{escape(rotulo)}</dt><dd>{escape(texto)}</dd>" for rotulo, texto in GQM_OBJETIVO)
    linhas_gqm = "".join(
        "<tr>"
        f"<td><strong>{escape(rotulo)}</strong></td>"
        f"<td>{escape(pergunta)}</td>"
        f"<td>{escape(metricas)}</td>"
        f"<td>{escape(escala)}</td>"
        f"<td><a href=\"#{ancora}\">ver</a></td>"
        "</tr>"
        for rotulo, pergunta, metricas, escala, ancora in GQM_PERGUNTAS
    )

    return (
        "<h3>Objetivo (GQM, template de Basili)</h3>"
        f"<dl class=\"gqm\">{objetivo}</dl>"
        "<h3>Perguntas e métricas</h3>"
        "<div class=\"tabela\"><table>"
        "<thead><tr><th>Pergunta</th><th></th><th>Métricas</th><th>Escala</th><th>Resposta</th></tr></thead>"
        f"<tbody>{linhas_gqm}</tbody></table></div>"
        "<h3>O software avaliado são as ferramentas, não o app</h3>"
        "<p>ZAP e Nuclei são o objeto da pesquisa: reais, em operação e de alto impacto. O VocabKids é só o "
        "alvo onde elas rodam, o que também afasta o conflito de interesse de um integrante ser o dono do app.</p>"
        f"<div class=\"cartoes\">{cartoes_impacto}{cartao_alvo}</div>"
        "<h3>Hipóteses</h3>"
        "<div class=\"hipoteses\">"
        "<div class=\"hipotese\"><strong>H₀ (nula):</strong> ZAP e Nuclei detectam as falhas reais na mesma "
        "proporção.</div>"
        "<div class=\"hipotese\"><strong>H₁ (alternativa):</strong> uma das ferramentas detecta mais falhas "
        "reais que a outra (teste pareado de McNemar, α = 0,05).</div>"
        "</div>"
        f"<h3>A referência: pentest manual com {len(d.referencia)} testes</h3>"
        "<p>Antes das ferramentas, o grupo atacou cada ponto sensível da API à mão. É contra esse gabarito "
        "que cada alerta foi julgado correto ou alarme falso.</p>"
        "<div class=\"tabela\"><table>"
        "<thead><tr><th>Teste</th><th>O que tentamos</th><th>OWASP</th><th>Resultado</th></tr></thead>"
        f"<tbody>{linhas_curta}</tbody></table></div>"
        + _detalhes(
            "Ver rota e evidência de cada teste",
            "<div class=\"tabela\"><table>"
            "<thead><tr><th>Teste</th><th>Rota</th><th>Evidência registrada</th></tr></thead>"
            f"<tbody>{linhas_evidencia}</tbody></table></div>",
        )
        + "<h3>O que veio dos laboratórios anteriores</h3>"
        f"<div class=\"cartoes\">{cartoes_reaproveitado}</div>"
    )


def _figura_g1(d: Diagnostico) -> str:
    z, n = d.zap, d.nuclei
    figura = make_subplots(
        rows=1,
        cols=2,
        subplot_titles=(
            "Alertas diferentes: corretos e alarmes falsos",
            "Alertas diferentes por categoria OWASP",
        ),
    )

    ferramentas = [z.rotulo, n.rotulo]
    for nome, valores, cor, sigla in (
        ("Correto (VP)", [z.vp, n.vp], COR_VP, "VP"),
        ("Alarme falso (FP)", [z.fp, n.fp], COR_FP, "FP"),
    ):
        figura.add_trace(
            go.Bar(
                x=ferramentas,
                y=valores,
                name=nome,
                marker_color=cor,
                text=[str(v) for v in valores],
                textposition="inside",
                customdata=[[z.ocorrencias_brutas], [n.ocorrencias_brutas]],
                hovertemplate=(
                    f"%{{x}}<br>{nome}: %{{y}}<br>Ocorrências brutas da ferramenta: %{{customdata[0]}}"
                    f"<extra>{sigla}</extra>"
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
    rotulos_cat = [f"{cat.codigo}<br>{OWASP_CURTO.get(cat.codigo, '')}" for cat in cats_ativas]
    for chave, vp, fp in (
        ("zap", [c.zap_vp for c in cats_ativas], [c.zap_fp for c in cats_ativas]),
        ("nuclei", [c.nuclei_vp for c in cats_ativas], [c.nuclei_fp for c in cats_ativas]),
    ):
        nome = FERRAMENTAS[chave]["nome"]
        totais = [a + b for a, b in zip(vp, fp)]
        figura.add_trace(
            go.Bar(
                x=rotulos_cat,
                y=totais,
                name=nome,
                marker_color=FERRAMENTAS[chave]["cor"],
                text=[str(t) for t in totais],
                textposition="outside",
                customdata=[[c.nome, a, b] for c, a, b in zip(cats_ativas, vp, fp)],
                hovertemplate=(
                    f"%{{customdata[0]}}<br>{nome}: %{{y}} alertas "
                    f"(%{{customdata[1]}} corretos, %{{customdata[2]}} falsos)<extra></extra>"
                ),
            ),
            row=1,
            col=2,
        )
    figura.add_trace(
        go.Scatter(
            x=rotulos_cat,
            y=[cat.confirmadas_manuais for cat in cats_ativas],
            mode="markers",
            name="Falha real (pentest manual)",
            marker=dict(symbol="diamond", size=12, color="#111827"),
            customdata=[cat.nome for cat in cats_ativas],
            hovertemplate="%{customdata}<br>Falhas reais no pentest manual: %{y}<extra></extra>",
        ),
        row=1,
        col=2,
    )

    max_y = max(z.achados_distintos, n.achados_distintos) + 2
    figura.update_yaxes(title_text="Achados distintos", range=[0, max_y], dtick=1, row=1, col=1)
    figura.update_yaxes(range=[0, max_y], dtick=1, row=1, col=2)
    figura.update_layout(
        barmode="group",
        template="plotly_white",
        margin=dict(l=55, r=25, t=60, b=60),
    )
    return figura.to_html(full_html=False, include_plotlyjs=True, div_id="grafico-g1", config=CONFIG_PLOTLY)


def _texto_g1(d: Diagnostico) -> str:
    z, n = d.zap, d.nuclei
    return (
        f"Em ocorrências brutas foram {z.ocorrencias_brutas} no ZAP e {n.ocorrencias_brutas} no Nuclei, mas "
        f"quase tudo é o mesmo aviso repetido em várias rotas: juntando as repetições, sobram "
        f"{z.achados_distintos} alertas diferentes no ZAP ({z.vp} corretos) e {n.achados_distintos} no Nuclei "
        f"({n.vp} correto). Comparar pelo volume bruto faria o Nuclei parecer quase 3× melhor sem ter achado "
        "nada a mais, um caso da Lei de Goodhart. Quase todos os alertas são de configuração (API8), e a falha "
        "real do webhook (API2) não recebeu alerta de nenhuma das duas."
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
            f"<td class=\"{classe}\">{'Correto' if t['veredito'] == 'VP' else 'Alarme falso'}</td>"
            f"<td>{escape(t['falha_confirmada'] or '—')}</td>"
            "</tr>"
        )
    return _detalhes(
        f"Ver a triagem de cada alerta ({len(d.triagem)} alertas diferentes, triagem.csv)",
        "<div class=\"tabela\"><table>"
        "<thead><tr><th>Ferramenta</th><th>OWASP</th><th>Alerta</th><th>Severidade</th>"
        "<th class=\"num\">Repetições</th><th>Veredito</th><th>Falha real</th></tr></thead>"
        f"<tbody>{''.join(linhas)}</tbody></table></div>",
    )


def _figura_g2(d: Diagnostico) -> str:
    z, n, m = d.zap, d.nuclei, d.mcnemar
    figura = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.42, 0.58],
        horizontal_spacing=0.22,
        subplot_titles=(
            "Quanto cada uma acerta (%)",
            "Cobertura no OWASP API Top 10 (2023)",
        ),
    )

    metricas_x = ["Precisão<br>(alertas corretos)", "Detecção<br>(falhas reais achadas)"]
    for chave, r in (("zap", z), ("nuclei", n)):
        figura.add_trace(
            go.Bar(
                x=metricas_x,
                y=[100 * r.precisao, 100 * r.recall],
                name=FERRAMENTAS[chave]["nome"],
                marker_color=FERRAMENTAS[chave]["cor"],
                text=[pct_pt(r.precisao, 0), pct_pt(r.recall, 0)],
                textposition="outside",
                customdata=[
                    [f"{r.vp} de {r.achados_distintos} alertas"],
                    [f"{r.falhas_detectadas} de {m.n_confirmadas} falhas reais"],
                ],
                hovertemplate=f"%{{x}}<br>{FERRAMENTAS[chave]['nome']}: %{{y:.1f}}% (%{{customdata[0]}})<extra></extra>",
            ),
            row=1,
            col=1,
        )

    cats = list(d.categorias)
    y_labels = [f"{c.codigo} {OWASP_CURTO.get(c.codigo, '')}" for c in cats]
    x_cols = ["Testado<br>à mão", "Falha<br>real", "ZAP<br>acertou", "Nuclei<br>acertou"]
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
            str(c.provas_manuais) if c.provas_manuais else "",
            "✓" if c.confirmadas_manuais else "",
            "✓" if c.zap_vp else "",
            "✓" if c.nuclei_vp else "",
        ])

    figura.add_trace(
        go.Heatmap(
            x=x_cols,
            y=y_labels,
            z=z_vals,
            text=texto_celulas,
            texttemplate="%{text}",
            customdata=[[c.nome] * len(x_cols) for c in cats],
            colorscale=[[0.0, "#f1f5f9"], [0.5, "#bfdbfe"], [1.0, "#2563eb"]],
            zmin=0,
            zmax=2,
            showscale=False,
            xgap=2,
            ygap=2,
            hovertemplate="%{customdata}<br>%{x}: %{text}<extra></extra>",
        ),
        row=1,
        col=2,
    )

    figura.update_yaxes(title_text="Percentual (%)", range=[0, 100], row=1, col=1)
    figura.update_yaxes(autorange="reversed", row=1, col=2)
    figura.update_layout(
        barmode="group",
        template="plotly_white",
        height=490,
        margin=dict(l=55, r=25, t=60, b=65),
    )
    return figura.to_html(full_html=False, include_plotlyjs=False, div_id="grafico-g2", config=CONFIG_PLOTLY)


def _texto_g2(d: Diagnostico) -> str:
    z, n, m = d.zap, d.nuclei, d.mcnemar
    return (
        f"As duas empataram: só 1 em cada 3 alertas era problema de verdade (precisão de {pct_pt(z.precisao)} "
        f"em ambas) e cada uma encontrou {z.falhas_detectadas} das {m.n_confirmadas} falhas reais "
        f"({pct_pt(z.recall)}). No OWASP API Security Top 10, as duas cobriram {z.cobertura_owasp} de 10 "
        "categorias, a de configuração (API8, cabeçalhos de segurança ausentes). A falha do webhook (API2) só "
        "aparece lendo o código, por isso nenhuma ferramenta que testa a API de fora conseguiu vê-la."
    )


def _figura_g3(d: Diagnostico) -> str:
    c, m = d.concordancia, d.mcnemar
    figura = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.52, 0.48],
        subplot_titles=(
            "Índices de concordância",
            f"Quem apontou cada um dos {c.n} itens comparados",
        ),
    )

    metricas = [
        "Jaccard<br>(alertas em comum)",
        "Kappa de Cohen<br>(acordo além do acaso)",
        "Acordo nas<br>falhas reais",
    ]
    valores = [c.jaccard, c.kappa, m.concordancia_confirmadas]
    cores = ["#64748b", COR_ALERTA if c.kappa < 0 else "#2563eb", COR_VP]
    rotulos = [num_pt(c.jaccard, 3), num_pt(c.kappa, 3), pct_pt(m.concordancia_confirmadas, 0)]

    figura.add_trace(
        go.Bar(
            x=metricas,
            y=valores,
            marker_color=cores,
            text=rotulos,
            textposition="outside",
            showlegend=False,
            hovertemplate="%{x}<br>Valor: %{y:.3f}<extra></extra>",
        ),
        row=1,
        col=1,
    )
    figura.add_hline(y=0, line_color="#334155", line_width=1.5, row=1, col=1)

    matriz = [[c.s11, c.s10], [c.s01, c.s00]]
    textos_m = [
        [f"Ambas<br>{c.s11}", f"Só o ZAP<br>{c.s10}"],
        [f"Só o Nuclei<br>{c.s01}", f"Nenhuma<br>{c.s00}"],
    ]
    figura.add_trace(
        go.Heatmap(
            x=["Nuclei apontou", "Nuclei não apontou"],
            y=["ZAP apontou", "ZAP não apontou"],
            z=matriz,
            text=textos_m,
            texttemplate="%{text}",
            colorscale=[[0.0, "#f8fafc"], [0.5, "#dbeafe"], [1.0, "#3b82f6"]],
            showscale=False,
            xgap=2,
            ygap=2,
            hovertemplate=(
                "%{y} · %{x}: %{z} itens<br>Itens = alertas diferentes das duas ferramentas "
                "+ as falhas reais do pentest manual<extra></extra>"
            ),
        ),
        row=1,
        col=2,
    )

    figura.update_yaxes(title_text="Valor do índice", range=[-1.0, 1.2], row=1, col=1)
    figura.update_yaxes(autorange="reversed", row=1, col=2)
    figura.update_layout(template="plotly_white", margin=dict(l=55, r=25, t=60, b=65))
    return figura.to_html(full_html=False, include_plotlyjs=False, div_id="grafico-g3", config=CONFIG_PLOTLY)


def _texto_g3(d: Diagnostico) -> str:
    c, m = d.concordancia, d.mcnemar
    return (
        f"Nos nomes dos alertas, as ferramentas não coincidiram em nenhum: {c.s10} só do ZAP e {c.s01} só do "
        f"Nuclei (Jaccard {num_pt(c.jaccard, 3)}), e o kappa de Cohen de {num_pt(c.kappa, 3)} indica acordo "
        f"abaixo do que se esperaria ao acaso. Nas {m.n_confirmadas} falhas reais, porém, o acordo foi de "
        f"{pct_pt(m.concordancia_confirmadas, 0)}: as duas pegaram os cabeçalhos ausentes e as duas perderam o "
        "webhook. Cada ferramenta dá nome e recorte próprios aos alertas e erra em lugares diferentes, mas "
        "chega ao mesmo veredito sobre o que importa."
    )


def _figura_g4(d: Diagnostico) -> str:
    z, n = d.zap, d.nuclei
    figura = go.Figure(
        go.Bar(
            x=[z.rotulo, n.rotulo],
            y=[z.tempo_s, n.tempo_s],
            marker_color=[FERRAMENTAS["zap"]["cor"], FERRAMENTAS["nuclei"]["cor"]],
            text=[tempo_pt(z.tempo_s), tempo_pt(n.tempo_s).split(" (")[0]],
            textposition="outside",
            showlegend=False,
            hovertemplate="%{x}<br>Tempo: %{y:.2f} s<extra></extra>",
        )
    )
    figura.update_yaxes(title_text="Tempo de varredura (segundos)", type="log", range=[0.5, 4.1])
    figura.update_layout(
        title=(
            f"Nuclei foi {num_pt(d.razao_tempo, 1)}× mais lento que o OWASP ZAP"
            "<br><sup>Escala logarítmica: cada linha de grade vale 10× a anterior</sup>"
        ),
        template="plotly_white",
        margin=dict(l=60, r=25, t=90, b=50),
    )
    return figura.to_html(full_html=False, include_plotlyjs=False, div_id="grafico-g4", config=CONFIG_PLOTLY)


def _texto_g4(d: Diagnostico) -> str:
    z, n = d.zap, d.nuclei
    return (
        f"O ZAP terminou em {tempo_pt(z.tempo_s)} e o Nuclei em {tempo_pt(n.tempo_s).split(' (')[0]}, ou seja, "
        f"o Nuclei foi {num_pt(d.razao_tempo, 1)}× mais lento para entregar o mesmo único acerto. Ele dispara "
        "centenas de testes prontos (templates) em cada rota, e precisamos limitar o ritmo para não derrubar "
        "o backend. Na prática, o ZAP cabe em cada pull request, e o Nuclei, nesse perfil, só em varreduras "
        "agendadas."
    )


def _figura_g5(d: Diagnostico) -> str:
    m = d.mcnemar
    figura = make_subplots(
        rows=1,
        cols=2,
        column_widths=[0.46, 0.54],
        subplot_titles=(
            f"As {m.n_confirmadas} falhas reais, pareadas",
            "Por que tão poucas falhas não bastam",
        ),
    )

    matriz = [[m.a_ambas, m.b_so_zap], [m.c_so_nuclei, m.d_nenhuma]]
    textos = [
        [f"Ambas detectaram<br>{m.a_ambas} (cabeçalhos)", f"Só o ZAP<br>{m.b_so_zap}"],
        [f"Só o Nuclei<br>{m.c_so_nuclei}", f"Nenhuma<br>{m.d_nenhuma} (webhook)"],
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
            xgap=2,
            ygap=2,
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
            name="Menor p-valor possível",
            line=dict(color="#2563eb", width=3),
            marker=dict(size=8),
            hovertemplate=(
                "Se houvesse %{x} discordâncias, todas a favor da mesma ferramenta,<br>"
                "o p-valor seria %{y:.4f}<extra></extra>"
            ),
        ),
        row=1,
        col=2,
    )
    figura.add_trace(
        go.Scatter(
            x=[m.n_confirmadas],
            y=[m.menor_p_possivel],
            mode="markers+text",
            name="Nosso caso",
            marker=dict(color=COR_ALERTA, size=13, symbol="star"),
            text=[f"nosso caso: p ≥ {num_pt(m.menor_p_possivel, 2)}"],
            textposition="top right",
            hovertemplate=(
                f"Com {m.n_confirmadas} falhas reais, o p-valor nunca fica abaixo de "
                f"{num_pt(m.menor_p_possivel, 2)}<extra></extra>"
            ),
        ),
        row=1,
        col=2,
    )
    figura.add_hline(
        y=ALFA,
        line_dash="dash",
        line_color=COR_ALERTA,
        annotation_text="α = 0,05 (exige b+c ≥ 6)",
        annotation_position="top right",
        row=1,
        col=2,
    )

    figura.update_yaxes(autorange="reversed", row=1, col=1)
    figura.update_xaxes(title_text="Pares discordantes (b + c)", dtick=1, row=1, col=2)
    figura.update_yaxes(title_text="Menor p-valor possível", range=[0, 1.08], row=1, col=2)
    figura.update_layout(
        template="plotly_white",
        showlegend=False,
        margin=dict(l=55, r=25, t=60, b=60),
    )
    return figura.to_html(full_html=False, include_plotlyjs=False, div_id="grafico-g5", config=CONFIG_PLOTLY)


def _texto_g5(d: Diagnostico) -> str:
    m = d.mcnemar
    return (
        "O teste de McNemar olha só as falhas em que as ferramentas discordam, e aqui não houve nenhuma: "
        f"p = {num_pt(m.p_valor, 4)}, sem diferença entre elas. Isso não prova que sejam iguais: com só "
        f"{m.n_confirmadas} falhas reais, mesmo que uma ferramenta acertasse tudo sozinha o p-valor nunca "
        f"cairia abaixo de {num_pt(m.menor_p_possivel, 2)}, e seriam precisos ao menos "
        f"b + c ≥ {m.min_discordantes_alfa} discordâncias para chegar a 5% de significância. Por isso a "
        f"conclusão se apoia no tamanho do efeito (diferença de {num_pt(m.diff_recall_pp, 1)} pontos "
        "percentuais) e no tempo, não no p-valor."
    )


def _tabela_mcnemar(d: Diagnostico) -> str:
    m = d.mcnemar
    z, n = d.zap, d.nuclei
    return _detalhes(
        "Ver os números do teste",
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
        "</tbody></table></div>",
    )


def _secao_validade_conclusao(d: Diagnostico) -> str:
    z, n, m, c = d.zap, d.nuclei, d.mcnemar, d.concordancia
    faltando = {titulo for titulo, _, _ in AMEACAS_VALIDADE} - AMEACAS_CURTAS.keys()
    if faltando:
        raise KeyError(f"ameaça sem resumo curto no dashboard: {sorted(faltando)}")

    execucoes = 100
    custo_zap = execucoes * z.tempo_s
    custo_nuclei = execucoes * n.tempo_s

    lista_ameacas = "".join(
        f"<li><strong>{escape(titulo)}:</strong> {escape(AMEACAS_CURTAS[titulo])}</li>"
        for titulo, _, _ in AMEACAS_VALIDADE
    )
    linhas_ameacas = "".join(
        f"<tr><td><strong>{escape(titulo)}</strong></td><td>{escape(risco)}</td><td>{escape(mitigacao)}</td></tr>"
        for titulo, risco, mitigacao in AMEACAS_VALIDADE
    )
    cartoes_sete = "".join(
        f"<div class=\"cartao\"><div class=\"texto\">{escape(cat)}</div>"
        f"<div class=\"titulo\">{escape(cls)}</div></div>"
        for cat, cls, _ in SETE_CATEGORIAS
    )
    linhas_sete = "".join(
        f"<tr><td><strong>{escape(cat)}</strong></td><td>{escape(cls)}</td><td>{escape(just)}</td></tr>"
        for cat, cls, just in SETE_CATEGORIAS
    )
    return (
        "<h3>Impacto para quem mantém uma API</h3>"
        "<ul class=\"lista\">"
        f"<li><strong>Custo de pipeline:</strong> a cada {execucoes} execuções (por exemplo, {execucoes} pull "
        f"requests), o ZAP ocupa cerca de {_horas_pt(custo_zap)} de pipeline e o Nuclei cerca de "
        f"{_horas_pt(custo_nuclei)}, para o mesmo acerto. Como o ZAP foi iniciado "
        f"{IMPACTO_FERRAMENTAS[0]['numero']} de vezes só em novembro de 2025, o custo de cada execução pesa "
        "em escala.</li>"
        f"<li><strong>Triagem obrigatória:</strong> com {pct_pt(z.precisao)} de alertas corretos, alguém "
        "precisa revisar cada alerta; usar a saída crua gera ruído e fadiga.</li>"
        f"<li><strong>Limite das ferramentas:</strong> a falha do webhook e as {len(d.controles_seguros)} "
        "defesas de acesso e de negócio (BOLA, BFLA, JWT, limite de assinatura), críticas num app infantil "
        "sob LGPD e ECA Digital, só se verificam com revisão de código e testes manuais autenticados.</li>"
        "</ul>"
        "<h3>O que não dá para afirmar</h3>"
        "<ul class=\"lista\">"
        f"<li>Que uma ferramenta detecta mais que a outra: com {m.n_confirmadas} falhas reais o teste não tem "
        "poder para mostrar diferença.</li>"
        "<li>Que os números valem para qualquer API: foi um único backend FastAPI, com uma configuração de "
        "cada ferramenta.</li>"
        f"<li>Que o Nuclei é sempre {num_pt(d.razao_tempo, 0)}× mais lento: o tempo depende dos templates e "
        "do limite de ritmo que escolhemos.</li>"
        "<li>Que o VocabKids está seguro: o pentest manual cobriu os pontos sensíveis mapeados, não tudo.</li>"
        "</ul>"
        "<h3>Ameaças à validade</h3>"
        f"<ul class=\"lista\">{lista_ameacas}</ul>"
        + _detalhes(
            "Ver risco e mitigação de cada ameaça",
            "<div class=\"tabela\"><table>"
            "<thead><tr><th>Ameaça</th><th>Risco</th><th>Mitigação adotada</th></tr></thead>"
            f"<tbody>{linhas_ameacas}</tbody></table></div>",
        )
        + "<h3>As 7 categorias da pesquisa</h3>"
        f"<div class=\"cartoes\">{cartoes_sete}</div>"
        + _detalhes(
            "Ver a justificativa de cada categoria",
            "<div class=\"tabela\"><table>"
            "<thead><tr><th>Categoria</th><th>Classificação</th><th>Justificativa</th></tr></thead>"
            f"<tbody>{linhas_sete}</tbody></table></div>",
        )
        + "<h3>Conclusão</h3>"
        "<div class=\"destaque\">"
        "<strong>Resposta à pergunta de pesquisa:</strong> contra o backend real do VocabKids, ZAP e Nuclei "
        f"divergem nos nomes dos alertas (Jaccard {num_pt(c.jaccard, 3)}, kappa {num_pt(c.kappa, 3)}), mas "
        "chegam ao mesmo resultado sobre as falhas reais: as duas pegaram só os cabeçalhos ausentes (API8) e "
        f"as duas perderam o webhook (API2), com {pct_pt(z.precisao)} de precisão e {z.cobertura_owasp} de 10 "
        f"categorias OWASP cobertas (McNemar p = {num_pt(m.p_valor, 4)}, sem poder para concluir com "
        f"n = {m.n_confirmadas}). A diferença decisiva é o custo: o ZAP rodou em "
        f"{tempo_pt(z.tempo_s)} e o Nuclei em {tempo_pt(n.tempo_s).split(' (')[0]}, o que faz do ZAP a melhor "
        "opção para checagens contínuas, sempre com revisão manual para falhas de código e de autorização."
        "</div>"
    )


def gerar(destino: Path = DESTINO, data_dir: Path = DATA) -> Path:
    """Gera o HTML autocontido do dashboard do Lab05 a partir dos dados versionados."""
    d = analise.carregar(data_dir)
    html = MODELO.substitute(
        dashboard=DASHBOARD,
        repositorio=REPOSITORIO,
        board=BOARD,
        resumo=_secao_resumo(d),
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
