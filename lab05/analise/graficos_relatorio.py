"""Gera as figuras estáticas (PNG, 300 dpi) para o relatório do Lab05.

Lê exclusivamente os dados versionados em `lab05/data/` via `lab05.analise.analise.carregar`, sem
recalcular a coleta nem o motor de métricas.

`python -m lab05.analise.graficos_relatorio` grava as figuras em `lab05/relatorio/figuras/`.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap
from scipy import stats

from lab05.analise import analise
from lab05.analise.analise import ALFA, Diagnostico, num_pt, pct_pt
from lab05.coleta.comum import DATA, LAB

FIGURAS_DIR = LAB / "relatorio" / "figuras"

COR_ZAP = "#2563eb"
COR_NUCLEI = "#dc2626"
COR_VP = "#16a34a"
COR_FP = "#dc2626"
COR_TEXTO = "#172033"
COR_GRADE = "#cbd5e1"


def _configurar_estilo() -> None:
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.edgecolor": "#94a3b8",
        "axes.linewidth": 0.8,
        "axes.labelcolor": COR_TEXTO,
        "xtick.color": COR_TEXTO,
        "ytick.color": COR_TEXTO,
        "text.color": COR_TEXTO,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
    })


def _fig1_achados(d: Diagnostico, out: Path) -> Path:
    z, n = d.zap, d.nuclei
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.3))

    # Painel esquerdo: VP vs FP distintos
    x = np.arange(2)
    larg = 0.34
    b1 = ax1.bar(x - larg / 2, [z.vp, n.vp], larg, label="Verdadeiro positivo (VP)", color=COR_VP, edgecolor="white")
    b2 = ax1.bar(x + larg / 2, [z.fp, n.fp], larg, label="Falso positivo (FP)", color=COR_FP, edgecolor="white")
    for barra in list(b1) + list(b2):
        h = barra.get_height()
        ax1.annotate(f"{int(h)}", (barra.get_x() + barra.get_width() / 2, h),
                     ha="center", va="bottom", xytext=(0, 3), textcoords="offset points", fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels([
        f"OWASP ZAP\n({z.achados_distintos} distintos / {z.ocorrencias_brutas} brutos)",
        f"Nuclei\n({n.achados_distintos} distintos / {n.ocorrencias_brutas} brutos)",
    ])
    ax1.set_ylabel("Achados distintos (categoria + nome)")
    ax1.set_ylim(0, max(z.fp, n.fp) + 1.8)
    ax1.yaxis.grid(True, linestyle="--", alpha=0.5, color=COR_GRADE)
    ax1.set_axisbelow(True)
    ax1.set_title("Achados distintos: VP vs. FP")
    ax1.legend(frameon=False, loc="upper right")

    # Painel direito: por categoria OWASP ativa
    cats = [
        c for c in d.categorias
        if c.confirmadas_manuais > 0 or (c.zap_vp + c.zap_fp + c.nuclei_vp + c.nuclei_fp) > 0
    ]
    xc = np.arange(len(cats))
    z_vals = [c.zap_vp + c.zap_fp for c in cats]
    n_vals = [c.nuclei_vp + c.nuclei_fp for c in cats]
    m_vals = [c.confirmadas_manuais for c in cats]

    bz = ax2.bar(xc - larg / 2, z_vals, larg, label="OWASP ZAP", color=COR_ZAP, edgecolor="white")
    bn = ax2.bar(xc + larg / 2, n_vals, larg, label="Nuclei", color=COR_NUCLEI, edgecolor="white")
    ax2.scatter(xc, m_vals, color="#111827", marker="D", s=65, zorder=5, label="Confirmadas (manual)")
    for barra in list(bz) + list(bn):
        h = barra.get_height()
        if h > 0:
            ax2.annotate(f"{int(h)}", (barra.get_x() + barra.get_width() / 2, h),
                         ha="center", va="bottom", xytext=(0, 3), textcoords="offset points", fontweight="bold")
    ax2.set_xticks(xc)
    ax2.set_xticklabels([c.codigo for c in cats])
    ax2.set_xlabel("Categoria OWASP API Security Top 10")
    ax2.set_ylabel("Achados distintos / falhas confirmadas")
    ax2.set_ylim(0, max(z_vals + n_vals) + 1.8)
    ax2.yaxis.grid(True, linestyle="--", alpha=0.5, color=COR_GRADE)
    ax2.set_axisbelow(True)
    ax2.set_title("Distribuição por categoria OWASP")
    ax2.legend(frameon=False, loc="upper right")

    for ax in (ax1, ax2):
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.tight_layout(w_pad=2.5)
    destino = out / "fig1_achados_vp_fp.png"
    fig.savefig(destino)
    plt.close(fig)
    return destino


def _fig2_precisao_cobertura(d: Diagnostico, out: Path) -> Path:
    z, n, m = d.zap, d.nuclei, d.mcnemar
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.6), gridspec_kw={"width_ratios": [1.0, 1.35]})

    # Painel esquerdo: Precisão e Recall
    x = np.arange(2)
    larg = 0.34
    bz = ax1.bar(x - larg / 2, [100 * z.precisao, 100 * z.recall], larg, label="OWASP ZAP", color=COR_ZAP)
    bn = ax1.bar(x + larg / 2, [100 * n.precisao, 100 * n.recall], larg, label="Nuclei", color=COR_NUCLEI)
    rot_z = [f"{pct_pt(z.precisao)}\n({z.vp}/{z.achados_distintos})", f"{pct_pt(z.recall)}\n({z.falhas_detectadas}/{m.n_confirmadas})"]
    rot_n = [f"{pct_pt(n.precisao)}\n({n.vp}/{n.achados_distintos})", f"{pct_pt(n.recall)}\n({n.falhas_detectadas}/{m.n_confirmadas})"]
    for barra, rot in zip(bz, rot_z):
        ax1.annotate(rot, (barra.get_x() + barra.get_width() / 2, barra.get_height()),
                     ha="center", va="bottom", xytext=(0, 4), textcoords="offset points", fontsize=8.8, fontweight="bold")
    for barra, rot in zip(bn, rot_n):
        ax1.annotate(rot, (barra.get_x() + barra.get_width() / 2, barra.get_height()),
                     ha="center", va="bottom", xytext=(0, 4), textcoords="offset points", fontsize=8.8, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["Precisão\n(VP / total)", "Detecção (recall)\n(sobre confirmadas)"])
    ax1.set_ylabel("Percentual (%)")
    ax1.set_ylim(0, 75)
    ax1.yaxis.grid(True, linestyle="--", alpha=0.5, color=COR_GRADE)
    ax1.set_axisbelow(True)
    ax1.set_title("Precisão e detecção das confirmadas")
    ax1.legend(frameon=False, loc="upper left")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    # Painel direito: Mapa OWASP API Top 10
    cats = list(d.categorias)
    mat = np.zeros((len(cats), 4), dtype=int)
    textos = []
    for i, c in enumerate(cats):
        mat[i, 0] = 1 if c.provas_manuais > 0 else 0
        mat[i, 1] = 2 if c.confirmadas_manuais > 0 else 0
        mat[i, 2] = 2 if c.zap_vp > 0 else 0
        mat[i, 3] = 2 if c.nuclei_vp > 0 else 0
        textos.append([
            str(c.provas_manuais),
            str(c.confirmadas_manuais),
            f"{c.zap_vp} VP" if c.zap_vp else "0",
            f"{c.nuclei_vp} VP" if c.nuclei_vp else "0",
        ])

    cmap = ListedColormap(["#f1f5f9", "#bfdbfe", "#2563eb"])
    ax2.imshow(mat, cmap=cmap, aspect="auto", vmin=0, vmax=2)
    ax2.set_xticks(range(4))
    ax2.set_xticklabels(["Manual\n(provas)", "Manual\n(falha)", "ZAP\n(VP)", "Nuclei\n(VP)"], fontsize=9)
    ax2.set_yticks(range(len(cats)))
    ax2.set_yticklabels([f"{c.codigo} — {c.nome[:25]}{'…' if len(c.nome) > 25 else ''}" for c in cats], fontsize=8.5)
    for i in range(len(cats)):
        for j in range(4):
            cor_txt = "white" if mat[i, j] == 2 else COR_TEXTO
            ax2.text(j, i, textos[i][j], ha="center", va="center", color=cor_txt,
                     fontweight="bold" if mat[i, j] > 0 else "normal", fontsize=8.8)
    ax2.set_xticks(np.arange(-0.5, 4, 1), minor=True)
    ax2.set_yticks(np.arange(-0.5, len(cats), 1), minor=True)
    ax2.grid(which="minor", color="white", linewidth=1.6)
    ax2.tick_params(which="minor", bottom=False, left=False)
    ax2.set_title("Cobertura no OWASP API Top 10 (2023)")

    fig.tight_layout(w_pad=2.2)
    destino = out / "fig2_precisao_cobertura.png"
    fig.savefig(destino)
    plt.close(fig)
    return destino


def _fig3_concordancia(d: Diagnostico, out: Path) -> Path:
    c, m = d.concordancia, d.mcnemar
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2), gridspec_kw={"width_ratios": [1.25, 1.0]})

    nomes = [
        "Jaccard\n(categoria + nome)",
        "Kappa de Cohen\n(categoria + nome)",
        "Concordância nas\nfalhas confirmadas",
    ]
    vals = [c.jaccard, c.kappa, m.concordancia_confirmadas]
    cores = ["#64748b", COR_FP if c.kappa < 0 else COR_ZAP, COR_VP]
    barras = ax1.bar(nomes, vals, width=0.52, color=cores, edgecolor="white")
    ax1.axhline(0, color="#334155", linewidth=1.1)
    for barra, val in zip(barras, vals):
        desloc = -14 if val < 0 else 5
        va = "top" if val < 0 else "bottom"
        rot = num_pt(val, 3) if abs(val) != 1.0 else f"{num_pt(val, 2)} (100%)"
        ax1.annotate(rot, (barra.get_x() + barra.get_width() / 2, val),
                     ha="center", va=va, xytext=(0, desloc), textcoords="offset points", fontweight="bold")
    ax1.set_ylim(-0.85, 1.25)
    ax1.set_ylabel("Valor do índice")
    ax1.yaxis.grid(True, linestyle="--", alpha=0.5, color=COR_GRADE)
    ax1.set_axisbelow(True)
    ax1.set_title("Rótulos de alerta vs. falhas confirmadas")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    mat = np.array([[c.s11, c.s10], [c.s01, c.s00]])
    rotulos = [
        [f"s11 = {c.s11}\n(ambas)", f"s10 = {c.s10}\n(só ZAP)"],
        [f"s01 = {c.s01}\n(só Nuclei)", f"s00 = {c.s00}\n(nenhuma)"],
    ]
    ax2.imshow(mat, cmap="Blues", vmin=0, vmax=max(mat.max(), 1) + 2)
    ax2.set_xticks([0, 1])
    ax2.set_xticklabels(["Nuclei: sim", "Nuclei: não"])
    ax2.set_yticks([0, 1])
    ax2.set_yticklabels(["ZAP: sim", "ZAP: não"])
    for i in range(2):
        for j in range(2):
            cor_txt = "white" if mat[i, j] >= 5 else COR_TEXTO
            ax2.text(j, i, rotulos[i][j], ha="center", va="center", color=cor_txt, fontweight="bold", fontsize=9.8)
    ax2.set_xticks([-0.5, 0.5, 1.5], minor=True)
    ax2.set_yticks([-0.5, 0.5, 1.5], minor=True)
    ax2.grid(which="minor", color="white", linewidth=2)
    ax2.tick_params(which="minor", bottom=False, left=False)
    ax2.set_title(f"Contingência do kappa (universo n = {c.n})")

    fig.tight_layout(w_pad=2.4)
    destino = out / "fig3_concordancia.png"
    fig.savefig(destino)
    plt.close(fig)
    return destino


def _fig4_tempo(d: Diagnostico, out: Path) -> Path:
    z, n = d.zap, d.nuclei
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.0))
    nomes = [z.rotulo, n.rotulo]
    tempos = [z.tempo_s, n.tempo_s]
    cores = [COR_ZAP, COR_NUCLEI]
    rotulos = [
        f"{num_pt(z.tempo_s, 2)} s",
        f"{int(n.tempo_s // 60)} min {int(round(n.tempo_s % 60)):02d} s\n({num_pt(n.tempo_s, 0)} s)",
    ]

    for ax, escala, titulo in [
        (ax1, "linear", "Escala linear (proporção real)"),
        (ax2, "log", "Escala logarítmica (leitura dos dois tempos)"),
    ]:
        barras = ax.bar(nomes, tempos, width=0.48, color=cores, edgecolor="white")
        ax.set_yscale(escala)
        if escala == "linear":
            ax.set_ylim(0, n.tempo_s * 1.24)
            ax.set_ylabel("Tempo de varredura (segundos)")
        else:
            ax.set_ylim(1, 15000)
            ax.set_ylabel("Tempo (segundos, escala log)")
        for barra, rot in zip(barras, rotulos):
            ax.annotate(rot, (barra.get_x() + barra.get_width() / 2, barra.get_height()),
                        ha="center", va="bottom", xytext=(0, 4), textcoords="offset points",
                        fontweight="bold", fontsize=9.2)
        ax.yaxis.grid(True, linestyle="--", alpha=0.5, color=COR_GRADE)
        ax.set_axisbelow(True)
        ax.set_title(titulo)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    fig.suptitle(f"Custo de execução: Nuclei foi {num_pt(d.razao_tempo, 1)}× mais lento que o OWASP ZAP",
                 fontweight="bold", y=1.02)
    fig.tight_layout(w_pad=2.4)
    destino = out / "fig4_tempo_varredura.png"
    fig.savefig(destino)
    plt.close(fig)
    return destino


def _fig5_mcnemar_poder(d: Diagnostico, out: Path) -> Path:
    m = d.mcnemar
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.8, 4.2), gridspec_kw={"width_ratios": [1.0, 1.3]})

    mat = np.array([[m.a_ambas, m.b_so_zap], [m.c_so_nuclei, m.d_nenhuma]])
    rotulos = [
        [f"a = {m.a_ambas}\n(HEADERS)", f"b = {m.b_so_zap}\n(só ZAP)"],
        [f"c = {m.c_so_nuclei}\n(só Nuclei)", f"d = {m.d_nenhuma}\n(WEBHOOK-TEMPO)"],
    ]
    ax1.imshow(mat, cmap="Blues", vmin=0, vmax=2.2)
    ax1.set_xticks([0, 1])
    ax1.set_xticklabels(["Nuclei: sim", "Nuclei: não"])
    ax1.set_yticks([0, 1])
    ax1.set_yticklabels(["ZAP: sim", "ZAP: não"])
    for i in range(2):
        for j in range(2):
            ax1.text(j, i, rotulos[i][j], ha="center", va="center", color=COR_TEXTO, fontweight="bold", fontsize=9.5)
    ax1.set_xticks([-0.5, 0.5, 1.5], minor=True)
    ax1.set_yticks([-0.5, 0.5, 1.5], minor=True)
    ax1.grid(which="minor", color="white", linewidth=2)
    ax1.tick_params(which="minor", bottom=False, left=False)
    ax1.set_title(f"Matriz pareada (n = {m.n_confirmadas}; p = {num_pt(m.p_valor, 4)})")

    ks = np.arange(1, 11)
    p_mins = [float(stats.binomtest(int(k), int(k), 0.5, alternative="two-sided").pvalue) for k in ks]
    ax2.plot(ks, p_mins, color=COR_ZAP, marker="o", linewidth=2.2, markersize=6,
             label="Menor p-valor possível (unanimidade)")
    ax2.scatter([m.n_confirmadas], [m.menor_p_possivel], color=COR_FP, marker="*", s=190, zorder=6,
                label=f"Nosso n = {m.n_confirmadas} (p ≥ {num_pt(m.menor_p_possivel, 2)})")
    ax2.annotate(f"n = {m.n_confirmadas} → p ≥ {num_pt(m.menor_p_possivel, 2)}",
                 (m.n_confirmadas, m.menor_p_possivel), xytext=(12, 10), textcoords="offset points",
                 fontweight="bold", color=COR_FP)
    ax2.axhline(ALFA, color=COR_FP, linestyle="--", linewidth=1.4)
    ax2.text(9.9, ALFA + 0.03, f"α = 0,05 (exige b + c ≥ {m.min_discordantes_alfa})",
             ha="right", va="bottom", color=COR_FP, fontsize=9, fontweight="bold")
    ax2.set_xticks(ks)
    ax2.set_ylim(0, 1.08)
    ax2.set_xlabel("Pares discordantes (b + c)")
    ax2.set_ylabel("Menor p-valor bicaudal possível")
    ax2.yaxis.grid(True, linestyle="--", alpha=0.5, color=COR_GRADE)
    ax2.set_axisbelow(True)
    ax2.set_title("Limite de poder do teste de McNemar exato")
    ax2.legend(frameon=False, loc="upper right", fontsize=8.8)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.tight_layout(w_pad=2.4)
    destino = out / "fig5_mcnemar_poder.png"
    fig.savefig(destino)
    plt.close(fig)
    return destino


def gerar_todas(destino_dir: Path = FIGURAS_DIR, data_dir: Path = DATA) -> list[Path]:
    """Gera todas as figuras PNG do relatório a partir dos dados versionados."""
    _configurar_estilo()
    destino_dir.mkdir(parents=True, exist_ok=True)
    d = analise.carregar(data_dir)
    return [
        _fig1_achados(d, destino_dir),
        _fig2_precisao_cobertura(d, destino_dir),
        _fig3_concordancia(d, destino_dir),
        _fig4_tempo(d, destino_dir),
        _fig5_mcnemar_poder(d, destino_dir),
    ]


def main() -> int:
    caminhos = gerar_todas()
    for p in caminhos:
        print(f"figura -> {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
