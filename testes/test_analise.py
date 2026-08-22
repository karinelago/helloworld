"""Categorizacao, fechamento mensal e deteccao de recorrencia."""

import json
import tempfile
import unittest
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from financas.analise import analisar, detectar_recorrencias, maiores_gastos, resumir_meses
from financas.categorias import Classificador, cobertura, nome_categoria, sugerir_regras
from financas.modelos import Carteira, Transacao


def gasto(descricao: str, valor: str, dia: date, origem: str = "cartao") -> Transacao:
    return Transacao(data=dia, descricao=descricao, valor=Decimal(valor), origem=origem)


class TestClassificador(unittest.TestCase):
    def setUp(self):
        self.classificador = Classificador()

    def classificar(self, descricao: str, valor: str = "-100") -> str:
        return self.classificador.classificar_uma(gasto(descricao, valor, date(2026, 3, 5)))

    def test_categorias_comuns(self):
        casos = {
            "IFOOD *IFOOD SAO PAULO": "alimentacao_fora",
            "ASSAI ATACADISTA": "mercado",
            "NETFLIX.COM": "assinaturas",
            "UBER *TRIP": "transporte",
            "DROGARIA SAO PAULO": "saude",
            "ALUGUEL APARTAMENTO": "moradia",
            "JUROS ROTATIVO CARTAO": "tarifas_juros",
            "DARF IRPF CARNE LEAO": "impostos",
            "SAQUE BANCO24HORAS": "saque",
            "APLICACAO CDB LIQUIDEZ DIARIA": "investimento",
            "PAGAMENTO DE FATURA CARTAO": "pagamento_fatura",
        }
        for descricao, esperado in casos.items():
            with self.subTest(descricao=descricao):
                self.assertEqual(self.classificar(descricao), esperado)

    def test_marcas_ambiguas(self):
        # "Mercado" Livre, Pago e Bitcoin nao sao supermercado.
        self.assertEqual(self.classificar("MERCADO LIVRE*COMPRA"), "compras")
        self.assertEqual(self.classificar("MERCADO BITCOIN"), "investimento")
        # "Unimed" comeca com "uni" mas e plano de saude, nao faculdade.
        self.assertEqual(self.classificar("UNIMED PLANO DE SAUDE"), "saude")

    def test_entrada_nao_vira_categoria_de_gasto(self):
        self.assertEqual(self.classificar("PRO LABORE EMPRESA", "9000"), "renda_trabalho")
        self.assertEqual(self.classificar("RENDIMENTO CDB", "120"), "investimento")

    def test_saida_nao_vira_categoria_de_renda(self):
        # "salario" numa saida e pagamento de salario, nao renda recebida.
        self.assertNotIn(self.classificar("PAGAMENTO SALARIO FUNCIONARIO"), {"renda_trabalho"})

    def test_acento_nao_atrapalha(self):
        self.assertEqual(self.classificar("FARMÁCIA SÃO JOÃO"), "saude")

    def test_regras_do_usuario_vencem_as_padrao(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "regras.json"
            caminho.write_text(json.dumps({"trabalho": ["ifood"]}), encoding="utf-8")
            classificador = Classificador.com_arquivo(caminho)
            transacao = gasto("IFOOD *IFOOD", "-45", date(2026, 3, 5))
            self.assertEqual(classificador.classificar_uma(transacao), "trabalho")

    def test_categoria_do_proprio_arquivo_e_respeitada(self):
        transacao = gasto("QUALQUER COISA", "-45", date(2026, 3, 5))
        transacao.categoria = "lazer"
        self.assertEqual(self.classificador.classificar_uma(transacao), "lazer")

    def test_rotulo_legivel(self):
        self.assertEqual(nome_categoria("alimentacao_fora"), "Comer fora e delivery")
        self.assertEqual(nome_categoria("categoria_nova"), "Categoria nova")


class TestFechamentoMensal(unittest.TestCase):
    def setUp(self):
        self.transacoes = [
            gasto("SALARIO", "5000", date(2026, 3, 5), "conta"),
            gasto("ALUGUEL", "-1500", date(2026, 3, 6), "conta"),
            gasto("IFOOD", "-200", date(2026, 3, 7)),
            gasto("APLICACAO CDB", "-800", date(2026, 3, 8), "conta"),
            gasto("TRANSFERENCIA ENTRE CONTAS", "-1000", date(2026, 3, 9), "conta"),
            gasto("SALARIO", "5000", date(2026, 4, 5), "conta"),
            gasto("ALUGUEL", "-1500", date(2026, 4, 6), "conta"),
        ]
        Classificador().classificar(self.transacoes)

    def test_aporte_e_transferencia_nao_contam_como_gasto(self):
        marco = resumir_meses(self.transacoes)[0]
        self.assertEqual(marco.entradas, Decimal("5000.00"))
        self.assertEqual(marco.saidas, Decimal("1700.00"))   # aluguel + ifood
        self.assertEqual(marco.aportes, Decimal("800.00"))
        self.assertEqual(marco.sobra, Decimal("3300.00"))

    def test_taxa_de_poupanca(self):
        marco = resumir_meses(self.transacoes)[0]
        self.assertAlmostEqual(marco.taxa_poupanca, 0.66, places=2)

    def test_meses_ordenados(self):
        self.assertEqual([m.mes for m in resumir_meses(self.transacoes)], ["2026-03", "2026-04"])

    def test_contagem_por_categoria_conta_lancamentos(self):
        analise = analisar(Carteira(transacoes=self.transacoes))
        moradia = next(l for l in analise.categorias if l.categoria == "moradia")
        self.assertEqual(moradia.quantidade, 2)
        self.assertEqual(moradia.meses_presente, 2)


class TestRecorrencia(unittest.TestCase):
    def test_assinatura_de_valor_fixo_e_detectada(self):
        transacoes = [
            gasto("NETFLIX.COM", "-44.90", date(2026, mes, 10)) for mes in (1, 2, 3, 4)
        ]
        Classificador().classificar(transacoes)
        recorrencias = detectar_recorrencias(transacoes)
        self.assertEqual(len(recorrencias), 1)
        self.assertTrue(recorrencias[0].estavel)
        self.assertEqual(recorrencias[0].valor_tipico, Decimal("44.90"))
        self.assertEqual(recorrencias[0].custo_anual, Decimal("538.80"))

    def test_gasto_esporadico_nao_vira_recorrencia(self):
        transacoes = [
            gasto("RESTAURANTE", "-90", date(2026, 3, 4)),
            gasto("RESTAURANTE", "-310", date(2026, 3, 19)),
        ]
        Classificador().classificar(transacoes)
        self.assertEqual(detectar_recorrencias(transacoes), [])

    def test_valor_variavel_todo_mes_nao_e_marcado_como_estavel(self):
        transacoes = [
            gasto("CINEMARK", valor, date(2026, mes, 12))
            for mes, valor in zip((1, 2, 3, 4), ("-40", "-95", "-58", "-88"))
        ]
        Classificador().classificar(transacoes)
        recorrencias = detectar_recorrencias(transacoes)
        self.assertTrue(all(not r.estavel for r in recorrencias))

    def test_recorrencia_encerrada_fica_marcada_como_inativa(self):
        transacoes = [gasto("SPOTIFY", "-21.90", date(2026, mes, 8)) for mes in (1, 2, 3)]
        transacoes.append(gasto("IFOOD", "-50", date(2026, 8, 1)))
        Classificador().classificar(transacoes)
        spotify = next(r for r in detectar_recorrencias(transacoes) if "spotify" in r.comerciante)
        self.assertFalse(spotify.ativa)


class TestAnaliseCompleta(unittest.TestCase):
    def setUp(self):
        transacoes = []
        for mes in (1, 2, 3, 4, 5, 6):
            transacoes += [
                gasto("SALARIO", "8000", date(2026, mes, 5), "conta"),
                gasto("ALUGUEL", "-2000", date(2026, mes, 6), "conta"),
                gasto("NETFLIX.COM", "-44.90", date(2026, mes, 10)),
                gasto("IFOOD", "-300", date(2026, mes, 15)),
            ]
        Classificador().classificar(transacoes)
        self.analise = analisar(Carteira(transacoes=transacoes))

    def test_medias(self):
        self.assertEqual(self.analise.n_meses, 6)
        self.assertEqual(self.analise.renda_media, Decimal("8000.00"))
        self.assertEqual(self.analise.gasto_medio, Decimal("2344.90"))
        self.assertEqual(self.analise.sobra_media, Decimal("5655.10"))

    def test_categorias_ordenadas_por_peso(self):
        self.assertEqual(self.analise.categorias[0].categoria, "moradia")
        self.assertAlmostEqual(sum(l.fatia for l in self.analise.categorias), 1.0, places=6)

    def test_maiores_gastos_ignora_o_que_ja_e_recorrente(self):
        recorrentes = {r.comerciante for r in self.analise.recorrencias}
        restantes = maiores_gastos(self.analise.carteira.transacoes, 5, ignorar=recorrentes)
        self.assertEqual(restantes, [])

    def test_carteira_vazia_nao_quebra(self):
        analise = analisar(Carteira())
        self.assertEqual(analise.renda_media, Decimal("0"))
        self.assertEqual(analise.categorias, [])
        self.assertIsNone(analise.meses_de_folego)

    def test_cobertura_e_sugestoes(self):
        self.assertEqual(cobertura(self.analise.carteira.transacoes), 1.0)
        desconhecidas = [gasto("XPTO COMERCIO", "-80", date(2026, m, 3)) for m in (1, 2)]
        Classificador().classificar(desconhecidas)
        sugestoes = sugerir_regras(desconhecidas)
        self.assertEqual(sugestoes[0][1], 2)


class TestMesParcial(unittest.TestCase):
    def test_ultimo_mes_incompleto_sai_da_media(self):
        transacoes = []
        for mes in (1, 2, 3):
            transacoes += [
                gasto("SALARIO", "6000", date(2026, mes, 5), "conta"),
                gasto("ALUGUEL", "-2000", date(2026, mes, 25), "conta"),
            ]
        # Abril tem so os primeiros dias: nao pode puxar a media de gasto para baixo.
        transacoes.append(gasto("SALARIO", "6000", date(2026, 4, 2), "conta"))
        Classificador().classificar(transacoes)
        analise = analisar(Carteira(transacoes=transacoes))
        self.assertEqual(len(analise.meses), 4)
        self.assertEqual(analise.n_meses, 3)
        self.assertEqual(analise.gasto_medio, Decimal("2000.00"))


if __name__ == "__main__":
    unittest.main()
