"""Vazamentos e projecao de patrimonio."""

import unittest
from datetime import date
from decimal import Decimal

from financas.analise import analisar
from financas.categorias import Classificador
from financas.modelos import Carteira, Divida, Investimento, Transacao
from financas.projecao import (
    formatar_prazo,
    meses_ate,
    objetivo_triplicar_renda,
    patrimonio_em,
    projetar,
    serie_projecao,
    taxa_mensal,
    taxa_real,
)
from financas.vazamentos import encontrar_vazamentos, total_recuperavel


def carteira_exemplo(**extras) -> Carteira:
    transacoes = []
    for mes in range(1, 7):
        transacoes += [
            Transacao(data=date(2026, mes, 5), descricao="PRO LABORE", valor=Decimal("10000"), origem="conta"),
            Transacao(data=date(2026, mes, 6), descricao="ALUGUEL", valor=Decimal("-2500"), origem="conta"),
            Transacao(data=date(2026, mes, 10), descricao="NETFLIX.COM", valor=Decimal("-44.90"), origem="cartao"),
            Transacao(data=date(2026, mes, 11), descricao="SPOTIFY", valor=Decimal("-21.90"), origem="cartao"),
            Transacao(data=date(2026, mes, 12), descricao="TARIFA PACOTE DE SERVICOS", valor=Decimal("-34.90"), origem="conta"),
            Transacao(data=date(2026, mes, 20), descricao="IFOOD *IFOOD", valor=Decimal("-1500"), origem="cartao"),
        ]
    carteira = Carteira(transacoes=transacoes, **extras)
    Classificador().classificar(carteira.transacoes)
    return carteira


class TestMatematica(unittest.TestCase):
    def test_taxa_mensal_composta(self):
        # Doze meses da taxa mensal tem de reconstruir a taxa anual.
        self.assertAlmostEqual((1 + taxa_mensal(0.12)) ** 12 - 1, 0.12, places=9)

    def test_taxa_real_desconta_inflacao(self):
        self.assertAlmostEqual(taxa_real(0.10, 0.045), 0.052631, places=5)

    def test_valor_futuro_sem_juros_e_soma_simples(self):
        self.assertEqual(
            patrimonio_em(10, Decimal("1000"), Decimal("100"), 0.0), Decimal("2000.00")
        )

    def test_valor_futuro_com_juros_supera_a_soma_simples(self):
        self.assertGreater(
            patrimonio_em(120, Decimal("50000"), Decimal("2000"), taxa_mensal(0.06)),
            Decimal("290000"),
        )

    def test_meses_ate_alvo_ja_alcancado(self):
        self.assertEqual(meses_ate(Decimal("100"), Decimal("200"), Decimal("0"), 0.01), 0)

    def test_alvo_inalcancavel_sem_aporte_e_sem_juros(self):
        self.assertIsNone(meses_ate(Decimal("100"), Decimal("50"), Decimal("0"), 0.0))

    def test_prazo_encontrado_e_o_menor_possivel(self):
        alvo, inicial, aporte, taxa = Decimal("3000"), Decimal("1000"), Decimal("100"), taxa_mensal(0.10)
        meses = meses_ate(alvo, inicial, aporte, taxa)
        self.assertGreaterEqual(patrimonio_em(meses, inicial, aporte, taxa), alvo)
        self.assertLess(patrimonio_em(meses - 1, inicial, aporte, taxa), alvo)

    def test_texto_do_prazo(self):
        self.assertEqual(formatar_prazo(0), "já alcançado")
        self.assertEqual(formatar_prazo(1), "1 mês")
        self.assertEqual(formatar_prazo(14), "1 ano e 2 meses")
        self.assertEqual(formatar_prazo(24), "2 anos")
        self.assertEqual(formatar_prazo(None), "não chega nesse ritmo")


