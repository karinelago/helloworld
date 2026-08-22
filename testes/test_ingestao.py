"""Leitura dos arquivos de banco em seus varios formatos."""

import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from financas.ingestao import (
    carregar_pasta,
    deduplicar,
    ler_dividas,
    ler_investimentos,
    ler_transacoes_csv,
    ler_transacoes_ofx,
)
from financas.modelos import Transacao
from financas.utils import para_data


class BaseArquivo(unittest.TestCase):
    def setUp(self):
        self._temporaria = tempfile.TemporaryDirectory()
        self.pasta = Path(self._temporaria.name)

    def tearDown(self):
        self._temporaria.cleanup()

    def escrever(self, nome: str, conteudo: str, codificacao: str = "utf-8") -> Path:
        caminho = self.pasta / nome
        caminho.write_text(conteudo, encoding=codificacao)
        return caminho


class TestCsv(BaseArquivo):
    def test_extrato_com_ponto_e_virgula_e_coluna_tipo(self):
        caminho = self.escrever(
            "extrato.csv",
            "Data;Historico;Valor;Tipo\n"
            "05/03/2026;SALARIO;9000,00;C\n"
            "06/03/2026;ALUGUEL;2350,00;D\n",
        )
        transacoes, avisos = ler_transacoes_csv(caminho, "conta")
        self.assertEqual(len(transacoes), 2)
        self.assertEqual(transacoes[0].valor, Decimal("9000.00"))
        self.assertEqual(transacoes[1].valor, Decimal("-2350.00"))
        self.assertEqual(avisos, [])

    def test_preambulo_antes_do_cabecalho(self):
        caminho = self.escrever(
            "extrato.csv",
            "Banco Exemplo S.A.\nAgencia 0001 Conta 1234-5\n\n"
            "Data;Historico;Valor\n05/03/2026;SALARIO;9000,00\n",
        )
        transacoes, _ = ler_transacoes_csv(caminho, "conta")
        self.assertEqual(len(transacoes), 1)

    def test_colunas_separadas_de_credito_e_debito(self):
        caminho = self.escrever(
            "extrato.csv",
            "Data,Descricao,Credito,Debito\n"
            "2026-03-05,SALARIO,9000.00,\n"
            "2026-03-06,ALUGUEL,,2350.00\n",
        )
        transacoes, _ = ler_transacoes_csv(caminho, "conta")
        self.assertEqual(transacoes[0].valor, Decimal("9000.00"))
        self.assertEqual(transacoes[1].valor, Decimal("-2350.00"))

    def test_cabecalho_em_ingles(self):
        caminho = self.escrever("fatura.csv", "date,title,amount\n2026-03-05,NETFLIX,44.90\n")
        transacoes, _ = ler_transacoes_csv(caminho, "cartao", "cartao")
        self.assertEqual(transacoes[0].descricao, "NETFLIX")

    def test_arquivo_latin1(self):
        caminho = self.escrever(
            "extrato.csv",
            "Data;Descrição;Valor\n05/03/2026;SALÁRIO;9000,00\n",
            codificacao="latin-1",
        )
        transacoes, _ = ler_transacoes_csv(caminho, "conta")
        self.assertEqual(len(transacoes), 1)

    def test_parcela_extraida_da_descricao(self):
        caminho = self.escrever("fatura.csv", "date,title,amount\n2026-03-05,NOTEBOOK 03/12,-583.25\n")
        transacoes, _ = ler_transacoes_csv(caminho, "cartao", "cartao")
        self.assertEqual(transacoes[0].parcela, "3/12")

    def test_linha_ilegivel_vira_aviso_e_nao_derruba(self):
        caminho = self.escrever(
            "extrato.csv",
            "Data;Descricao;Valor\n05/03/2026;OK;100,00\nontem;RUIM;50,00\n",
        )
        transacoes, avisos = ler_transacoes_csv(caminho, "conta")
        self.assertEqual(len(transacoes), 1)
        self.assertTrue(any("ignorada" in aviso for aviso in avisos))

    def test_sem_coluna_de_data_avisa(self):
        caminho = self.escrever("estranho.csv", "a;b\n1;2\n")
        transacoes, avisos = ler_transacoes_csv(caminho, "conta")
        self.assertEqual(transacoes, [])
        self.assertTrue(avisos)


