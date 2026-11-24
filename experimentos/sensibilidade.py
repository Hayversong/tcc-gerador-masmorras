"""Piloto da análise de sensibilidade a parâmetros (grade 80x45).

Um fator por vez, com os demais no valor de referência (Quadros 4 e 5):
- BSP: folha_minima em {6, 8, 12} e política de ligação em {sorteada, proximas};
- Digger: cobertura_alvo em {0,25; 0,35; 0,45} e incremento_sala em {2, 5, 10};
- Digger calibrado: cobertura_alvo igual à cobertura mediana do BSP de
  referência, medida em sementes de calibração separadas das de avaliação.

Sementes:
    calibração: 5.000.000 .. 5.000.099 (só BSP de referência)
    avaliação:  BSP 6.000.000 + i e Digger 7.000.000 + i, i = 0..N-1
A mesma lista de sementes de avaliação é usada em todas as configurações de
um mesmo algoritmo.

Uso:
    python -m experimentos.sensibilidade [--mapas 200]
"""
import argparse
import csv
import json
import sys
from dataclasses import asdict, replace
from pathlib import Path
from statistics import median

from experimentos.ambiente import descrever_ambiente
from masmorras.bsp import ParametrosBSP
from masmorras.digger import ParametrosDigger
from masmorras.geradores import gerar
from masmorras.metricas import calcular

LARGURA, ALTURA = 80, 45
CALIBRACAO = range(5_000_000, 5_000_100)
BASE_AVALIACAO = {"bsp": 6_000_000, "digger": 7_000_000}


def configuracoes(cobertura_calibrada: float) -> list[tuple[str, str, str, object]]:
    """(algoritmo, fator, nível, parâmetros)."""
    b, d = ParametrosBSP(), ParametrosDigger()
    return [
        ("bsp", "referência", "referência", b),
        ("bsp", "folha_minima", "6", replace(b, folha_minima=6)),
        ("bsp", "folha_minima", "12", replace(b, folha_minima=12)),
        ("bsp", "ligacao", "proximas", replace(b, ligacao="proximas")),
        ("digger", "referência", "referência", d),
        ("digger", "cobertura_alvo", "0.25", replace(d, cobertura_alvo=0.25)),
        ("digger", "cobertura_alvo", "0.45", replace(d, cobertura_alvo=0.45)),
        ("digger", "incremento_sala", "2", replace(d, incremento_sala=2)),
        ("digger", "incremento_sala", "10", replace(d, incremento_sala=10)),
        ("digger", "calibrado", f"{cobertura_calibrada:.3f}", replace(d, cobertura_alvo=cobertura_calibrada)),
    ]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mapas", type=int, default=200)
    ap.add_argument("--saida", default="resultados/revisado/sensibilidade.csv")
    a = ap.parse_args()
    saida = Path(a.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)

    cob = [calcular(gerar("bsp", LARGURA, ALTURA, s)[0])["cobertura_piso"] for s in CALIBRACAO]
    calibrada = round(median(cob), 3)
    confs = configuracoes(calibrada)
    ambiente = descrever_ambiente(
        experimento="sensibilidade", grade=f"{LARGURA}x{ALTURA}", mapas=a.mapas,
        sementes_calibracao=[CALIBRACAO.start, CALIBRACAO.stop - 1], base_avaliacao=BASE_AVALIACAO,
        cobertura_calibrada=calibrada,
        configuracoes=[{"algoritmo": al, "fator": f, "nivel": n, "parametros": asdict(p)} for al, f, n, p in confs])
    saida.with_name(saida.stem + "_ambiente.json").write_text(json.dumps(ambiente, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"cobertura calibrada (mediana do BSP em {len(CALIBRACAO)} sementes de calibração): {calibrada}", file=sys.stderr)

    with saida.open("w", newline="", encoding="utf-8") as f:
        w = None
        for alg, fator, nivel, p in confs:
            for i in range(a.mapas):
                semente = BASE_AVALIACAO[alg] + i
                grade, extra = gerar(alg, LARGURA, ALTURA, semente, p)
                linha = {"algoritmo": alg, "fator": fator, "nivel": nivel, "indice": i, "semente": semente,
                         **extra, **calcular(grade)}
                linha = {k: ("" if v is None else v) for k, v in linha.items()}
                if w is None:
                    w = csv.DictWriter(f, fieldnames=list(linha))
                    w.writeheader()
                w.writerow(linha)
            print(f"{alg} {fator}={nivel}: {a.mapas} mapas", file=sys.stderr)
    print("resultados em", saida)


if __name__ == "__main__":
    main()
