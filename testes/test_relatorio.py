"""Geracao do relatorio em texto e em HTML."""

import html.parser
import re
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from financas.analise import analisar
from financas.categorias import Classificador
from financas.cli import main
from financas.exemplo import gerar
from financas.ingestao import carregar_pasta
from financas.modelos import Carteira, Investimento, Transacao
from financas.projecao import projetar
from financas.relatorio import montar_texto
from financas.relatorio_html import montar_html
from financas.vazamentos import encontrar_vazamentos, total_recuperavel


class ChecadorHtml(html.parser.HTMLParser):
    """Confere que toda tag aberta e fechada na ordem certa."""

    VAZIAS = {"br", "img", "input", "link", "meta", "hr",
              "circle", "line", "path", "rect", "use", "polyline"}

    def __init__(self):
        super().__init__()
        self.pilha: list[str] = []
        self.erros: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag not in self.VAZIAS:
            self.pilha.append(tag)

    def handle_endtag(self, tag):
        if tag in self.VAZIAS:
            return
        if not self.pilha:
            self.erros.append(f"</{tag}> sem abertura")
        elif self.pilha[-1] != tag:
            self.erros.append(f"</{tag}> fecha <{self.pilha[-1]}>")
        else:
            self.pilha.pop()


def carteira_de_teste() -> Carteira:
    transacoes = []
    for mes in range(1, 7):
        transacoes += [
            Transacao(data=date(2026, mes, 5), descricao="PRO LABORE", valor=Decimal("10000"), origem="conta"),
            Transacao(data=date(2026, mes, 6), descricao="ALUGUEL", valor=Decimal("-2500"), origem="conta"),
            Transacao(data=date(2026, mes, 10), descricao="NETFLIX.COM", valor=Decimal("-44.90"), origem="cartao"),
            Transacao(data=date(2026, mes, 20), descricao="IFOOD *IFOOD", valor=Decimal("-900"), origem="cartao"),
        ]
    carteira = Carteira(
        transacoes=transacoes,
        investimentos=[Investimento(nome="CDB", classe="renda_fixa", valor_atual=Decimal("80000"))],
    )
    Classificador().classificar(carteira.transacoes)
    return carteira


class TestRelatorios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.analise = analisar(carteira_de_teste())
        cls.vazamentos = encontrar_vazamentos(cls.analise)
        cls.projecao = projetar(cls.analise, recuperavel_ano=total_recuperavel(cls.vazamentos))
        cls.texto = montar_texto(cls.analise, cls.vazamentos, cls.projecao)
        cls.pagina = montar_html(cls.analise, cls.vazamentos, cls.projecao)

    def test_texto_traz_as_secoes_principais(self):
        for secao in ("RAIO-X DAS SUAS FINANÇAS", "PARA ONDE O DINHEIRO ESTÁ INDO",
                      "ONDE VOCÊ ESTÁ PERDENDO DINHEIRO", "EM QUANTO TEMPO O DINHEIRO MULTIPLICA"):
            self.assertIn(secao, self.texto)

    def test_texto_usa_moeda_brasileira(self):
        self.assertIn("R$ 10.000,00", self.texto)

    def test_html_e_bem_formado(self):
        checador = ChecadorHtml()
        checador.feed(self.pagina)
        self.assertEqual(checador.erros, [])
        self.assertEqual(checador.pilha, [])

    def test_html_tem_titulo_e_e_autocontido(self):
        self.assertIn("<title>", self.pagina)
        # A unica origem externa permitida e o Google Fonts.
        externos = re.findall(r'(?:src|href)="(https?://[^"]+)"', self.pagina)
        for url in externos:
            self.assertTrue(url.startswith("https://fonts.g"), f"origem externa inesperada: {url}")

    def test_html_define_os_dois_temas(self):
        self.assertIn("prefers-color-scheme: dark", self.pagina)
        self.assertIn(':root[data-theme="dark"]', self.pagina)
        self.assertIn("background: var(--ground)", self.pagina)

    def test_html_escapa_conteudo_vindo_do_extrato(self):
        carteira = carteira_de_teste()
        carteira.transacoes[0].descricao = '<script>alert("x")</script>'
        Classificador().classificar(carteira.transacoes)
        analise = analisar(carteira)
        pagina = montar_html(analise, encontrar_vazamentos(analise), projetar(analise))
        self.assertNotIn("<script>alert", pagina)

    def test_carteira_vazia_gera_relatorio_sem_quebrar(self):
        analise = analisar(Carteira())
        projecao = projetar(analise)
        self.assertIn("RAIO-X", montar_texto(analise, [], projecao))
        checador = ChecadorHtml()
        checador.feed(montar_html(analise, [], projecao))
        self.assertEqual(checador.erros, [])


class TestFimAFim(unittest.TestCase):
    def test_exemplo_e_analise_completa(self):
        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / "dados"
            arquivos = gerar(destino, semente=7, referencia=date(2026, 8, 28))
            self.assertEqual(len(arquivos), 5)

            carteira = carregar_pasta(destino)
            self.assertGreater(len(carteira.transacoes), 300)
            self.assertGreater(len(carteira.investimentos), 3)
            self.assertGreater(len(carteira.dividas), 2)

            Classificador().classificar(carteira.transacoes)
            analise = analisar(carteira)
            self.assertEqual(analise.n_meses, 6)
            # A fatura do cartao chega com gasto positivo e precisa ter sido invertida.
            cartao = [t for t in carteira.transacoes if t.tipo_origem == "cartao"]
            self.assertGreater(sum(1 for t in cartao if t.saida), len(cartao) * 0.9)

            vazamentos = encontrar_vazamentos(analise)
            chaves = {v.chave for v in vazamentos}
            self.assertIn("juros_tarifas", chaves)
            self.assertIn("assinaturas", chaves)
            self.assertIn("assinaturas_sobrepostas", chaves)
            self.assertIn("dividas_caras", chaves)

            projecao = projetar(analise, recuperavel_ano=total_recuperavel(vazamentos))
            self.assertIsNotNone(projecao.base.meses_para_triplicar)

    def test_cli_gera_html(self):
        with tempfile.TemporaryDirectory() as pasta:
            base = Path(pasta)
            self.assertEqual(main(["exemplo", "--pasta", str(base / "dados")]), 0)
            saida = base / "relatorio.html"
            codigo = main(["analisar", "--pasta", str(base / "dados"),
                           "--html", str(saida), "--silencioso"])
            self.assertEqual(codigo, 0)
            self.assertTrue(saida.exists())
            self.assertGreater(saida.stat().st_size, 10_000)

    def test_cli_com_pasta_vazia_retorna_erro(self):
        with tempfile.TemporaryDirectory() as pasta:
            self.assertEqual(main(["analisar", "--pasta", str(Path(pasta) / "vazia"), "--silencioso"]), 1)


if __name__ == "__main__":
    unittest.main()
