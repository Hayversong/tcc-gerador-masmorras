"""Confere implementações próprias contra bibliotecas de referência.

Só roda se SciPy, NumPy e NetworkX estiverem instalados; caso contrário, os
testes são pulados (o núcleo do projeto, em masmorras/, não depende dessas
bibliotecas; a análise estatística depende de SciPy e NumPy).
    pip install -r requirements-analise.txt
"""
import random
import unittest

from masmorras.geradores import gerar
from masmorras.metricas import _pontes_e_articulacoes, calcular, grafo_agregado

try:
    import networkx as nx
    import numpy as np
    from scipy.stats import mannwhitneyu

    from analise.analisar import bootstrap, holm, rank_biserial
    from analise.sensibilidade import bootstrap_pareado
    DISPONIVEL = True
except ImportError:  # pragma: no cover
    DISPONIVEL = False


@unittest.skipUnless(DISPONIVEL, "SciPy, NumPy ou NetworkX não instalados")
class TestConferenciaExterna(unittest.TestCase):
    def test_pontes_e_articulacoes_iguais_ao_networkx(self):
        rng = random.Random(0)
        for t in range(500):
            n = rng.randint(1, 40)
            g = nx.gnm_random_graph(n, rng.randint(0, 2 * n), seed=t)
            pontes, articulacoes = _pontes_e_articulacoes([list(g.neighbors(v)) for v in range(n)])
            with self.subTest(grafo=t):
                self.assertEqual(pontes, len(list(nx.bridges(g))))
                self.assertEqual(articulacoes, len(list(nx.articulation_points(g))))

    def test_numero_ciclomatico_igual_a_base_de_ciclos(self):
        # E - V + C é o tamanho de uma base de ciclos (networkx.cycle_basis)
        for algoritmo in ("bsp", "digger"):
            for semente in range(30):
                g, _ = gerar(algoritmo, 80, 45, semente)
                ga = grafo_agregado(g)
                G = nx.Graph()
                G.add_nodes_from(range(ga.vertices))
                G.add_edges_from((r, ga.n_regioes + c) for r, c in ga.arestas)
                with self.subTest(algoritmo=algoritmo, semente=semente):
                    self.assertEqual(calcular(g)["numero_ciclomatico"], len(nx.cycle_basis(G)))

    def test_rank_biserial_do_bootstrap_igual_ao_scipy(self):
        # a reamostragem calcula U pelos postos; sem reamostrar, deve dar o
        # mesmo r que o U da SciPy
        rng = random.Random(1)
        a = np.array([rng.choice([0, 1, 2, 3, 3.5]) for _ in range(300)])
        b = np.array([rng.choice([0, 1, 2, 3, 4]) for _ in range(250)])
        u = mannwhitneyu(a, b, alternative="two-sided").statistic
        self.assertAlmostEqual(rank_biserial(a, b), 2 * u / (300 * 250) - 1, places=12)
        ic = bootstrap(a, b, np.random.default_rng(0))
        self.assertLessEqual(ic["r_ic_inf"], rank_biserial(a, b))
        self.assertGreaterEqual(ic["r_ic_sup"], rank_biserial(a, b))

    def test_bootstrap_pareado_preserva_o_alinhamento(self):
        # b é a + 1 em toda semente: cada reamostra pareada mantém a diferença,
        # e o r reamostrado fica sempre negativo; com grupos iguais, r = 0 em
        # todas as reamostras (a reamostragem independente não garante isso)
        rng = random.Random(2)
        a = np.array([float(rng.randint(0, 20)) for _ in range(200)])
        ic = bootstrap_pareado(a, a.copy(), np.random.default_rng(0))
        self.assertEqual((ic["r_ic_inf"], ic["r_ic_sup"]), (0.0, 0.0))
        ic = bootstrap_pareado(a, a + 1, np.random.default_rng(0))
        self.assertLess(ic["r_ic_sup"], 0)
        self.assertLessEqual(ic["r_ic_inf"], rank_biserial(a, a + 1))
        self.assertGreaterEqual(ic["r_ic_sup"], rank_biserial(a, a + 1))

    def test_holm(self):
        # exemplo calculado à mão: p = (0,01; 0,04; 0,03; 0,005), m = 4
        # ordenados: 0,005*4 = 0,02; 0,01*3 = 0,03; 0,03*2 = 0,06; 0,04*1 -> 0,06
        ajustados = holm([0.01, 0.04, 0.03, 0.005])
        for obtido, esperado in zip(ajustados, [0.03, 0.06, 0.06, 0.02]):
            self.assertAlmostEqual(obtido, esperado)


if __name__ == "__main__":
    unittest.main()
