"""Cruza os achados das ferramentas com a referência manual e calcula as métricas do GQM.

Entrada: `referencia_manual.json`, `achados_zap.json`, `achados_nuclei.json` (todos em `lab05/data/`).
Saída: `lab05/data/resultados.csv` (formato longo), `lab05/data/resumo.json` e `lab05/data/triagem.csv`
(cada achado de ferramenta com o veredito VP/FP e o item da referência que casou — revisável à mão).

Métricas:
- precisão por ferramenta = VP / (VP + FP), sobre achados distintos (categoria + nome).
- cobertura = categorias do OWASP API Top 10 com ao menos um VP.
- Jaccard e kappa de Cohen entre os conjuntos de achados das duas ferramentas.
- McNemar sobre a detecção pareada das falhas confirmadas, com tamanho do efeito (razão de chances).

A triagem (casar achado de ferramenta com falha confirmada) é por categoria do OWASP, a mesma chave
que liga a referência às ferramentas. Fica gravada para o grupo revisar; nenhum veredito é digitado à mão.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from scipy import stats

from lab05.coleta.comum import DATA, OWASP_API, ler_json

REF = DATA / "referencia_manual.json"
ZAP = DATA / "achados_zap.json"
NUCLEI = DATA / "achados_nuclei.json"
RESULTADOS = DATA / "resultados.csv"
RESUMO = DATA / "resumo.json"
TRIAGEM = DATA / "triagem.csv"


@dataclass
class Ferramenta:
    nome: str
    achados: list[dict]       # achados distintos (categoria, nome)
    vp: int
    fp: int
    categorias_vp: set[str]
    detecta: set[str]         # ids de falhas confirmadas que a ferramenta pegou

    @property
    def precisao(self) -> float | None:
        total = self.vp + self.fp
        return self.vp / total if total else None

    @property
    def cobertura(self) -> int:
        return len(self.categorias_vp)


def _distintos(achados: list[dict]) -> list[dict]:
    """Colapsa achados repetidos pela chave (categoria, nome): um alerta em 5 rotas conta uma vez."""
    vistos, saida = set(), []
    for a in achados:
        chave = (a["categoria_owasp"], a["nome"])
        if chave not in vistos:
            vistos.add(chave)
            saida.append(a)
    return saida


def _casa(achado: dict, confirmada: dict) -> bool:
    """Um achado de ferramenta casa com uma falha confirmada se tem a mesma categoria OWASP e o
    nome contém uma das palavras-chave da falha. O casamento por palavra evita que todo alerta de
    API8 (balde largo) vire VP só pela categoria."""
    if achado["categoria_owasp"] != confirmada["categoria_owasp"]:
        return False
    nome = achado["nome"].lower()
    return any(p.lower() in nome for p in confirmada.get("palavras_chave", []))


def triar(achados: list[dict], confirmadas: list[dict]) -> Ferramenta:
    """VP se o achado casa (categoria + palavra-chave) com alguma falha confirmada; senão FP."""
    distintos = _distintos(achados)
    vp = [a for a in distintos if any(_casa(a, c) for c in confirmadas)]
    fp = [a for a in distintos if not any(_casa(a, c) for c in confirmadas)]
    detecta = {c["id"] for c in confirmadas if any(_casa(a, c) for a in distintos)}
    nome = achados[0]["ferramenta"] if achados else "?"
    return Ferramenta(nome, distintos, len(vp), len(fp),
                      {a["categoria_owasp"] for a in vp}, detecta)


def jaccard(a: list[dict], b: list[dict]) -> float | None:
    sa = {(x["categoria_owasp"], x["nome"]) for x in a}
    sb = {(x["categoria_owasp"], x["nome"]) for x in b}
    uniao = sa | sb
    return len(sa & sb) / len(uniao) if uniao else None


def kappa_cohen(a: list[dict], b: list[dict], universo_extra: set) -> float | None:
    """Concordância além do acaso entre as duas ferramentas sobre o catálogo de achados candidatos.

    Universo = união das chaves (categoria, nome) das duas + itens extra (falhas confirmadas), para
    existir a célula 'nenhuma das duas pegou'. Cada item: ferramenta A sim/não, ferramenta B sim/não.
    """
    sa = {(x["categoria_owasp"], x["nome"]) for x in a}
    sb = {(x["categoria_owasp"], x["nome"]) for x in b}
    universo = sa | sb | universo_extra
    if not universo:
        return None
    n = len(universo)
    s11 = len({i for i in universo if i in sa and i in sb})
    s00 = len({i for i in universo if i not in sa and i not in sb})
    po = (s11 + s00) / n
    pa = len(sa) / n
    pb = len(sb) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe != 1 else None


def mcnemar(confirmadas: list[dict], zap: Ferramenta, nuc: Ferramenta) -> dict:
    """Teste de McNemar sobre a detecção pareada das falhas confirmadas.

    b = só o ZAP pegou, c = só o Nuclei pegou. Com b+c pequeno, usa o binomial exato (two-sided).
    Tamanho do efeito: razão de chances dos discordantes (b/c).
    """
    b = sum(1 for cf in confirmadas if cf["id"] in zap.detecta and cf["id"] not in nuc.detecta)
    c = sum(1 for cf in confirmadas if cf["id"] in nuc.detecta and cf["id"] not in zap.detecta)
    n = b + c
    if n == 0:
        p = 1.0
    else:
        p = float(stats.binomtest(b, n, 0.5, alternative="two-sided").pvalue)
    razao = (b / c) if c else (float("inf") if b else None)
    return {"b_so_zap": b, "c_so_nuclei": c, "discordantes": n, "p_valor": p, "razao_de_chances": razao}


def calcular() -> dict:
    confirmadas = [i for i in ler_json(REF) if i["confirmada"]]
    zap_raw = ler_json(ZAP) if ZAP.exists() else []
    nuc_raw = ler_json(NUCLEI) if NUCLEI.exists() else []
    zap = triar(zap_raw, confirmadas)
    nuc = triar(nuc_raw, confirmadas)
    ids_confirmadas = {c["id"] for c in confirmadas}
    return {
        "confirmadas": confirmadas,
        "zap": zap,
        "nuclei": nuc,
        "tempo": {"zap": _tempo("zap"), "nuclei": _tempo("nuclei")},
        "jaccard": jaccard(zap.achados, nuc.achados),
        "kappa": kappa_cohen(zap.achados, nuc.achados,
                             {(c["categoria_owasp"], c["id"]) for c in confirmadas}),
        "mcnemar": mcnemar(confirmadas, zap, nuc),
        "ids_confirmadas": sorted(ids_confirmadas),
    }


def _tempo(ferramenta: str) -> float | None:
    caminho = DATA / ferramenta / "tempo.json"
    return ler_json(caminho).get("segundos") if caminho.exists() else None


def _linhas_longas(r: dict) -> list[dict]:
    linhas = []
    for f in (r["zap"], r["nuclei"]):
        linhas += [
            {"metrica": "achados_distintos", "escopo": f.nome, "valor": len(f.achados)},
            {"metrica": "verdadeiros_positivos", "escopo": f.nome, "valor": f.vp},
            {"metrica": "falsos_positivos", "escopo": f.nome, "valor": f.fp},
            {"metrica": "precisao", "escopo": f.nome, "valor": f.precisao},
            {"metrica": "cobertura_owasp", "escopo": f.nome, "valor": f.cobertura},
            {"metrica": "falhas_confirmadas_detectadas", "escopo": f.nome, "valor": len(f.detecta)},
            {"metrica": "tempo_segundos", "escopo": f.nome, "valor": r["tempo"][f.nome]},
        ]
    m = r["mcnemar"]
    linhas += [
        {"metrica": "jaccard", "escopo": "zap_vs_nuclei", "valor": r["jaccard"]},
        {"metrica": "kappa_cohen", "escopo": "zap_vs_nuclei", "valor": r["kappa"]},
        {"metrica": "mcnemar_b_so_zap", "escopo": "zap_vs_nuclei", "valor": m["b_so_zap"]},
        {"metrica": "mcnemar_c_so_nuclei", "escopo": "zap_vs_nuclei", "valor": m["c_so_nuclei"]},
        {"metrica": "mcnemar_p_valor", "escopo": "zap_vs_nuclei", "valor": m["p_valor"]},
        {"metrica": "mcnemar_razao_de_chances", "escopo": "zap_vs_nuclei", "valor": m["razao_de_chances"]},
        {"metrica": "total_falhas_confirmadas", "escopo": "referencia", "valor": len(r["confirmadas"])},
    ]
    return linhas


def _triagem(r: dict) -> list[dict]:
    linhas = []
    for f in (r["zap"], r["nuclei"]):
        for a in f.achados:
            casou = next((c["id"] for c in r["confirmadas"] if _casa(a, c)), "")
            linhas.append({
                "ferramenta": f.nome, "categoria_owasp": a["categoria_owasp"], "nome": a["nome"],
                "severidade": a["severidade"], "veredito": "VP" if casou else "FP",
                "falha_confirmada": casou,
            })
    return linhas


def _gravar_csv(caminho: Path, linhas: list[dict]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with caminho.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(linhas[0].keys()))
        w.writeheader()
        w.writerows(linhas)


def main() -> int:
    from lab05.coleta.comum import gravar_json
    faltando = [p.name for p in (REF, ZAP, NUCLEI) if not p.exists()]
    if faltando:
        print(f"faltam coletas: {', '.join(faltando)} (rode a referência manual, o ZAP e o Nuclei antes)")
        return 1
    r = calcular()
    _gravar_csv(RESULTADOS, _linhas_longas(r))
    _gravar_csv(TRIAGEM, _triagem(r))
    zap, nuc, m = r["zap"], r["nuclei"], r["mcnemar"]
    resumo = {
        "falhas_confirmadas": len(r["confirmadas"]),
        "zap": {"achados": len(zap.achados), "vp": zap.vp, "fp": zap.fp, "precisao": zap.precisao,
                "cobertura": zap.cobertura, "detectou": sorted(zap.detecta), "tempo_s": r["tempo"]["zap"]},
        "nuclei": {"achados": len(nuc.achados), "vp": nuc.vp, "fp": nuc.fp, "precisao": nuc.precisao,
                   "cobertura": nuc.cobertura, "detectou": sorted(nuc.detecta), "tempo_s": r["tempo"]["nuclei"]},
        "jaccard": r["jaccard"], "kappa_cohen": r["kappa"], "mcnemar": m,
        "categorias_owasp": OWASP_API,
    }
    gravar_json(RESUMO, resumo)
    print(f"-> {RESULTADOS}\n-> {TRIAGEM}\n-> {RESUMO}")
    print(f"ZAP: {zap.vp} VP / {zap.fp} FP, precisão {zap.precisao}, cobertura {zap.cobertura}")
    print(f"Nuclei: {nuc.vp} VP / {nuc.fp} FP, precisão {nuc.precisao}, cobertura {nuc.cobertura}")
    print(f"Jaccard {r['jaccard']}, kappa {r['kappa']}, McNemar p={m['p_valor']:.4f} (b={m['b_so_zap']}, c={m['c_so_nuclei']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
