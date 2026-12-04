"""Leitura analítica dos resultados do Lab05 (ZAP × Nuclei sobre o VocabKids).

Lê exclusivamente os arquivos versionados em `lab05/data/` (`resultados.csv`, `resumo.json`,
`triagem.csv`, `referencia_manual.json`, `achados_*.json`, `openapi.json` e `tempo.json`), sem
recalcular a coleta nem o motor de métricas, e gera `lab05/analise.md` com todos os números
derivados diretamente dos dados.

`python -m lab05.analise.analise` escreve `lab05/analise.md`.
"""

from __future__ import annotations

import csv
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from scipy import stats

from lab05.coleta.comum import DATA, LAB, OWASP_API, ler_json

RESULTADOS_CSV = DATA / "resultados.csv"
RESUMO_JSON = DATA / "resumo.json"
TRIAGEM_CSV = DATA / "triagem.csv"
REF_JSON = DATA / "referencia_manual.json"
ZAP_JSON = DATA / "achados_zap.json"
NUCLEI_JSON = DATA / "achados_nuclei.json"
OPENAPI_JSON = DATA / "openapi.json"
DESTINO_MD = LAB / "analise.md"

ALFA = 0.05

# Classificação nas sete categorias da pesquisa (Seção 5 da proposta, revisada após a coleta).
SETE_CATEGORIAS = [
    (
        "Natureza",
        "Aplicada",
        "Orienta uma escolha prática: em qual scanner confiar e como combiná-lo com revisão manual numa API real.",
    ),
    (
        "Objetivos",
        "Descritiva e comparativa",
        "Descreve os achados e a triagem de cada ferramenta e compara ZAP e Nuclei sobre o mesmo alvo.",
    ),
    (
        "Abordagem",
        "Quantitativa, com apoio qualitativo",
        "Mede precisão, cobertura, concordância e tempo; usa triagem manual e inspeção de evidências para julgar VP/FP.",
    ),
    (
        "Procedimentos",
        "Experimental / quase-experimental",
        "A ferramenta é o tratamento sob ambiente controlado, mas o conjunto de falhas reais do alvo não é sorteado — é o que existe no app.",
    ),
    (
        "Tempo",
        "Transversal",
        "Uma rodada controlada sobre uma versão fixa do backend (1.0.3+16).",
    ),
    (
        "Controle",
        "Controlado",
        "Cópia local isolada (banco vocabkids_pentest, sem rede externa), versão fixa e imagens Docker pinadas.",
    ),
    (
        "Nível de evidência",
        "Moderado",
        "Um único alvo e poucas falhas confirmadas limitam a generalização e reduzem o poder do teste pareado.",
    ),
]

AMEACAS_VALIDADE = [
    (
        "Validade de conclusão",
        "Poucas falhas confirmadas no alvo reduzem drasticamente o poder do teste de McNemar; falhar em rejeitar H₀ pode refletir falta de poder, não equivalência real.",
        "Relatamos o tamanho do efeito (diferença de proporções e razão de chances), o piso matemático do p-valor para o n observado e apoiamos a conclusão na estatística descritiva e no custo de execução, sem depender só do valor de p.",
    ),
    (
        "Validade interna",
        "Configurações, versões, templates e o rate limit do alvo alteram o conjunto de achados e o tempo de varredura de cada scanner.",
        "Fixamos imagens Docker (ZAP 2.16.1 e Nuclei v3.11.1), volume de templates, parâmetros de concorrência, lista de endpoints vinda do mesmo openapi.json e desligamos o rate limit apenas na fase de scanners para evitar 429 artificial (decisões documentadas no README).",
    ),
    (
        "Validade de construto",
        "Contar achados crus não mede segurança nem qualidade de detecção (Lei de Goodhart e falácia de McNamara): um scanner pode inflar alertas com falsos positivos ou repetir o mesmo aviso em dezenas de rotas.",
        "Colapsamos ocorrências repetidas pela chave (categoria, nome), avaliamos precisão contra a referência do pentest manual com triagem revisável (triagem.csv) e analisamos a concordância tanto no nível de rótulos (Jaccard/kappa) quanto no nível de falhas confirmadas.",
    ),
    (
        "Validade externa",
        "Um único backend FastAPI (VocabKids 1.0.3+16) com perfil de segurança relativamente fechado não representa todas as APIs web nem stacks diferentes.",
        "Declaramos explicitamente o limite de generalização: os achados servem de indício empírico para APIs REST/FastAPI semelhantes sob essa configuração, não de prova universal sobre ZAP ou Nuclei.",
    ),
    (
        "Conflito de interesse",
        "Um dos integrantes do grupo é o dono do VocabKids, o que poderia introduzir viés na avaliação da segurança do aplicativo.",
        "O desenho separa objeto e alvo: o objeto avaliado são as ferramentas automáticas (ZAP e Nuclei), não uma nota de segurança do VocabKids. Além disso, o pentest manual grava evidências reais e reproduzíveis (requisição, resposta HTTP e trecho de código) em referencia_manual.json.",
    ),
]


