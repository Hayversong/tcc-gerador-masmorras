"""Resumo da latência ponta a ponta na Godot (godot/ferramentas/medir_latencia.gd).

Uso:
    python -m analise.latencia [--entrada resultados/revisado/latencia_godot.csv]
"""
import argparse
import csv
from collections import defaultdict
from pathlib import Path

import numpy as np

PARTES = ("processo_ms", "leitura_ms", "desenho_ms", "total_ms")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--entrada", default="resultados/revisado/latencia_godot.csv")
    a = ap.parse_args()
    entrada = Path(a.entrada)
    dados = defaultdict(lambda: defaultdict(list))
    with entrada.open(encoding="utf-8") as f:
        for l in csv.DictReader(f):
            chave = (l["algoritmo"], int(l["largura"]), int(l["altura"]))
            for p in PARTES:
                dados[chave][p].append(float(l[p]))
    linhas = []
    for (alg, w, h), v in sorted(dados.items(), key=lambda kv: (kv[0][1] * kv[0][2], kv[0][0])):
        linha = {"algoritmo": alg, "grade": f"{w}x{h}", "n": len(v["total_ms"])}
        for p in PARTES:
            x = np.array(v[p])
            linha.update({f"{p}_mediana": float(np.median(x)), f"{p}_p95": float(np.percentile(x, 95)),
                          f"{p}_max": float(np.max(x))})
        linhas.append(linha)
        print(f"{alg:>6} {w}x{h}: total mediana {linha['total_ms_mediana']:.1f} ms (p95 {linha['total_ms_p95']:.1f}, "
              f"máx {linha['total_ms_max']:.1f}) | processo {linha['processo_ms_mediana']:.1f} | "
              f"leitura {linha['leitura_ms_mediana']:.2f} | desenho {linha['desenho_ms_mediana']:.2f}")
    saida = entrada.with_name("latencia_resumo.csv")
    with saida.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader()
        for l in linhas:
            w.writerow({k: (repr(x) if isinstance(x, float) else x) for k, x in l.items()})
    print("gerado:", saida)


if __name__ == "__main__":
    main()
