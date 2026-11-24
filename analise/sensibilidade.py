"""Análise do piloto de sensibilidade (experimentos/sensibilidade.py).

Para cada configuração e métrica: mediana, quartis e IC 95% da mediana por
bootstrap; e, contra a configuração de referência do mesmo algoritmo, o r
rank-biserial com IC 95%. Também compara o BSP de referência com o Digger
calibrado (cobertura semelhante). Piloto exploratório: sem correção para
testes múltiplos e sem valores-p.

Uso:
    python -m analise.sensibilidade [--entrada resultados/revisado/sensibilidade.csv]
"""
from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np

from analise.analisar import bootstrap, rank_biserial

METRICAS = ("cobertura_piso", "numero_ciclomatico", "fracao_pontes", "proporcao_corredor",
            "celulas_grau_um", "extensao_caixa", "regioes_sala", "cv_piso_setores")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--entrada", default="resultados/revisado/sensibilidade.csv")
    a = ap.parse_args()
    entrada = Path(a.entrada)
    dados = defaultdict(lambda: defaultdict(list))
    ordem = []
    with entrada.open(encoding="utf-8") as f:
        for l in csv.DictReader(f):
            chave = (l["algoritmo"], l["fator"], l["nivel"])
            if chave not in ordem:
                ordem.append(chave)
            for m in METRICAS:
                if l[m] != "":
                    dados[chave][m].append(float(l[m]))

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
                     "comparado_a": "", "r": "", "r_ic_inf": "", "r_ic_sup": ""}
            # cada nível é comparado à referência do próprio algoritmo; o Digger
            # calibrado, ao BSP de referência (cobertura semelhante)
            alvo = None if chave == ref else ref
            if chave[1] == "calibrado":
                alvo = ("bsp", "referência", "referência")
            if alvo and alvo in dados:
                w = np.array(dados[alvo][m])
                if np.ptp(np.concatenate([v, w])) > 0:
                    ic = bootstrap(v, w, rng)
                    linha.update({"comparado_a": "/".join(alvo[:1] + alvo[2:]), "r": rank_biserial(v, w),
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
