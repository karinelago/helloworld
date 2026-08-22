"""Leitura de dinheiro, datas e normalizacao de descricao."""

import unittest
from datetime import date
from decimal import Decimal

from financas.utils import (
    ErroDeLeitura,
    chave_comerciante,
    formatar_dinheiro,
    formatar_percentual,
    numero_br,
    para_data,
    para_decimal,
    plural_meses,
    rotulo_competencia,
)


class TestDinheiro(unittest.TestCase):
    def test_formato_brasileiro(self):
        self.assertEqual(para_decimal("R$ 1.234,56"), Decimal("1234.56"))
        self.assertEqual(para_decimal("-89,90"), Decimal("-89.90"))
        self.assertEqual(para_decimal("0,00"), Decimal("0"))

    def test_formato_americano(self):
        self.assertEqual(para_decimal("1,234.56"), Decimal("1234.56"))
        self.assertEqual(para_decimal("12.50"), Decimal("12.50"))

    def test_negativo_contabil_e_sinal_a_direita(self):
        self.assertEqual(para_decimal("(120,00)"), Decimal("-120"))
        self.assertEqual(para_decimal("1234.56-"), Decimal("-1234.56"))

    def test_marcador_de_debito_e_credito(self):
        self.assertEqual(para_decimal("45,00 D"), Decimal("-45"))
        self.assertEqual(para_decimal("45,00 C"), Decimal("45"))

    def test_vazio_vira_zero(self):
        self.assertEqual(para_decimal(""), Decimal("0"))
        self.assertEqual(para_decimal(None), Decimal("0"))

    def test_valor_ilegivel_levanta(self):
        with self.assertRaises(ErroDeLeitura):
            para_decimal("mil reais e pouco")

    def test_formatacao_de_saida(self):
        self.assertEqual(formatar_dinheiro(Decimal("1234567.5")), "R$ 1.234.567,50")
        self.assertEqual(formatar_dinheiro(Decimal("-89.9")), "-R$ 89,90")
        self.assertEqual(formatar_percentual(0.1234), "12,3%")
        self.assertEqual(numero_br(7.14), "7,1")


class TestData(unittest.TestCase):
    def test_formatos_usuais(self):
        for bruto in ("12/03/2026", "2026-03-12", "12-03-2026", "20260312"):
            self.assertEqual(para_data(bruto), date(2026, 3, 12))

    def test_data_com_hora(self):
        self.assertEqual(para_data("2026-03-12T10:45:00"), date(2026, 3, 12))

    def test_mes_por_extenso(self):
        self.assertEqual(para_data("12 mar 2026"), date(2026, 3, 12))

    def test_data_ilegivel_levanta(self):
        with self.assertRaises(ErroDeLeitura):
            para_data("ontem")


class TestDescricao(unittest.TestCase):
    def test_remove_ruido_do_extrato(self):
        # A mesma compra parcelada em meses diferentes tem de dar a mesma chave.
        self.assertEqual(
            chave_comerciante("IFOOD *IFOOD 03/12 SAO PAULO 4829384"),
            chave_comerciante("IFOOD *IFOOD 04/12 SAO PAULO 9182736"),
        )

    def test_descricao_vazia_nao_quebra(self):
        self.assertTrue(chave_comerciante(""))

    def test_rotulo_de_competencia(self):
        self.assertEqual(rotulo_competencia("2026-03"), "mar/2026")

    def test_plural(self):
        self.assertEqual(plural_meses(1), "1 mês")
        self.assertEqual(plural_meses(6), "6 meses")


if __name__ == "__main__":
    unittest.main()