class TestOfx(BaseArquivo):
    def test_leitura_de_ofx(self):
        caminho = self.escrever(
            "cartao.ofx",
            "<OFX><BANKTRANLIST>"
            "<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20260305<TRNAMT>-32.40"
            "<FITID>abc123<MEMO>UBER TRIP</STMTTRN>"
            "</BANKTRANLIST></OFX>",
        )
        transacoes, _ = ler_transacoes_ofx(caminho, "cartao", "cartao")
        self.assertEqual(len(transacoes), 1)
        self.assertEqual(transacoes[0].valor, Decimal("-32.40"))
        self.assertEqual(transacoes[0].data, para_data("2026-03-05"))
        self.assertEqual(transacoes[0].identificador, "abc123")


class TestPosicoes(BaseArquivo):
    def test_investimentos_com_percentual(self):
        caminho = self.escrever(
            "investimentos.csv",
            "Nome;Classe;Valor aplicado;Valor atual;Rentabilidade;Liquidez\n"
            "CDB;renda_fixa;28000,00;31450,00;10,4%;0\n",
        )
        posicoes, _ = ler_investimentos(caminho)
        self.assertEqual(len(posicoes), 1)
        self.assertAlmostEqual(posicoes[0].rendimento_ano, 0.104)
        self.assertEqual(posicoes[0].liquidez_dias, 0)
        self.assertEqual(posicoes[0].lucro, Decimal("3450.00"))

    def test_dividas_com_juros_mensais(self):
        caminho = self.escrever(
            "dividas.csv",
            "Nome;Saldo devedor;Juros mes\nRotativo;4200,00;13,5%\n",
        )
        dividas, _ = ler_dividas(caminho)
        self.assertAlmostEqual(dividas[0].juros_mes, 0.135)
        self.assertGreater(dividas[0].custo_anual, Decimal("14000"))


class TestPasta(BaseArquivo):
    def test_papel_do_arquivo_vem_do_nome(self):
        self.escrever("extrato-conta.csv", "Data;Descricao;Valor\n05/03/2026;SALARIO;9000,00\n")
        # Fatura com gasto positivo: a ingestao precisa inverter o sinal.
        self.escrever("fatura-cartao.csv", "date,title,amount\n2026-03-06,IFOOD,45.00\n2026-03-07,UBER,20.00\n")
        self.escrever("investimentos.csv", "Nome;Classe;Valor atual\nCDB;renda_fixa;1000,00\n")
        self.escrever("dividas.csv", "Nome;Saldo devedor;Juros mes\nRotativo;500,00;10%\n")

        carteira = carregar_pasta(self.pasta)
        self.assertEqual(len(carteira.investimentos), 1)
        self.assertEqual(len(carteira.dividas), 1)
        cartao = [t for t in carteira.transacoes if t.tipo_origem == "cartao"]
        self.assertEqual(len(cartao), 2)
        self.assertTrue(all(t.saida for t in cartao))

    def test_pasta_inexistente_avisa_sem_quebrar(self):
        carteira = carregar_pasta(self.pasta / "nao-existe")
        self.assertEqual(carteira.transacoes, [])
        self.assertTrue(carteira.avisos)


class TestDeduplicacao(unittest.TestCase):
    def test_lancamento_repetido_entre_arquivos_e_unificado(self):
        base = dict(data=para_data("2026-03-05"), descricao="IFOOD", valor=Decimal("-45"), origem="cartao")
        avisos: list[str] = []
        unicas = deduplicar([Transacao(**base), Transacao(**base)], avisos)
        self.assertEqual(len(unicas), 1)
        self.assertTrue(avisos)

    def test_valores_diferentes_no_mesmo_dia_sao_mantidos(self):
        avisos: list[str] = []
        unicas = deduplicar(
            [
                Transacao(data=para_data("2026-03-05"), descricao="IFOOD", valor=Decimal("-45"), origem="c"),
                Transacao(data=para_data("2026-03-05"), descricao="IFOOD", valor=Decimal("-52"), origem="c"),
            ],
            avisos,
        )
        self.assertEqual(len(unicas), 2)


if __name__ == "__main__":
    unittest.main()
