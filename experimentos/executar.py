"""Experimento estrutural: gera os mapas e grava uma linha de CSV por mapa.

Desenho: algoritmos {bsp, digger} x grades {40x30, 80x45, 160x90} x 1.000
mapas por combinação, com os parâmetros padrão (Quadros 4 e 5 do TCC).

Sementes: cada algoritmo usa um bloco próprio de sementes (fluxos
independentes), para que as duas amostras sejam tratadas como independentes:
    BSP:    0 .. N-1
    Digger: 1.000.000 .. 1.000.000 + N-1
A coluna `indice` (0..N-1) identifica a posição do mapa na amostra.

O tempo registrado aqui (tempo_ms) é auxiliar; a comparação de desempenho
usa o ensaio próprio de experimentos/desempenho.py.

Exemplos:
    python -m experimentos.executar
    python -m experimentos.executar --sementes 20 --saida /tmp/teste/metricas.csv
"""
import argparse
import csv
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

from experimentos.ambiente import descrever_ambiente
from masmorras.geradores import ALGORITMOS, gerar, parametros_padrao
from masmorras.metricas import calcular

GRADES_PADRAO = ((40, 30), (80, 45), (160, 90))
BASE_SEMENTES = {"bsp": 0, "digger": 1_000_000}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sementes", type=int, default=1000, help="mapas por algoritmo e grade (padrão 1000)")
    ap.add_argument("--saida", default="resultados/revisado/metricas.csv")
    a = ap.parse_args()

    saida = Path(a.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    ambiente = descrever_ambiente(
        experimento="estrutural",
        mapas_por_combinacao=a.sementes,
        grades=[f"{l}x{h}" for l, h in GRADES_PADRAO],
        base_sementes=BASE_SEMENTES,
        parametros={alg: asdict(parametros_padrao(alg)) for alg in ALGORITMOS},
    )
    saida.with_name(saida.stem + "_ambiente.json").write_text(
        json.dumps(ambiente, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(ambiente, ensure_ascii=False), file=sys.stderr)

    with saida.open("w", newline="", encoding="utf-8") as f:
        escritor = None
        for largura, altura in GRADES_PADRAO:
            for algoritmo in ALGORITMOS:
                t0 = time.perf_counter()
                for indice in range(a.sementes):
                    semente = BASE_SEMENTES[algoritmo] + indice
                    inicio = time.perf_counter_ns()
                    grade, extra = gerar(algoritmo, largura, altura, semente)
                    tempo_ns = time.perf_counter_ns() - inicio
                    linha = {
                        "algoritmo": algoritmo, "largura": largura, "altura": altura,
                        "indice": indice, "semente": semente, "tempo_ms": tempo_ns / 1e6,
                        **extra, **calcular(grade),
                    }
                    linha = {k: ("" if v is None else v) for k, v in linha.items()}
                    if escritor is None:
                        escritor = csv.DictWriter(f, fieldnames=list(linha))
                        escritor.writeheader()
                    escritor.writerow(linha)
                print(f"{algoritmo:>6} {largura}x{altura}: {a.sementes} mapas em "
                      f"{time.perf_counter() - t0:.1f} s", file=sys.stderr)
    print("resultados em", saida)


if __name__ == "__main__":
    main()