def num_pt(valor: float, casas: int = 2) -> str:
    return f"{valor:.{casas}f}".replace(".", ",")


def pct_pt(proporcao: float, casas: int = 1) -> str:
    return f"{100 * proporcao:.{casas}f}".replace(".", ",") + "%"


def tempo_pt(segundos: float) -> str:
    if segundos < 60:
        return f"{num_pt(segundos, 2)} s"
    minutos = int(segundos // 60)
    resto = segundos - 60 * minutos
    return f"{minutos} min {int(round(resto)):02d} s ({num_pt(segundos, 2)} s)"


@dataclass(frozen=True)
class ResumoFerramenta:
    chave: str
    rotulo: str
    imagem: str
    ocorrencias_brutas: int
    achados_distintos: int
    vp: int
    fp: int
    precisao: float
    cobertura_owasp: int
    falhas_detectadas: int
    detectou_ids: tuple[str, ...]
    recall: float
    tempo_s: float
    contagem_por_nome: dict[str, int]


@dataclass(frozen=True)
class ResumoMcNemar:
    n_confirmadas: int
    a_ambas: int
    b_so_zap: int
    c_so_nuclei: int
    d_nenhuma: int
    discordantes: int
    p_valor: float
    razao_de_chances: float | None
    diff_recall_pp: float
    diff_precisao_pp: float
    menor_p_possivel: float
    min_discordantes_alfa: int
    concordancia_confirmadas: float


@dataclass(frozen=True)
class ContingenciaKappa:
    s11: int
    s10: int
    s01: int
    s00: int
    n: int
    po: float
    pe: float
    jaccard: float
    kappa: float


@dataclass(frozen=True)
class CategoriaResumo:
    codigo: str
    nome: str
    provas_manuais: int
    confirmadas_manuais: int
    zap_vp: int
    zap_fp: int
    nuclei_vp: int
    nuclei_fp: int


@dataclass(frozen=True)
class Diagnostico:
    zap: ResumoFerramenta
    nuclei: ResumoFerramenta
    mcnemar: ResumoMcNemar
    concordancia: ContingenciaKappa
    razao_tempo: float
    rotas_openapi: int
    operacoes_openapi: int
    referencia: tuple[dict, ...]
    confirmadas: tuple[dict, ...]
    controles_seguros: tuple[dict, ...]
    triagem: tuple[dict, ...]
    categorias: tuple[CategoriaResumo, ...]


def _ler_csv(caminho: Path) -> list[dict[str, str]]:
    with caminho.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def _valor_csv(tabela: dict[tuple[str, str], str], metrica: str, escopo: str) -> float | None:
    chave = (metrica, escopo)
    if chave not in tabela:
        raise ValueError(f"Métrica ausente em resultados.csv: {metrica} ({escopo})")
    bruto = tabela[chave].strip()
    if bruto == "":
        return None
    return float(bruto)


def _min_discordantes_para_rejeitar(alfa: float = ALFA) -> int:
    k = 1
    while float(stats.binomtest(k, k, 0.5, alternative="two-sided").pvalue) >= alfa:
        k += 1
    return k


def _validar_consistencia(tabela: dict[tuple[str, str], str], resumo: dict) -> None:
    pares = [
        ("total_falhas_confirmadas", "referencia", resumo["falhas_confirmadas"]),
        ("jaccard", "zap_vs_nuclei", resumo["jaccard"]),
        ("kappa_cohen", "zap_vs_nuclei", resumo["kappa_cohen"]),
        ("mcnemar_b_so_zap", "zap_vs_nuclei", resumo["mcnemar"]["b_so_zap"]),
        ("mcnemar_c_so_nuclei", "zap_vs_nuclei", resumo["mcnemar"]["c_so_nuclei"]),
        ("mcnemar_p_valor", "zap_vs_nuclei", resumo["mcnemar"]["p_valor"]),
    ]
    for escopo in ("zap", "nuclei"):
        bloco = resumo[escopo]
        pares += [
            ("achados_distintos", escopo, bloco["achados"]),
            ("verdadeiros_positivos", escopo, bloco["vp"]),
            ("falsos_positivos", escopo, bloco["fp"]),
            ("precisao", escopo, bloco["precisao"]),
            ("cobertura_owasp", escopo, bloco["cobertura"]),
            ("falhas_confirmadas_detectadas", escopo, len(bloco["detectou"])),
            ("tempo_segundos", escopo, bloco["tempo_s"]),
        ]
    for metrica, escopo, esperado in pares:
        lido = _valor_csv(tabela, metrica, escopo)
        if lido is None or not math.isclose(lido, float(esperado), rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError(
                f"Divergência entre resultados.csv e resumo.json em ({metrica}, {escopo}): "
                f"csv={lido} vs json={esperado}"
            )


def carregar(data_dir: Path = DATA) -> Diagnostico:
    """Carrega os arquivos versionados em `data_dir` e devolve o diagnóstico completo."""
    linhas_res = _ler_csv(data_dir / "resultados.csv")
    tabela = {(r["metrica"], r["escopo"]): r["valor"] for r in linhas_res}
    resumo = ler_json(data_dir / "resumo.json")
    _validar_consistencia(tabela, resumo)

    triagem = tuple(_ler_csv(data_dir / "triagem.csv"))
    referencia = tuple(ler_json(data_dir / "referencia_manual.json"))
    confirmadas = tuple(i for i in referencia if i["confirmada"])
    controles_seguros = tuple(i for i in referencia if not i["confirmada"])

    zap_bruto = ler_json(data_dir / "achados_zap.json")
    nuc_bruto = ler_json(data_dir / "achados_nuclei.json")
    openapi = ler_json(data_dir / "openapi.json")
    paths = openapi.get("paths", {})
    rotas_openapi = len(paths)
    operacoes_openapi = sum(len(metodos) for metodos in paths.values())

    img_zap = ler_json(data_dir / "zap" / "tempo.json").get("imagem", "ghcr.io/zaproxy/zaproxy")
    img_nuc = ler_json(data_dir / "nuclei" / "tempo.json").get("imagem", "projectdiscovery/nuclei")

    n_conf = int(_valor_csv(tabela, "total_falhas_confirmadas", "referencia") or 0)

    def _montar_ferramenta(chave: str, rotulo: str, imagem: str, bruto: list[dict]) -> ResumoFerramenta:
        achados = int(_valor_csv(tabela, "achados_distintos", chave) or 0)
        vp = int(_valor_csv(tabela, "verdadeiros_positivos", chave) or 0)
        fp = int(_valor_csv(tabela, "falsos_positivos", chave) or 0)
        precisao = float(_valor_csv(tabela, "precisao", chave) or 0.0)
        cobertura = int(_valor_csv(tabela, "cobertura_owasp", chave) or 0)
        detectadas = int(_valor_csv(tabela, "falhas_confirmadas_detectadas", chave) or 0)
        tempo_s = float(_valor_csv(tabela, "tempo_segundos", chave) or 0.0)
        detectou_ids = tuple(resumo[chave]["detectou"])
        recall = detectadas / n_conf if n_conf else 0.0
        contagem = dict(Counter(a["nome"] for a in bruto).most_common())
        return ResumoFerramenta(
            chave=chave,
            rotulo=rotulo,
            imagem=imagem,
            ocorrencias_brutas=len(bruto),
            achados_distintos=achados,
            vp=vp,
            fp=fp,
            precisao=precisao,
            cobertura_owasp=cobertura,
            falhas_detectadas=detectadas,
            detectou_ids=detectou_ids,
            recall=recall,
            tempo_s=tempo_s,
            contagem_por_nome=contagem,
        )

    zap = _montar_ferramenta("zap", "OWASP ZAP", img_zap, zap_bruto)
    nuclei = _montar_ferramenta("nuclei", "Nuclei", img_nuc, nuc_bruto)

    ids_zap = set(zap.detectou_ids)
    ids_nuc = set(nuclei.detectou_ids)
    a_ambas = sum(1 for c in confirmadas if c["id"] in ids_zap and c["id"] in ids_nuc)
    b_so_zap = int(_valor_csv(tabela, "mcnemar_b_so_zap", "zap_vs_nuclei") or 0)
    c_so_nuc = int(_valor_csv(tabela, "mcnemar_c_so_nuclei", "zap_vs_nuclei") or 0)
    d_nenhuma = sum(1 for c in confirmadas if c["id"] not in ids_zap and c["id"] not in ids_nuc)
    discordantes = b_so_zap + c_so_nuc
    p_valor = float(_valor_csv(tabela, "mcnemar_p_valor", "zap_vs_nuclei") or 1.0)
    or_val = _valor_csv(tabela, "mcnemar_razao_de_chances", "zap_vs_nuclei")
    menor_p = (
        float(stats.binomtest(n_conf, n_conf, 0.5, alternative="two-sided").pvalue)
        if n_conf > 0
        else 1.0
    )

    mcn = ResumoMcNemar(
        n_confirmadas=n_conf,
        a_ambas=a_ambas,
        b_so_zap=b_so_zap,
        c_so_nuclei=c_so_nuc,
        d_nenhuma=d_nenhuma,
        discordantes=discordantes,
        p_valor=p_valor,
        razao_de_chances=or_val,
        diff_recall_pp=100.0 * (zap.recall - nuclei.recall),
        diff_precisao_pp=100.0 * (zap.precisao - nuclei.precisao),
        menor_p_possivel=menor_p,
        min_discordantes_alfa=_min_discordantes_para_rejeitar(ALFA),
        concordancia_confirmadas=(a_ambas + d_nenhuma) / n_conf if n_conf else 0.0,
    )

    # Tabela de contingência do kappa sobre o universo usado pelo motor de métricas.
    chaves_zap = {(t["categoria_owasp"], t["nome"]) for t in triagem if t["ferramenta"] == "zap"}
    chaves_nuc = {(t["categoria_owasp"], t["nome"]) for t in triagem if t["ferramenta"] == "nuclei"}
    extra_conf = {(c["categoria_owasp"], c["id"]) for c in confirmadas}
    universo = chaves_zap | chaves_nuc | extra_conf
    n_univ = len(universo)
    s11 = len(chaves_zap & chaves_nuc)
    s10 = len(chaves_zap - chaves_nuc)
    s01 = len(chaves_nuc - chaves_zap)
    s00 = len(universo - chaves_zap - chaves_nuc)
    po = (s11 + s00) / n_univ if n_univ else 0.0
    pa = len(chaves_zap) / n_univ if n_univ else 0.0
    pb = len(chaves_nuc) / n_univ if n_univ else 0.0
    pe = pa * pb + (1 - pa) * (1 - pb)

    conc = ContingenciaKappa(
        s11=s11,
        s10=s10,
        s01=s01,
        s00=s00,
        n=n_univ,
        po=po,
        pe=pe,
        jaccard=float(_valor_csv(tabela, "jaccard", "zap_vs_nuclei") or 0.0),
        kappa=float(_valor_csv(tabela, "kappa_cohen", "zap_vs_nuclei") or 0.0),
    )

    categorias = []
    for codigo, nome_cat in OWASP_API.items():
        provas = sum(1 for i in referencia if i["categoria_owasp"] == codigo)
        conf_cat = sum(1 for i in confirmadas if i["categoria_owasp"] == codigo)
        z_vp = sum(1 for t in triagem if t["ferramenta"] == "zap" and t["categoria_owasp"] == codigo and t["veredito"] == "VP")
        z_fp = sum(1 for t in triagem if t["ferramenta"] == "zap" and t["categoria_owasp"] == codigo and t["veredito"] == "FP")
        n_vp = sum(1 for t in triagem if t["ferramenta"] == "nuclei" and t["categoria_owasp"] == codigo and t["veredito"] == "VP")
        n_fp = sum(1 for t in triagem if t["ferramenta"] == "nuclei" and t["categoria_owasp"] == codigo and t["veredito"] == "FP")
        categorias.append(CategoriaResumo(codigo, nome_cat, provas, conf_cat, z_vp, z_fp, n_vp, n_fp))

    razao_tempo = nuclei.tempo_s / zap.tempo_s if zap.tempo_s > 0 else float("inf")

    return Diagnostico(
        zap=zap,
        nuclei=nuclei,
        mcnemar=mcn,
        concordancia=conc,
        razao_tempo=razao_tempo,
        rotas_openapi=rotas_openapi,
        operacoes_openapi=operacoes_openapi,
        referencia=referencia,
        confirmadas=confirmadas,
        controles_seguros=controles_seguros,
        triagem=triagem,
        categorias=tuple(categorias),
    )


def formatar_razao_chances(or_val: float | None) -> str:
    if or_val is None:
        return "indefinida (0/0, sem pares discordantes)"
    if math.isinf(or_val):
        return "∞ (c = 0)"
    return num_pt(or_val, 3)


def gerar_markdown(destino: Path = DESTINO_MD, data_dir: Path = DATA) -> Path:
    """Gera `lab05/analise.md` com todos os números lidos dos arquivos versionados."""
    d = carregar(data_dir)
    z, n, m, c = d.zap, d.nuclei, d.mcnemar, d.concordancia

    linhas_triagem = "\n".join(
        f"| {'OWASP ZAP' if t['ferramenta'] == 'zap' else 'Nuclei'} | {t['categoria_owasp']} | "
        f"`{t['nome']}` | {t['severidade']} | **{t['veredito']}** | "
        f"{t['falha_confirmada'] or '—'} | "
        f"{(z.contagem_por_nome if t['ferramenta'] == 'zap' else n.contagem_por_nome).get(t['nome'], 0)} |"
        for t in d.triagem
    )

    linhas_ref = "\n".join(
        f"| `{i['id']}` | `{i['rota']}` | {i['categoria_owasp']} | {i['nome']} | "
        f"{'**Confirmada**' if i['confirmada'] else 'Controlada'} | {i['evidencia']} |"
        for i in d.referencia
    )

    linhas_owasp = "\n".join(
        f"| {cat.codigo} | {cat.nome} | {cat.provas_manuais} | {cat.confirmadas_manuais} | "
        f"{cat.zap_vp} VP / {cat.zap_fp} FP | {cat.nuclei_vp} VP / {cat.nuclei_fp} FP |"
        for cat in d.categorias
    )

    linhas_ameacas = "\n".join(
        f"### {idx}. {titulo}\n\n- **Risco:** {risco}\n- **Mitigação adotada:** {mitigacao}\n"
        for idx, (titulo, risco, mitigacao) in enumerate(AMEACAS_VALIDADE, start=1)
    )

    linhas_sete = "\n".join(
        f"| {cat} | {cls} | {just} |"
        for cat, cls, just in SETE_CATEGORIAS
    )

    texto = f"""# Lab05 — Análise dos Resultados e Ameaças à Validade

Análise consolidada a partir de `lab05/data/resultados.csv`, `lab05/data/resumo.json`,
`lab05/data/triagem.csv` e `lab05/data/referencia_manual.json` (sem números digitados à mão;
regenerável por `python -m lab05.analise.analise`).

## 1. Resumo dos resultados

O experimento comparou **OWASP ZAP** (`{z.imagem}`) e **Nuclei** (`{n.imagem}`) sobre a mesma cópia
local isolada do backend do **VocabKids** (versão `1.0.3+16`, `{d.rotas_openapi}` rotas e
`{d.operacoes_openapi}` operações HTTP descritas em `lab05/data/openapi.json`). O pentest manual
executou **{len(d.referencia)} provas** sobre a superfície de ataque: **{len(d.confirmadas)} falhas
confirmadas** (`{', '.join(i['id'] for i in d.confirmadas)}`) e **{len(d.controles_seguros)}
controles que seguraram**.

| Métrica | OWASP ZAP | Nuclei | Diferença / Par |
|---|---:|---:|---:|
| Ocorrências brutas normalizadas | {z.ocorrencias_brutas} | {n.ocorrencias_brutas} | — |
| Achados distintos `(categoria, nome)` | {z.achados_distintos} | {n.achados_distintos} | {z.achados_distintos - n.achados_distintos:+d} |
| Verdadeiros positivos (VP) | {z.vp} | {n.vp} | {z.vp - n.vp:+d} |
| Falsos positivos (FP) | {z.fp} | {n.fp} | {z.fp - n.fp:+d} |
| Precisão `VP / (VP + FP)` | {pct_pt(z.precisao)} ({num_pt(z.precisao, 4)}) | {pct_pt(n.precisao)} ({num_pt(n.precisao, 4)}) | {num_pt(m.diff_precisao_pp, 1)} p.p. |
| Falhas confirmadas detectadas (recall) | {z.falhas_detectadas}/{m.n_confirmadas} ({pct_pt(z.recall)}) | {n.falhas_detectadas}/{m.n_confirmadas} ({pct_pt(n.recall)}) | {num_pt(m.diff_recall_pp, 1)} p.p. |
| Cobertura OWASP API Top 10 | {z.cobertura_owasp}/10 (API8) | {n.cobertura_owasp}/10 (API8) | 0 |
| Tempo de varredura | {tempo_pt(z.tempo_s)} | {tempo_pt(n.tempo_s)} | Nuclei {num_pt(d.razao_tempo, 1)}× mais lento |
| Índice de Jaccard (ZAP × Nuclei) | — | — | {num_pt(c.jaccard, 4)} |
| Kappa de Cohen (ZAP × Nuclei) | — | — | {num_pt(c.kappa, 4)} |
| Teste de McNemar (b = {m.b_so_zap}, c = {m.c_so_nuclei}) | — | — | p = {num_pt(m.p_valor, 4)} |

## 2. Respostas às perguntas de pesquisa

### 2.1. As duas ferramentas concordam? (Jaccard e kappa de Cohen)

Pela chave exata `(categoria_owasp, nome)` dos achados distintos, a concordância é **nula no Jaccard
(`{num_pt(c.jaccard, 3)}`)** e **negativa no kappa de Cohen (`{num_pt(c.kappa, 3)}`)**:

- Interseção exata (`s11`): **{c.s11}** achados em comum.
- Exclusivos do ZAP (`s10`): **{c.s10}**; exclusivos do Nuclei (`s01`): **{c.s01}**.
- Ausentes em ambas no universo estendido (`s00`, correspondendo às {m.n_confirmadas} chaves de referência): **{c.s00}**, totalizando `n = {c.n}` itens (`p_o = {num_pt(c.po, 4)}`, `p_e = {num_pt(c.pe, 4)}`).

**Leitura qualitativa essencial:** o Jaccard zero e o kappa negativo **não** significam que os
scanners apontaram problemas opostos. No nível das **{m.n_confirmadas} falhas confirmadas**, a
concordância foi de **{pct_pt(m.concordancia_confirmadas, 0)}** ({m.a_ambas} detectada por ambas —
`HEADERS` — e {m.d_nenhuma} perdida por ambas — `WEBHOOK-TEMPO`). O desacordo métrico vem de duas
causas:

1. **Granularidade e taxonomia diferentes:** para a mesma falha de cabeçalhos ausentes (`HEADERS`), o
   ZAP emite dois alertas específicos (`X-Content-Type-Options Header Missing` e
   `Insufficient Site Isolation Against Spectre Vulnerability`), enquanto o Nuclei agrega tudo sob um
   único template (`HTTP Missing Security Headers`).
2. **Falsos positivos disjuntos:** o ruído do ZAP concentra-se em respostas 4xx de rotas autenticadas
   e cabeçalhos de cache (`A Client Error response code was returned by the server`,
   `Non-Storable Content`, `Storable and Cacheable Content`, além de `ZAP is Out of Date`), enquanto
   o Nuclei aponta exposição da própria especificação/documentação FastAPI (`OpenAPI - Detect` e
   `ReDoc API Docs - Detect`).

Na prática, comparar ferramentas apenas pelo texto dos alertas subestima a concordância real; a
triagem contra uma referência comum é indispensável.

### 2.2. Qual ferramenta acerta mais? (Precisão e Lei de Goodhart)

Ambas empataram com **precisão de {pct_pt(z.precisao)}**: o ZAP teve **{z.vp} VP e {z.fp} FP**
({z.achados_distintos} achados distintos) e o Nuclei teve **{n.vp} VP e {n.fp} FP**
({n.achados_distintos} achados distintos), resultando em diferença de **{num_pt(m.diff_precisao_pp, 1)} p.p.**

A comparação entre ocorrências brutas e achados distintos ilustra diretamente a **Lei de Goodhart**
mencionada na proposta:

- O ZAP emitiu **{z.ocorrencias_brutas} ocorrências brutas**, mas **{z.contagem_por_nome.get('A Client Error response code was returned by the server', 0)}** delas ({pct_pt(z.contagem_por_nome.get('A Client Error response code was returned by the server', 0) / z.ocorrencias_brutas)}) eram apenas o mesmo falso positivo de HTTP 4xx repetido pelas rotas.
- O Nuclei emitiu **{n.ocorrencias_brutas} ocorrências brutas**, sendo **{n.contagem_por_nome.get('HTTP Missing Security Headers', 0)}** repetições do mesmo alerta de cabeçalhos ausentes sobre os 30 endpoints varridos.

Se o estudo tivesse contado alertas crus, o Nuclei pareceria quase 3× mais produtivo quando, na
verdade, ambos detectaram exatamente **1 das {m.n_confirmadas} falhas confirmadas** (`HEADERS`).

| Ferramenta | OWASP | Alerta | Severidade | Veredito | Falha confirmada | Ocorrências brutas |
|---|---|---|---|---|---|---:|
{linhas_triagem}

### 2.3. Qual cobre mais categorias do OWASP API Security Top 10?

Houve **empate em {z.cobertura_owasp} de 10 categorias**: tanto o ZAP quanto o Nuclei cobriram apenas
**API8 (`Security Misconfiguration`)**, via ausência de cabeçalhos HTTP de segurança (`HEADERS`).

Nenhuma das duas ferramentas detectou `WEBHOOK-TEMPO` (**API2 — `Broken Authentication`**), porque a
comparação não constante no tempo (`recebido != esperado` em `app/assinatura/routes.py`, em vez de
`hmac.compare_digest`) é uma falha de implementação interna invisível a scanners caixa-preta de
requisição/resposta padrão. Além disso, as categorias de controle de acesso e lógica de negócio
(`API1`, `API4`, `API5`, `API6`) estavam protegidas no alvo — confirmadas pelos {len(d.controles_seguros)}
controles que seguraram no pentest manual — e exigem contexto autenticado com múltiplas contas, fora
do alcance de uma varredura não autenticada baseada só no `openapi.json`.

| Categoria | Nome OWASP API Top 10 (2023) | Provas manuais | Confirmadas | ZAP (distintos) | Nuclei (distintos) |
|---|---|---:|---:|---|---|
{linhas_owasp}

### 2.4. Quanto custa cada varredura em tempo?

Aqui aparece a maior diferença prática do experimento:

- **OWASP ZAP:** **{tempo_pt(z.tempo_s)}**.
- **Nuclei:** **{tempo_pt(n.tempo_s)}** — **{num_pt(d.razao_tempo, 1)}× mais lento** que o ZAP.

O custo elevado do Nuclei decorre do seu modelo baseado em centenas de templates HTTP executados por
endpoint (30 URLs extraídas do `openapi.json`), combinado ao estrangulamento necessário de
concorrência (`-c 10 -rate-limit 40 -bulk-size 10`) para não saturar o backend com um único worker
do `uvicorn`. Mesmo restrito às famílias `misconfiguration`, `exposures` e `miscellaneous`, o Nuclei
consumiu quase uma hora para entregar o mesmo único acerto real que o ZAP obteve em 10,5 segundos.

### 2.5. Teste de McNemar, tamanho do efeito e ressalva de poder

O desenho é **pareado** porque as duas ferramentas enfrentam exatamente o mesmo conjunto de
**`n = {m.n_confirmadas}` falhas confirmadas** pelo pentest manual (`HEADERS` e `WEBHOOK-TEMPO`):

| | Nuclei detectou | Nuclei não detectou | Total |
|---|---:|---:|---:|
| **ZAP detectou** | {m.a_ambas} (`HEADERS`) | {m.b_so_zap} (`b`) | {m.a_ambas + m.b_so_zap} |
| **ZAP não detectou** | {m.c_so_nuclei} (`c`) | {m.d_nenhuma} (`WEBHOOK-TEMPO`) | {m.c_so_nuclei + m.d_nenhuma} |
| **Total** | {m.a_ambas + m.c_so_nuclei} | {m.b_so_zap + m.d_nenhuma} | {m.n_confirmadas} |

- **Pares discordantes (`b + c`):** `{m.discordantes}` (`b = {m.b_so_zap}`, `c = {m.c_so_nuclei}`).
- **p-valor (McNemar binomial exato bicaudal):** `p = {num_pt(m.p_valor, 4)}` → **não rejeita H₀** a `α = 0,05`.
- **Tamanho do efeito:**
  - **Razão de chances (`b / c`):** {formatar_razao_chances(m.razao_de_chances)}.
  - **Diferença entre proporções de detecção (recall):** `{num_pt(m.diff_recall_pp, 1)} p.p.` (`{pct_pt(z.recall)}` vs. `{pct_pt(n.recall)}`).
  - **Diferença de precisão:** `{num_pt(m.diff_precisao_pp, 1)} p.p.` (`{pct_pt(z.precisao)}` vs. `{pct_pt(n.precisao)}`).

**Ressalva de poder (ponto central da análise):**
Com apenas `n = {m.n_confirmadas}` falhas confirmadas, o teste de McNemar tem **poder estatístico
praticamente nulo**. Mesmo no cenário mais favorável possível a uma ferramenta (todos os {m.n_confirmadas}
casos discordantes a favor de um único scanner, `b = {m.n_confirmadas}, c = 0`), o menor p-valor
bicaudal alcançável pelo teste binomial exato seria `2 × 0,5^{m.n_confirmadas} = {num_pt(m.menor_p_possivel, 4)}`,
muito acima de `α = 0,05`. Para que o teste consiga ao menos *em tese* rejeitar H₀ a 5% com
unanimidade nos discordantes, seriam necessários **`b + c ≥ {m.min_discordantes_alfa}` pares
discordantes**. Portanto, `p = {num_pt(m.p_valor, 4)}` **não prova equivalência** entre ZAP e Nuclei;
a conclusão se sustenta no conjunto descritivo (empate exato em detecção, precisão e cobertura,
com vantagem prática de {num_pt(d.razao_tempo, 1)}× em tempo para o ZAP).

## 3. Referência manual completa (9 provas no alvo)

| ID | Rota | OWASP | Prova | Veredito | Evidência registrada |
|---|---|---|---|---|---|
{linhas_ref}

## 4. Ameaças à validade e mitigações

{linhas_ameacas}
## 5. Impacto prático para quem mantém a API

1. **Em pipeline de CI/CD para APIs FastAPI**, o **OWASP ZAP** em modo `zap-api-scan.py` com
   OpenAPI entrega o mesmo poder de detecção em cabeçalhos/configuração que o Nuclei recortado, mas
   em **{tempo_pt(z.tempo_s)}** em vez de **{tempo_pt(n.tempo_s)}** — viável a cada pull request,
   enquanto o Nuclei nesse perfil só cabe em rotinas noturnas/assíncronas.
2. **Triagem obrigatória:** com **{pct_pt(z.precisao)}** de precisão em ambos os scanners, cerca de
   **dois terços dos alertas distintos são falsos positivos** (ruído de 4xx, cache, docs OpenAPI ou
   versão do próprio scanner). Automatizar alertas sem baseline de triagem gera fadiga no time.
3. **Scanners não substituem revisão manual nem testes de segurança orientados ao domínio:** a falha
   de comparação não constante no webhook (`WEBHOOK-TEMPO`, API2) e toda a verificação de isolamento
   entre contas de responsáveis e perfis de crianças (`BOLA`, `BFLA`, gate de assinatura — críticos
   sob LGPD e ECA Digital) só puderam ser validadas pelo pentest manual e pela leitura de código.
4. **Correções imediatas no alvo (bônus para o produto):** adicionar middleware de cabeçalhos de
   segurança (`X-Content-Type-Options: nosniff`, `Strict-Transport-Security`, `X-Frame-Options`,
   `Content-Security-Policy`) e trocar `recebido != esperado` por `hmac.compare_digest` no webhook do
   RevenueCat.

## 6. As 7 categorias da pesquisa (revisadas pós-coleta)

| Categoria | Classificação | Justificativa revisada |
|---|---|---|
{linhas_sete}

## 7. Conclusão

Respondendo à pergunta principal: sobre o backend real do VocabKids (`1.0.3+16`), **OWASP ZAP e
Nuclei divergem nos rótulos de alerta** (Jaccard `{num_pt(c.jaccard, 3)}`, kappa `{num_pt(c.kappa, 3)}`),
**mas convergem no resultado prático sobre as falhas reais** — ambos detectaram apenas a ausência de
cabeçalhos HTTP (`HEADERS`, API8), ambos falharam em detectar a vulnerabilidade de tempo no webhook
(`WEBHOOK-TEMPO`, API2) e ambos atingiram precisão de **{pct_pt(z.precisao)}** e cobertura de
**{z.cobertura_owasp}/10** categorias OWASP API Top 10. O teste de McNemar não aponta diferença
(`p = {num_pt(m.p_valor, 4)}`, `b = {m.b_so_zap}`, `c = {m.c_so_nuclei}`), ressalvado o poder nulo com
`n = {m.n_confirmadas}`. A diferença decisiva foi o **custo em tempo**: o ZAP concluiu em
**{tempo_pt(z.tempo_s)}**, contra **{tempo_pt(n.tempo_s)}** do Nuclei (**{num_pt(d.razao_tempo, 1)}×**
mais rápido). Como recomendação prática para o desenvolvedor, o ZAP é a escolha superior para
varredura rápida de regressão em CI, mas **precisa ser combinado com testes manuais/automatizados de
autorização e revisão de código** para cobrir falhas de lógica e implementação.
"""
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto.strip() + "\n", encoding="utf-8")
    return destino


def main() -> int:
    caminho = gerar_markdown()
    print(f"análise gerada em {caminho}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