class TestVazamentos(unittest.TestCase):
    def setUp(self):
        self.analise = analisar(carteira_exemplo(
            investimentos=[
                Investimento(nome="CDB", classe="renda_fixa", valor_atual=Decimal("60000"),
                             valor_aplicado=Decimal("55000"), rendimento_ano=0.104, liquidez_dias=0),
            ],
            dividas=[Divida(nome="Rotativo", saldo_devedor=Decimal("5000"), juros_mes=0.135)],
        ))
        self.vazamentos = encontrar_vazamentos(self.analise)

    def chave(self, nome):
        return next((v for v in self.vazamentos if v.chave == nome), None)

    def test_tarifa_e_detectada(self):
        tarifa = self.chave("juros_tarifas")
        self.assertIsNotNone(tarifa)
        self.assertEqual(tarifa.valor_ano, Decimal("418.80"))   # 34,90 x 12

    def test_divida_cara_e_prioridade_alta(self):
        divida = self.chave("dividas_caras")
        self.assertIsNotNone(divida)
        self.assertEqual(divida.impacto, "alto")
        self.assertGreater(divida.valor_ano, Decimal("15000"))

    def test_assinaturas_ativas_somadas(self):
        assinaturas = self.chave("assinaturas")
        self.assertIsNotNone(assinaturas)
        self.assertEqual(assinaturas.valor_ano, Decimal("801.60"))   # (44,90 + 21,90) x 12

    def test_delivery_pesado_vira_vazamento(self):
        delivery = self.chave("alimentacao_fora")
        self.assertIsNotNone(delivery)
        self.assertEqual(delivery.recuperavel, Decimal("6000.00"))   # um terco de 18.000

    def test_ordenados_do_maior_impacto_para_o_menor(self):
        ordem = {"alto": 0, "medio": 1, "baixo": 2}
        pesos = [ordem[v.impacto] for v in self.vazamentos]
        self.assertEqual(pesos, sorted(pesos))

    def test_recuperavel_nunca_passa_do_total_apontado(self):
        for vazamento in self.vazamentos:
            self.assertLessEqual(vazamento.recuperavel, vazamento.valor_ano)

    def test_carteira_limpa_nao_inventa_vazamento(self):
        transacoes = [
            Transacao(data=date(2026, mes, 5), descricao="PRO LABORE", valor=Decimal("10000"), origem="conta")
            for mes in range(1, 7)
        ] + [
            Transacao(data=date(2026, mes, 6), descricao="ALUGUEL", valor=Decimal("-2000"), origem="conta")
            for mes in range(1, 7)
        ]
        carteira = Carteira(transacoes=transacoes)
        Classificador().classificar(carteira.transacoes)
        self.assertEqual(encontrar_vazamentos(analisar(carteira)), [])


class TestProjecao(unittest.TestCase):
    def setUp(self):
        self.analise = analisar(carteira_exemplo(
            investimentos=[Investimento(nome="CDB", classe="renda_fixa", valor_atual=Decimal("100000"))]
        ))
        self.projecao = projetar(self.analise, recuperavel_ano=Decimal("12000"))

    def test_cenario_base_usa_o_que_sobra_hoje(self):
        self.assertEqual(self.projecao.base.aporte_mensal, self.analise.sobra_media)

    def test_fechar_vazamento_encurta_o_prazo(self):
        base, melhor = self.projecao.cenarios[0], self.projecao.cenarios[1]
        self.assertLess(melhor.meses_para_triplicar, base.meses_para_triplicar)

    def test_triplicar_demora_mais_que_dobrar(self):
        for cenario in self.projecao.cenarios:
            self.assertGreater(cenario.meses_para_triplicar, cenario.meses_para_dobrar)

    def test_projecao_em_valor_real(self):
        self.assertLess(self.projecao.taxa_ano_real, self.projecao.taxa_ano_nominal)

    def test_numero_da_independencia(self):
        # Gasto anual dividido pela taxa de retirada.
        esperado = self.analise.gasto_medio * 12 / Decimal("0.04")
        self.assertEqual(self.projecao.numero_independencia, esperado.quantize(Decimal("0.01")))

    def test_alavancas_ordenadas_da_mais_eficaz(self):
        prazos = [meses for _, _, meses in self.projecao.alavancas]
        self.assertEqual(prazos, sorted(prazos))

    def test_serie_do_grafico_e_crescente(self):
        valores = [valor for _, valor in serie_projecao(self.projecao.base, 20)]
        self.assertEqual(len(valores), 21)
        self.assertEqual(valores, sorted(valores))

    def test_triplicar_renda_pede_o_dobro_do_alvo_de_substituir(self):
        alvos = objetivo_triplicar_renda(self.analise, self.projecao)
        self.assertEqual(alvos["patrimonio_para_triplicar"], alvos["patrimonio_para_substituir"] * 2)

    def test_sem_patrimonio_a_projecao_explica_em_vez_de_dividir_por_zero(self):
        analise = analisar(carteira_exemplo())
        projecao = projetar(analise)
        self.assertIsNone(projecao.base.meses_para_triplicar)
        self.assertTrue(any("três vezes zero" in o for o in projecao.observacoes))

    def test_carteira_vazia_nao_quebra(self):
        projecao = projetar(analisar(Carteira()))
        self.assertEqual(projecao.numero_independencia, Decimal("0"))
        self.assertEqual(objetivo_triplicar_renda(analisar(Carteira()), projecao), {})


if __name__ == "__main__":
    unittest.main()
