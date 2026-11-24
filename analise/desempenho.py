"""Análise do ensaio de desempenho (experimentos/desempenho.py).

1. Agrega as repetições: para cada mapa (grade, algoritmo, índice), o tempo é
   a mediana das sessões. A unidade da comparação é o mapa, e não cada medida.
2. Por grade: mediana, quartis, p95 e máximo dos tempos por mapa; teste de
   Mann-Whitney, r rank-biserial e IC 95% por bootstrap da razão das medianas
   (Digger/BSP).
3. Verificações do protocolo: deriva entre sessões (mediana por sessão) e
   efeito de ordem (tempo quando o algoritmo roda primeiro ou segundo no bloco).

Uso:
    python -m analise.desempenho [--entrada resultados/revisado/desempenho.csv]
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import mannwhitneyu

REAMOSTRAS = 2000


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entrada", default="resultados/revisado/desempenho.csv")
    a = ap.parse_args()
    entrada = Path(a.entrada)

    medidas = defaultdict(list)          # (grade, alg, indice) -> tempos das sessões
    por_sessao = defaultdict(list)       # (grade, alg, sessao) -> tempos
    por_posicao = defaultdict(list)      # (grade, alg, posicao) -> tempos
    celulas = {}
    with entrada.open(encoding="utf-8") as f:
        for l in csv.DictReader(f):
            t = float(l["tempo_ms"])
            medidas[(l["grade"], l["algoritmo"], int(l["indice"]))].append(t)
            por_sessao[(l["grade"], l["algoritmo"], int(l["sessao"]))].append(t)
            por_posicao[(l["grade"], l["algoritmo"], int(l["posicao_no_bloco"]))].append(t)
            celulas[l["grade"]] = int(l["largura"]) * int(l["altura"])

    grades = sorted(celulas, key=celulas.get)
    rng = np.random.default_rng(20261124)
    linhas = []
    for g in grades:
        por_mapa = {alg: np.array([np.median(v) for (gg, aa, _), v in sorted(medidas.items()) if gg == g and aa == alg])
                    for alg in ("bsp", "digger")}
        b, d = por_mapa["bsp"], por_mapa["digger"]
        t = mannwhitneyu(b, d, alternative="two-sided", method="asymptotic", use_continuity=True)
        razoes = [np.median(rng.choice(d, len(d))) / np.median(rng.choice(b, len(b))) for _ in range(REAMOSTRAS)]
        sess = {alg: [float(np.median(v)) for (gg, aa, _), v in sorted(por_sessao.items()) if gg == g and aa == alg]
                for alg in ("bsp", "digger")}
        pos = {(alg, p): float(np.median(por_posicao[(g, alg, p)])) for alg in ("bsp", "digger") for p in (0, 1)}
        linha = {"grade": g, "celulas": celulas[g], "mapas": len(b),
                 "sessoes": len(next(iter(medidas.values())))}
        for alg, v in (("bsp", b), ("digger", d)):
            linha.update({f"{alg}_mediana": float(np.median(v)), f"{alg}_q1": float(np.percentile(v, 25)),
                          f"{alg}_q3": float(np.percentile(v, 75)), f"{alg}_p95": float(np.percentile(v, 95)),
                          f"{alg}_max": float(np.max(v)),
                          f"{alg}_deriva_sessoes": max(sess[alg]) / min(sess[alg]),
                          f"{alg}_ordem_segundo_sobre_primeiro": pos[(alg, 1)] / pos[(alg, 0)]})
        linha.update({"razao_medianas": float(np.median(d) / np.median(b)),
                      "razao_ic_inf": float(np.percentile(razoes, 2.5)), "razao_ic_sup": float(np.percentile(razoes, 97.5)),
                      "p_valor": float(t.pvalue), "rank_biserial": 2 * float(t.statistic) / (len(b) * len(d)) - 1})
        linhas.append(linha)

    # inclinação log-log do tempo mediano em função do número de células (descritiva)
    for alg in ("bsp", "digger"):
        x = np.log([l["celulas"] for l in linhas])
        y = np.log([l[f"{alg}_mediana"] for l in linhas])
        inclinacao = float(np.polyfit(x, y, 1)[0])
        for l in linhas:
            l[f"{alg}_inclinacao_loglog"] = inclinacao

    saida = entrada.with_name("desempenho_resumo.csv")
    with saida.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        for l in linhas:
            w.writerow({k: (repr(v) if isinstance(v, float) else v) for k, v in l.items()})
    for l in linhas:
        print(f"{l['grade']:>8}: BSP {l['bsp_mediana']:.3f} ms (p95 {l['bsp_p95']:.3f}, máx {l['bsp_max']:.3f}) | "
              f"Digger {l['digger_mediana']:.3f} ms (p95 {l['digger_p95']:.3f}, máx {l['digger_max']:.3f}) | "
              f"razão {l['razao_medianas']:.2f} [{l['razao_ic_inf']:.2f}; {l['razao_ic_sup']:.2f}] | r {l['rank_biserial']:.3f} | "
              f"deriva B {l['bsp_deriva_sessoes']:.3f} D {l['digger_deriva_sessoes']:.3f} | "
              f"ordem B {l['bsp_ordem_segundo_sobre_primeiro']:.3f} D {l['digger_ordem_segundo_sobre_primeiro']:.3f}")
    print("inclinação log-log: BSP %.2f, Digger %.2f" % (linhas[0]["bsp_inclinacao_loglog"], linhas[0]["digger_inclinacao_loglog"]))
    print("gerado:", saida)


if __name__ == "__main__":
    main()
