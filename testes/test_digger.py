import unittest

from masmorras.digger import ParametrosDigger, gerar_digger
from masmorras.metricas import calcular

GRADES = ((40, 30), (80, 45), (160, 90))


class TestDigger(unittest.TestCase):
    def test_mesma_semente_mesmo_mapa(self):
        a, _ = gerar_digger(80, 45, 3)
        b, _ = gerar_digger(80, 45, 3)
        self.assertEqual(str(a), str(b))

    def test_comeca_no_centro(self):
        g, _ = gerar_digger(40, 30, 0)
        self.assertTrue(g.eh_piso(20, 15))

    def test_atinge_cobertura_e_fica_conectado(self):
        for largura, altura in GRADES:
            for semente in range(50):
                with self.subTest(grade=(largura, altura), semente=semente):
                    g, r = gerar_digger(largura, altura, semente)
                    self.assertTrue(r.atingiu_cobertura)
                    self.assertGreaterEqual(g.total_piso(), int(0.35 * largura * altura))
                    self.assertEqual(calcular(g)["totalmente_conectado"], 1)

    def test_grade_minima(self):
        # 35% de 9 células = 3 células, mas o interior de 3 x 3 só tem 1
        with self.assertRaisesRegex(ValueError, "inatingível"):
            gerar_digger(3, 3, 0)
        # com meta atingível, não quebra: o agente não tem para onde andar
        g, r = gerar_digger(3, 3, 0, ParametrosDigger(cobertura_alvo=0.1))
        self.assertTrue(g.eh_piso(1, 1))
        self.assertEqual(g.total_piso(), 1)

    def test_teto_de_passos(self):
        p = ParametrosDigger(cobertura_alvo=0.8, fator_teto_passos=1, chance_inicial_sala=0, incremento_sala=0)
        g, r = gerar_digger(40, 30, 0, p)
        self.assertFalse(r.atingiu_cobertura)
        self.assertEqual(r.passos, 40 * 30)

    def test_cobertura_inatingivel_da_erro_claro(self):
        with self.assertRaisesRegex(ValueError, "inatingível"):
            gerar_digger(5, 5, 0, ParametrosDigger(cobertura_alvo=0.5))

    def test_sala_recortada_dos_dois_lados(self):
        from masmorras.digger import _sala_centrada
        # sala 7 x 7 centrada em (2, 2) ocuparia -1..5: perde só as colunas e
        # linhas fora do interior, sem ser deslocada para dentro
        s = _sala_centrada(2, 2, 7, 7, 40, 30)
        self.assertEqual((s.x, s.y, s.largura, s.altura), (1, 1, 5, 5))
        s = _sala_centrada(37, 27, 7, 7, 40, 30)
        self.assertEqual((s.x, s.y, s.x2, s.y2), (34, 24, 38, 28))


if __name__ == "__main__":
    unittest.main()
