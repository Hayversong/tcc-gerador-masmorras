"""Análise estatística do experimento estrutural.

Para cada grade e cada métrica, compara as duas amostras independentes
(BSP e Digger, com blocos de sementes distintos):
  - descrição: n, média, desvio-padrão populacional (descreve os mapas
    observados), mediana, quartis, p95, mínimo e máximo;
  - teste de Mann-Whitney U bilateral (SciPy, aproximação normal com correção
    de continuidade). H0: a distribuição da métrica é a mesma nos dois
    algoritmos, conforme a documentação da SciPy. Não é um teste exclusivo de
    medianas: diferenças de forma e de dispersão também podem levar à rejeição;
  - tamanho de efeito: correlação rank-biserial r = 2U/(n1 n2) - 1, com U do
    BSP (r > 0: valores maiores no BSP). Interpretação, separada da hipótese
    do teste: r = P(X > Y) - P(X < Y), em que X é o valor de um mapa BSP e Y o
    de um mapa Digger sorteados ao acaso;
  - intervalos de confiança de 95% por reamostragem (bootstrap percentil,
    reamostrando cada algoritmo separadamente) para r e para a diferença das
    medianas (BSP - Digger);
  - correção de Holm por família: em cada grade, as métricas primárias formam
    uma família e as exploratórias, outra.
Métricas de verificação (garantias por construção) e métricas sem variação
nos dois grupos são descritas, mas sem inferência.

Também grava estabilidade.csv: mediana e quartis das métricas primárias com
amostras crescentes (primeiros n mapas de cada combinação).

Uso:
    python -m analise.analisar [--entrada resultados/revisado/metricas.csv]
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.stats import mannwhitneyu, rankdata

# (coluna, dimensão, papel)
METRICAS = (
    ("componentes_piso", "conectividade", "verificacao"),
    ("totalmente_conectado", "conectividade", "verificacao"),
    ("fracao_salas_alcancaveis", "conectividade", "verificacao"),
    ("numero_ciclomatico", "topologia do grafo agregado", "primaria"),
    ("fracao_pontes", "topologia do grafo agregado", "primaria"),
    ("pontes", "topologia do grafo agregado", "exploratoria"),
    ("pontos_articulacao", "topologia do grafo agregado", "exploratoria"),
    ("fracao_articulacao", "topologia do grafo agregado", "exploratoria"),
    ("vertices_grafo", "topologia do grafo agregado", "exploratoria"),
    ("arestas_grafo", "topologia do grafo agregado", "exploratoria"),
    ("distancia_media_representantes", "acessibilidade espacial", "exploratoria"),
    ("maior_distancia_representantes", "acessibilidade espacial", "exploratoria"),
    ("salas_criadas", "processo de construção", "exploratoria"),
    ("area_media_sala", "processo de construção", "exploratoria"),
    ("desvio_area_sala", "processo de construção", "exploratoria"),
    ("pares_salas_sobrepostas", "processo de construção", "exploratoria"),
    ("fracao_pares_sobrepostos", "processo de construção", "exploratoria"),
    ("fracao_area_sobreposta", "processo de construção", "exploratoria"),
    ("regioes_sala", "geometria condicionada aos metadados", "exploratoria"),
    ("cobertura_piso", "geometria final", "exploratoria"),
    ("proporcao_corredor", "geometria condicionada aos metadados", "primaria"),
    ("celulas_grau_um", "geometria final", "primaria"),
    ("extensao_caixa", "geometria final", "primaria"),
    ("cv_piso_setores", "geometria final", "exploratoria"),
)
COLUNAS_OBRIGATORIAS = {"algoritmo", "largura", "altura", "indice", "semente"} | {m for m, _, _ in METRICAS}
REAMOSTRAS = 2000
SEMENTE_BOOTSTRAP = 20261124
TAMANHOS_ESTABILIDADE = (50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 1000)


def rank_biserial(a: np.ndarray, b: np.ndarray) -> float:
    u = mannwhitneyu(a, b, alternative="two-sided", method="asymptotic", use_continuity=True).statistic
    return 2 * float(u) / (len(a) * len(b)) - 1


def bootstrap(a: np.ndarray, b: np.ndarray, rng: np.random.Generator) -> dict:
    """IC 95% (percentil) de r e da diferença das medianas, reamostrando cada grupo."""
    n1, n2 = len(a), len(b)
    ia = rng.integers(0, n1, size=(REAMOSTRAS, n1))
    ib = rng.integers(0, n2, size=(REAMOSTRAS, n2))
    ra, rb = a[ia], b[ib]
    dif = np.median(ra, axis=1) - np.median(rb, axis=1)
    postos = rankdata(np.concatenate([ra, rb], axis=1), axis=1)
    u = postos[:, :n1].sum(axis=1) - n1 * (n1 + 1) / 2
    r = 2 * u / (n1 * n2) - 1
    return {
        "r_ic_inf": float(np.percentile(r, 2.5)), "r_ic_sup": float(np.percentile(r, 97.5)),
        "dif_mediana_ic_inf": float(np.percentile(dif, 2.5)), "dif_mediana_ic_sup": float(np.percentile(dif, 97.5)),
    }


def holm(pvalores: list[float]) -> list[float]:
    """Valores-p ajustados pelo procedimento de Holm (1979)."""
    m = len(pvalores)
    ordem = sorted(range(m), key=lambda i: pvalores[i])
    ajustados = [0.0] * m
    maximo = 0.0
    for k, i in enumerate(ordem):
        maximo = max(maximo, (m - k) * pvalores[i])
        ajustados[i] = min(1.0, maximo)
    return ajustados


def descrever(v: np.ndarray) -> dict:
    return {
        "media": float(np.mean(v)), "desvio_pop": float(np.std(v)), "mediana": float(np.median(v)),
        "q1": float(np.percentile(v, 25)), "q3": float(np.percentile(v, 75)),
        "p95": float(np.percentile(v, 95)), "min": float(np.min(v)), "max": float(np.max(v)),
    }


def ler(entrada: Path) -> tuple[dict, dict]:
    """Lê o CSV, valida o esquema e o número de linhas. Retorna (dados, ordem)."""
    dados = defaultdict(lambda: defaultdict(list))   # grade -> (alg, métrica) -> valores
    indices = defaultdict(list)                      # (grade, alg) -> índices
    with entrada.open(encoding="utf-8") as f:
        leitor = csv.DictReader(f)
        faltando = COLUNAS_OBRIGATORIAS - set(leitor.fieldnames or ())
        if faltando:
            raise SystemExit(f"colunas ausentes em {entrada}: {sorted(faltando)}")
        for linha in leitor:
            grade = f"{linha['largura']}x{linha['altura']}"
            indices[(grade, linha["algoritmo"])].append(int(linha["indice"]))
            for m, _, _ in METRICAS:
                valor = linha[m]
                dados[grade][(linha["algoritmo"], m)].append(float(valor) if valor != "" else np.nan)
    tamanhos = {len(v) for v in indices.values()}
    if len(tamanhos) != 1:
        raise SystemExit(f"número de mapas diferente entre combinações: { {k: len(v) for k, v in indices.items()} }")
    for chave, v in indices.items():
        if sorted(v) != list(range(len(v))):
            raise SystemExit(f"índices repetidos ou faltando em {chave}")
    return dados, {"mapas_por_combinacao": tamanhos.pop(), "combinacoes": len(indices)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entrada", default="resultados/revisado/metricas.csv")
    ap.add_argument("--alfa", type=float, default=0.05)
    a = ap.parse_args()

    entrada = Path(a.entrada)
    dados, info = ler(entrada)
    print(f"{entrada}: {info['combinacoes']} combinações x {info['mapas_por_combinacao']} mapas")
    rng = np.random.default_rng(SEMENTE_BOOTSTRAP)

    linhas = []
    grades = sorted(dados, key=lambda g: int(g.split("x")[0]))
    for grade in grades:
        for m, dim, papel in METRICAS:
            todos_b = np.array(dados[grade][("bsp", m)])
            todos_d = np.array(dados[grade][("digger", m)])
            bsp, dig = todos_b[~np.isnan(todos_b)], todos_d[~np.isnan(todos_d)]
            linha = {"grade": grade, "dimensao": dim, "papel": papel, "metrica": m,
                     "n_bsp": len(bsp), "n_digger": len(dig),
                     "indefinidos_bsp": int(np.isnan(todos_b).sum()), "indefinidos_digger": int(np.isnan(todos_d).sum())}
            linha.update({f"bsp_{k}": v for k, v in descrever(bsp).items()})
            linha.update({f"digger_{k}": v for k, v in descrever(dig).items()})
            constante = np.ptp(np.concatenate([bsp, dig])) == 0
            if papel == "verificacao" or constante:
                linha.update({"inferencia": "omitida: " + ("garantia verificada" if papel == "verificacao" else "sem variação"),
                              "U_bsp": "", "p_valor": "", "p_holm": "", "rank_biserial": "",
                              "r_ic_inf": "", "r_ic_sup": "", "dif_mediana": "",
                              "dif_mediana_ic_inf": "", "dif_mediana_ic_sup": ""})
            else:
                t = mannwhitneyu(bsp, dig, alternative="two-sided", method="asymptotic", use_continuity=True)
                linha.update({"inferencia": "Mann-Whitney", "U_bsp": float(t.statistic), "p_valor": float(t.pvalue),
                              "rank_biserial": 2 * float(t.statistic) / (len(bsp) * len(dig)) - 1,
                              "dif_mediana": float(np.median(bsp) - np.median(dig)), **bootstrap(bsp, dig, rng)})
            linhas.append(linha)

    # Holm por família (grade, papel)
    familias = defaultdict(list)
    for i, l in enumerate(linhas):
        if l["inferencia"] == "Mann-Whitney":
            familias[(l["grade"], l["papel"])].append(i)
    for idx in familias.values():
        for i, p in zip(idx, holm([linhas[i]["p_valor"] for i in idx])):
            linhas[i]["p_holm"] = p
            linhas[i]["tamanho_familia"] = len(idx)
    for l in linhas:
        l["significativo_holm"] = int(l["p_holm"] != "" and l["p_holm"] < a.alfa)

    campos = list(dict.fromkeys(k for l in linhas for k in l))
    saida_csv = entrada.with_name("resumo.csv")
    with saida_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for l in linhas:
            w.writerow({k: (repr(v) if isinstance(v, float) else v) for k, v in l.items()})

    # mapas com uma única região de sala (distâncias indefinidas)
    unica = {f"{g}/{alg}": int(sum(1 for v in dados[g][(alg, "regioes_sala")] if v == 1))
             for g in grades for alg in ("bsp", "digger")}
    entrada.with_name("regiao_unica.json").write_text(json.dumps(unica, indent=2), encoding="utf-8")

    # estabilidade das métricas primárias com amostras crescentes
    with entrada.with_name("estabilidade.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["grade", "algoritmo", "metrica", "n", "mediana", "q1", "q3"])
        for g in grades:
            for alg in ("bsp", "digger"):
                for m, _, papel in METRICAS:
                    if papel != "primaria":
                        continue
                    v = np.array(dados[g][(alg, m)])
                    for n in TAMANHOS_ESTABILIDADE:
                        if n <= len(v):
                            s = v[:n][~np.isnan(v[:n])]
                            w.writerow([g, alg, m, n, repr(float(np.median(s))),
                                        repr(float(np.percentile(s, 25))), repr(float(np.percentile(s, 75)))])

    fmt = lambda v: "—" if v == "" else f"{v:.3f}".replace(".", ",")
    md = [f"# Resumo do experimento estrutural\n",
          f"Fonte: `{entrada}` · Mann-Whitney bilateral, α = {a.alfa}, Holm por família (grade × papel) · "
          "r = rank-biserial (r > 0: maior no BSP) · IC 95% por bootstrap.\n"]
    for g in grades:
        md.append(f"\n## Grade {g}\n")
        md.append("| Papel | Métrica | n (B/D) | BSP mediana (Q1–Q3) | Digger mediana (Q1–Q3) | p Holm | r [IC 95%] |")
        md.append("|---|---|---|---|---|---|---|")
        for l in (x for x in linhas if x["grade"] == g):
            p = "—" if l["p_holm"] == "" else ("< 0,001" if l["p_holm"] < 0.001 else fmt(l["p_holm"]))
            r = "—" if l["rank_biserial"] == "" else f"{fmt(l['rank_biserial'])} [{fmt(l['r_ic_inf'])}; {fmt(l['r_ic_sup'])}]"
            md.append(f"| {l['papel']} | {l['metrica']} | {l['n_bsp']}/{l['n_digger']} | "
                      f"{fmt(l['bsp_mediana'])} ({fmt(l['bsp_q1'])}–{fmt(l['bsp_q3'])}) | "
                      f"{fmt(l['digger_mediana'])} ({fmt(l['digger_q1'])}–{fmt(l['digger_q3'])}) | {p} | {r} |")
    entrada.with_name("resumo.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("gerados:", saida_csv, "resumo.md, estabilidade.csv, regiao_unica.json")


if __name__ == "__main__":
    main()
