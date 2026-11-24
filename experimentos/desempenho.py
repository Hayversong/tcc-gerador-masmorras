"""Ensaio de desempenho, separado do experimento estrutural.

Desenho:
- grades com a mesma razão de aspecto (16:9), para variar só a área:
  48x27, 80x45, 112x63, 160x90 e 224x126;
- 100 mapas por algoritmo e grade (os primeiros índices dos mesmos blocos de
  sementes do experimento estrutural);
- 5 sessões independentes, cada uma em um processo novo do Python;
- em cada sessão, a ordem das grades é sorteada e, para cada índice de mapa,
  a ordem dos dois algoritmos também é sorteada (blocos com ordem aleatória);
- cada medida é um lote de 10 gerações da mesma entrada, cronometrado de uma
  vez com time.perf_counter_ns(); registra-se o tempo médio do lote;
- antes de medir, 20 gerações de aquecimento por algoritmo e grade, com
  sementes fora da amostra.
Uma linha de CSV por (sessão, grade, algoritmo, mapa).

Uso:
    python -m experimentos.desempenho                    # 5 sessões
    python -m experimentos.desempenho --sessoes 1 --mapas 10 --saida /tmp/t.csv
"""
import argparse
import csv
import json
import random
import subprocess
import sys
import time
from pathlib import Path

from experimentos.ambiente import descrever_ambiente
from experimentos.executar import BASE_SEMENTES
from masmorras.geradores import ALGORITMOS, gerar

GRADES = ((48, 27), (80, 45), (112, 63), (160, 90), (224, 126))
LOTE = 10
AQUECIMENTO = 20
CAMPOS = ["sessao", "sequencia", "grade", "largura", "altura", "algoritmo", "indice", "semente",
          "posicao_no_bloco", "lote", "tempo_ms"]


def sessao(numero: int, mapas: int, saida: Path) -> None:
    rng = random.Random(1000 + numero)  # só decide a ordem de execução
    grades = list(GRADES)
    rng.shuffle(grades)
    with saida.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS)
        sequencia = 0
        for largura, altura in grades:
            for alg in ALGORITMOS:
                for s in range(AQUECIMENTO):
                    gerar(alg, largura, altura, 10_000_000 + s)
            for indice in range(mapas):
                ordem = list(ALGORITMOS)
                rng.shuffle(ordem)
                for posicao, alg in enumerate(ordem):
                    semente = BASE_SEMENTES[alg] + indice
                    inicio = time.perf_counter_ns()
                    for _ in range(LOTE):
                        gerar(alg, largura, altura, semente)
                    total = time.perf_counter_ns() - inicio
                    w.writerow({"sessao": numero, "sequencia": sequencia, "grade": f"{largura}x{altura}",
                                "largura": largura, "altura": altura, "algoritmo": alg, "indice": indice,
                                "semente": semente, "posicao_no_bloco": posicao, "lote": LOTE,
                                "tempo_ms": total / LOTE / 1e6})
                    sequencia += 1


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sessoes", type=int, default=5)
    ap.add_argument("--mapas", type=int, default=100)
    ap.add_argument("--saida", default="resultados/revisado/desempenho.csv")
    ap.add_argument("--sessao", type=int, help=argparse.SUPPRESS)  # uso interno: roda uma sessão
    a = ap.parse_args()
    saida = Path(a.saida)

    if a.sessao is not None:
        sessao(a.sessao, a.mapas, saida)
        return

    saida.parent.mkdir(parents=True, exist_ok=True)
    with saida.open("w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=CAMPOS).writeheader()
    ambiente = descrever_ambiente(experimento="desempenho", sessoes=a.sessoes, mapas=a.mapas, lote=LOTE,
                                  aquecimento=AQUECIMENTO, grades=[f"{l}x{h}" for l, h in GRADES],
                                  base_sementes=BASE_SEMENTES)
    saida.with_name(saida.stem + "_ambiente.json").write_text(
        json.dumps(ambiente, indent=2, ensure_ascii=False), encoding="utf-8")
    for k in range(a.sessoes):
        t0 = time.perf_counter()
        subprocess.run([sys.executable, "-m", "experimentos.desempenho", "--sessao", str(k),
                        "--mapas", str(a.mapas), "--saida", str(saida)], check=True)
        print(f"sessão {k}: {time.perf_counter() - t0:.1f} s", file=sys.stderr)
    print("resultados em", saida)


if __name__ == "__main__":
    main()
