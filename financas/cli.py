"""Linha de comando da ferramenta."""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal
from pathlib import Path

from . import __version__
from .analise import analisar
from .categorias import Classificador
from .exemplo import gerar as gerar_exemplo
from .ingestao import carregar_pasta
from .projecao import projetar
from .relatorio import montar_texto
from .relatorio_html import montar_html
from .vazamentos import encontrar_vazamentos, total_recuperavel


def _argumentos(argv: list[str] | None = None) -> argparse.Namespace:
    analisador = argparse.ArgumentParser(
        prog="financas",
        description="Lê seus extratos, faturas e investimentos, mostra para onde o dinheiro vai, "
                    "onde ele está vazando e em quanto tempo o patrimônio multiplica. "
                    "Roda inteiramente offline.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "exemplos:\n"
            "  python -m financas exemplo --pasta dados\n"
            "  python -m financas analisar --pasta dados\n"
            "  python -m financas analisar --pasta dados --html relatorio.html\n"
            "  python -m financas analisar --pasta dados --taxa 0.11 --inflacao 0.045\n"
        ),
    )
    analisador.add_argument("--versao", action="version", version=f"financas {__version__}")
    sub = analisador.add_subparsers(dest="comando", required=True)

    analise = sub.add_parser("analisar", help="lê a pasta de dados e gera o relatório")
    analise.add_argument("--pasta", type=Path, default=Path("dados"),
                         help="pasta com os extratos, faturas e planilhas (padrão: dados)")
    analise.add_argument("--html", type=Path, default=None,
                         help="além do terminal, grava um relatório HTML nesse caminho")
    analise.add_argument("--regras", type=Path, default=None,
                         help="arquivo JSON com regras de categoria suas, aplicadas antes das padrão")
    analise.add_argument("--taxa", type=float, default=0.10,
                         help="rentabilidade nominal anual esperada dos investimentos (padrão: 0.10)")
    analise.add_argument("--inflacao", type=float, default=0.045,
                         help="inflação anual esperada, usada para trazer a projeção a valor real (padrão: 0.045)")
    analise.add_argument("--retirada", type=float, default=0.04,
                         help="taxa de retirada anual segura para calcular independência (padrão: 0.04)")
    analise.add_argument("--cartao-invertido", dest="cartao_invertido", action="store_true",
                         help="força a inversão de sinal das faturas de cartão")
    analise.add_argument("--cartao-normal", dest="cartao_normal", action="store_true",
                         help="mantém o sinal das faturas como está no arquivo")
    analise.add_argument("--silencioso", action="store_true",
                         help="não imprime o relatório no terminal (útil com --html)")

    exemplo = sub.add_parser("exemplo", help="cria uma pasta com dados fictícios para testar")
    exemplo.add_argument("--pasta", type=Path, default=Path("dados"),
                         help="onde gravar os arquivos de exemplo (padrão: dados)")
    exemplo.add_argument("--semente", type=int, default=7, help="semente aleatória (padrão: 7)")

    return analisador.parse_args(argv)


def _rodar_analise(args: argparse.Namespace) -> int:
    invertido = None
    if args.cartao_invertido:
        invertido = True
    elif args.cartao_normal:
        invertido = False

    carteira = carregar_pasta(args.pasta, moeda_cartao_invertida=invertido)
    if not carteira.transacoes and not carteira.investimentos:
        print(f"Nada foi lido de {args.pasta}.", file=sys.stderr)
        for aviso in carteira.avisos:
            print(f"  - {aviso}", file=sys.stderr)
        print("\nDica: rode 'python -m financas exemplo' para ver o formato esperado.", file=sys.stderr)
        return 1

    classificador = Classificador.com_arquivo(args.regras)
    for categoria, padrao, erro in classificador.regras_invalidas:
        carteira.avisos.append(f"regra ignorada ({categoria} -> {padrao!r}): {erro}")
    classificador.classificar(carteira.transacoes)

    analise = analisar(carteira)
    vazamentos = encontrar_vazamentos(analise, taxa_referencia=args.taxa)
    projecao = projetar(
        analise,
        recuperavel_ano=total_recuperavel(vazamentos),
        taxa_ano_nominal=args.taxa,
        inflacao_ano=args.inflacao,
        taxa_retirada=args.retirada,
    )

    if not args.silencioso:
        print(montar_texto(analise, vazamentos, projecao))

    if args.html:
        args.html.parent.mkdir(parents=True, exist_ok=True)
        args.html.write_text(montar_html(analise, vazamentos, projecao), encoding="utf-8")
        print(f"\nRelatório HTML gravado em {args.html}")

    return 0


def main(argv: list[str] | None = None) -> int:
    args = _argumentos(argv)
    if args.comando == "exemplo":
        arquivos = gerar_exemplo(args.pasta, semente=args.semente)
        print(f"Dados de exemplo criados em {args.pasta}:")
        for arquivo in arquivos:
            print(f"  - {arquivo.name}")
        print(f"\nAgora rode: python -m financas analisar --pasta {args.pasta}")
        return 0
    return _rodar_analise(args)


if __name__ == "__main__":
    raise SystemExit(main())
