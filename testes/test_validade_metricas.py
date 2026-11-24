"""Casos de validade do modelo de medição.

Cada caso monta uma grade pequena, mostra a representação extraída (regiões,
corredores e arestas do grafo agregado) e confere o valor esperado, justificado
no comentário. Alguns casos registram de propósito o que o grafo agregado NÃO
captura, comparando-o com o grafo de células. Os mesmos casos aparecem no
Apêndice C do TCC.
"""
import unittest

from masmorras.grade import PISO, Grade, Sala
from masmorras.metricas import calcular, grafo_agregado


def desenhar(linhas: list[str], salas: list[Sala] = ()) -> Grade:
    """Monta uma grade a partir de um desenho ('#' parede, '.' piso)."""
    g = Grade(len(linhas[0]), len(linhas))
    for y, linha in enumerate(linhas):
        for x, c in enumerate(linha):
            if c == ".":
                g.escavar(x, y)
    g.salas.extend(salas)
    return g


def ciclomatico_celulas(g: Grade) -> int:
    """E - V + C no grafo de células de piso (vizinhança 4)."""
    v = g.total_piso()
    e = 0
    for y in range(g.altura):
        for x in range(g.largura):
            if g.eh_piso(x, y):
                e += g.eh_piso(x + 1, y) + g.eh_piso(x, y + 1)
    return e - v + calcular(g)["componentes_piso"]


class TestValidadeMetricas(unittest.TestCase):
    def test_sala_terminal(self):
        # duas salas 3 x 3 ligadas por um corredor: nenhuma célula tem grau 1,
        # mas as duas salas são terminais (só se sai delas pelo mesmo caminho)
        g = desenhar([
            "#############",
            "#...#####...#",
            "#...........#",
            "#...#####...#",
            "#############",
        ], [Sala(1, 1, 3, 3), Sala(9, 1, 3, 3)])
        m = calcular(g)
        ga = grafo_agregado(g)
        self.assertEqual(m["celulas_grau_um"], 0)
        graus = [len(a) for a in ga.adjacencia[:ga.n_regioes]]
        self.assertEqual(graus, [1, 1])  # regiões terminais no grafo agregado

    def test_corredor_anular(self):
        # anel de piso com uma célula marcada como sala: o grafo de células tem
        # um ciclo, mas o grafo agregado tem uma única aresta (sala - anel),
        # zero ciclos e uma ponte
        g = desenhar([
            "#######",
            "#.....#",
            "#.###.#",
            "#.....#",
            "#######",
        ], [Sala(1, 1, 1, 1)])
        m = calcular(g)
        self.assertEqual(ciclomatico_celulas(g), 1)
        self.assertEqual(m["numero_ciclomatico"], 0)
        self.assertEqual(m["pontes"], 1)

    def test_duas_portas_para_o_mesmo_corredor(self):
        # a sala toca o mesmo componente de corredor por duas portas: há uma rota
        # alternativa no mapa, mas o grafo simples guarda uma só aresta
        g = desenhar([
            "#########",
            "#.......#",
            "#.#####.#",
            "#.#...#.#",
            "#...#...#",
            "#########",
        ], [Sala(3, 3, 3, 1)])
        ga = grafo_agregado(g)
        m = calcular(g)
        self.assertEqual((ga.n_regioes, ga.n_corredores, len(ga.arestas)), (1, 1, 1))
        self.assertEqual(m["numero_ciclomatico"], 0)
        self.assertEqual(m["pontes"], 1)
        self.assertEqual(ciclomatico_celulas(g), 1)

    def test_regioes_que_se_encostam(self):
        # duas salas lado a lado, sem sobreposição: formam uma só região
        g = desenhar([
            "########",
            "#......#",
            "#......#",
            "########",
        ], [Sala(1, 1, 3, 2), Sala(4, 1, 3, 2)])
        m = calcular(g)
        self.assertEqual(m["pares_salas_sobrepostas"], 0)
        self.assertEqual(m["regioes_sala"], 1)
        self.assertIsNone(m["distancia_media_representantes"])

    def test_sala_unica(self):
        # uma sala e nenhum corredor: sem arestas, as frações de pontes e as
        # distâncias entre pares de regiões ficam indefinidas
        g = desenhar(["#####", "#...#", "#...#", "#####"], [Sala(1, 1, 3, 2)])
        m = calcular(g)
        self.assertEqual((m["regioes_sala"], m["pontes"], m["pontos_articulacao"]), (1, 0, 0))
        self.assertIsNone(m["fracao_pontes"])
        self.assertIsNone(m["distancia_media_representantes"])
        self.assertIsNone(m["maior_distancia_representantes"])

    def test_mesma_grade_metadados_diferentes(self):
        # o mesmo piso, registrado como uma sala grande ou como duas salas e um
        # corredor, gera medidas diferentes: as métricas de regiões e do grafo
        # dependem dos metadados do gerador
        linhas = [
            "#########",
            "#.......#",
            "#.......#",
            "#########",
        ]
        uma = calcular(desenhar(linhas, [Sala(1, 1, 7, 2)]))
        duas = calcular(desenhar(linhas, [Sala(1, 1, 3, 2), Sala(5, 1, 3, 2)]))
        self.assertEqual(uma["cobertura_piso"], duas["cobertura_piso"])
        self.assertEqual((uma["regioes_sala"], uma["pontes"]), (1, 0))
        self.assertEqual((duas["regioes_sala"], duas["pontes"]), (2, 2))


class TestInvariantes(unittest.TestCase):
    def test_borda_preservada_e_conectividade(self):
        from masmorras.geradores import gerar
        for algoritmo in ("bsp", "digger"):
            for semente in range(40):
                with self.subTest(algoritmo=algoritmo, semente=semente):
                    g, _ = gerar(algoritmo, 40, 30, semente)
                    borda = [(x, 0) for x in range(40)] + [(x, 29) for x in range(40)] + \
                            [(0, y) for y in range(30)] + [(39, y) for y in range(30)]
                    self.assertTrue(all(g.obter(x, y) != PISO for x, y in borda))
                    m = calcular(g)
                    self.assertEqual(m["totalmente_conectado"], 1)
                    self.assertEqual(m["fracao_salas_alcancaveis"], 1.0)


if __name__ == "__main__":
    unittest.main()
