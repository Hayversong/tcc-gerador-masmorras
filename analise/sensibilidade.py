"""Análise do piloto de sensibilidade (experimentos/sensibilidade.py).

Para cada configuração e métrica: mediana, quartis e IC 95% da mediana por
bootstrap; e, contra a configuração de referência do mesmo algoritmo, o r
rank-biserial com IC 95%. Também compara o BSP de referência com o Digger
calibrado (cobertura semelhante). Piloto exploratório: sem correção para
testes múltiplos e sem valores-p.

As configurações de um mesmo algoritmo usam as mesmas sementes, de modo que
as duas amostras comparadas não são independentes. Nessas comparações os
mapas são alinhados pelo índice da semente e o bootstrap reamostra os mesmos
índices nos dois grupos (reamostragem pareada). Um índice em que a métrica é
indefinida em qualquer dos dois grupos sai da comparação, nos dois grupos.
A comparação do Digger calibrado com o BSP de referência usa blocos de
sementes distintos e mantém a reamostragem independente.

Uso:
    python -m analise.sensibilidade [--entrada resultados/revisado/sensibilidade.csv]
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np

from scipy.stats import rankdata

from analise.analisar import REAMOSTRAS, bootstrap, rank_biserial

METRICAS = ("cobertura_piso", "numero_ciclomatico", "fracao_pontes", "proporcao_corredor",
            "celulas_grau_um", "extensao_caixa", "regioes_sala", "cv_piso_setores")


def bootstrap_pareado(a: np.ndarray, b: np.ndarray, rng: np.random.Generator) -> dict:
    """IC 95% (percentil) de r, reamostrando os mesmos índices nos dois grupos.

    a[i] e b[i] devem vir da mesma semente."""
    n = len(a)
    assert len(b) == n
    idx = rng.integers(0, n, size=(REAMOSTRAS, n))
    ra, rb = a[idx], b[idx]
    postos = rankdata(np.concatenate([ra, rb], axis=1), axis=1)
    u = postos[:, :n].sum(axis=1) - n * (n + 1) / 2
    r = 2 * u / (n * n) - 1
    return {"r_ic_inf": float(np.percentile(r, 2.5)), "r_ic_sup": float(np.percentile(r, 97.5))}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--entrada", default="resultados/revisado/sensibilidade.csv")
    a = ap.parse_args()
    entrada = Path(a.entrada)
    dados = defaultdict(lambda: defaultdict(list))
    por_indice = defaultdict(lambda: defaultdict(dict))   # chave -> métrica -> índice -> valor
    ordem = []
    with entrada.open(encoding="utf-8") as f:
        for l in csv.DictReader(f):
            chave = (l["algoritmo"], l["fator"], l["nivel"])
            if chave not in ordem:
                ordem.append(chave)
            for m in METRICAS:
                if l[m] != "":
                    dados[chave][m].append(float(l[m]))
                    por_indice[chave][m][int(l["indice"])] = float(l[m])

    rng = np.random.default_rng(20261124)
    linhas = []
    for chave in ordem:
        alg = chave[0]
        ref = (alg, "referência", "referência")
        for m in METRICAS:
            v = np.array(dados[chave][m])
            meds = [np.median(rng.choice(v, len(v))) for _ in range(2000)]
            linha = {"algoritmo": alg, "fator": chave[1], "nivel": chave[2], "metrica": m, "n": len(v),
                     "mediana": float(np.median(v)), "q1": float(np.percentile(v, 25)), "q3": float(np.percentile(v, 75)),
                     "mediana_ic_inf": float(np.percentile(meds, 2.5)), "mediana_ic_sup": float(np.percentile(meds, 97.5)),
                     "comparado_a": "", "pareado": "", "n_comparacao": "", "r": "", "r_ic_inf": "", "r_ic_sup": ""}
            # cada nível é comparado à referência do próprio algoritmo; o Digger
            # calibrado, ao BSP de referência (cobertura semelhante)
            alvo = None if chave == ref else ref
            if chave[1] == "calibrado":
                alvo = ("bsp", "referência", "referência")
            if alvo and alvo in dados:
                pareado = alvo[0] == alg   # mesmo algoritmo: mesmas sementes
                if pareado:
                    comuns = sorted(set(por_indice[chave][m]) & set(por_indice[alvo][m]))
                    a_ = np.array([por_indice[chave][m][i] for i in comuns])
                    w = np.array([por_indice[alvo][m][i] for i in comuns])
                else:
                    a_, w = v, np.array(dados[alvo][m])
                if np.ptp(np.concatenate([a_, w])) > 0:
                    ic = bootstrap_pareado(a_, w, rng) if pareado else bootstrap(a_, w, rng)
                    linha.update({"comparado_a": "/".join(alvo[:1] + alvo[2:]), "pareado": int(pareado),
                                  "n_comparacao": len(a_), "r": rank_biserial(a_, w),
                                  "r_ic_inf": ic["r_ic_inf"], "r_ic_sup": ic["r_ic_sup"]})
            linhas.append(linha)

    saida = entrada.with_name("sensibilidade_resumo.csv")
    with saida.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        for l in linhas:
            w.writerow({k: (repr(v) if isinstance(v, float) else v) for k, v in l.items()})
    for l in linhas:
        if l["metrica"] in ("cobertura_piso", "numero_ciclomatico", "proporcao_corredor", "celulas_grau_um", "regioes_sala"):
            r = "" if l["r"] == "" else f" r={l['r']:+.2f} [{l['r_ic_inf']:+.2f};{l['r_ic_sup']:+.2f}] vs {l['comparado_a']}"
            print(f"{l['algoritmo']:>6} {l['fator']:>15}={l['nivel']:<10} {l['metrica']:>20}: "
                  f"{l['mediana']:.3f} ({l['q1']:.3f}-{l['q3']:.3f}){r}")
    print("gerado:", saida)


if __name__ == "__main__":
    main()
