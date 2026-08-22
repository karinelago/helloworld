"""Gera uma pasta de dados de exemplo para experimentar a ferramenta.

Os arquivos imitam exports reais: um extrato de conta em CSV com ponto e
virgula, uma fatura de cartao com gasto positivo, um OFX e planilhas de
investimento e divida.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

RENDA_BASE = 15200
MESES_GERADOS = 6

FIXOS_CONTA = [
    ("Aluguel apartamento", 2350, 5),
    ("Condominio Ed Aurora", 620, 8),
    ("Enel energia eletrica", 180, 12),
    ("Sabesp agua", 78, 12),
    ("Vivo Fibra internet 500MB", 119, 15),
    ("Unimed plano de saude", 640, 10),
    ("Tarifa mensal pacote de servicos", 34.9, 6),
    ("Aplicacao CDB Liquidez Diaria", 800, 6),
]

ASSINATURAS_CARTAO = [
    ("NETFLIX.COM", 44.90),
    ("SPOTIFY", 21.90),
    ("DISNEY PLUS", 33.90),
    ("HBO MAX", 29.90),
    ("AMAZON PRIME", 19.90),
    ("APPLE.COM/BILL ICLOUD", 12.90),
    ("GOOGLE ONE STORAGE", 9.99),
    ("SMART FIT ACADEMIA", 129.90),
    ("GYMPASS", 99.90),
    ("CANVA PRO", 34.90),
    ("CHATGPT SUBSCRIPTION", 109.90),
    ("ADOBE CREATIVE CLOUD", 189.00),
]

VARIAVEIS_CARTAO = [
    ("IFOOD *IFOOD", 38, 145, 11),
    ("RAPPI RESTAURANTE", 42, 120, 4),
    ("UBER *TRIP", 14, 62, 12),
    ("99 *99POP", 12, 48, 5),
    ("PAO DE ACUCAR", 95, 380, 4),
    ("ASSAI ATACADISTA", 180, 520, 2),
    ("DROGARIA SAO PAULO", 25, 180, 3),
    ("AMAZON.COM.BR", 45, 320, 3),
    ("MERCADO LIVRE", 30, 280, 3),
    ("SHOPEE", 22, 90, 4),
    ("POSTO IPIRANGA", 120, 260, 3),
    ("STARBUCKS", 18, 42, 4),
    ("RESTAURANTE FASANO", 180, 420, 1),
    ("CINEMARK", 40, 90, 1),
    ("RENNER", 90, 350, 1),
    ("BOTICARIO", 60, 180, 1),
    ("PETZ", 80, 220, 1),
]

PARCELADOS = [
    ("NOTEBOOK DELL INSPIRON", 583.25, 12, 3),
    ("SOFA MOBLY 3 LUGARES", 249.90, 10, 5),
]


def _dia_util(ano: int, mes: int, dia: int) -> date:
    dia = min(dia, 28)
    return date(ano, mes, dia)


def _meses(quantidade: int, fim: date) -> list[tuple[int, int]]:
    lista = []
    ano, mes = fim.year, fim.month
    for _ in range(quantidade):
        lista.append((ano, mes))
        mes -= 1
        if mes == 0:
            mes, ano = 12, ano - 1
    return list(reversed(lista))


def gerar(destino: Path, semente: int = 7, referencia: date | None = None) -> list[Path]:
    """Escreve os arquivos de exemplo em `destino` e devolve a lista criada."""
    random.seed(semente)
    destino.mkdir(parents=True, exist_ok=True)
    fim = referencia or date.today()
    meses = _meses(MESES_GERADOS, fim)

    # --- Extrato da conta corrente (CSV pt-BR, separador ;) -----------
    linhas_conta: list[list[str]] = []
    for indice, (ano, mes) in enumerate(meses):
        salario = RENDA_BASE + indice * 120 + random.randint(-200, 300)
        linhas_conta.append([_dia_util(ano, mes, 5).strftime("%d/%m/%Y"), "PRO LABORE EMPRESA LTDA", f"{salario:.2f}".replace(".", ","), "C"])
        if indice % 2 == 0:
            extra = random.randint(1400, 3200)
            linhas_conta.append([_dia_util(ano, mes, 18).strftime("%d/%m/%Y"), "PIX RECEBIDO CONSULTORIA", f"{extra:.2f}".replace(".", ","), "C"])
        for descricao, valor, dia in FIXOS_CONTA:
            oscilacao = random.uniform(0.94, 1.10) if descricao.startswith(("Enel", "Sabesp")) else 1.0
            linhas_conta.append([
                _dia_util(ano, mes, dia).strftime("%d/%m/%Y"),
                descricao,
                f"{valor * oscilacao:.2f}".replace(".", ","),
                "D",
            ])
        linhas_conta.append([_dia_util(ano, mes, 20).strftime("%d/%m/%Y"), "SAQUE BANCO24HORAS", f"{random.choice([200, 300, 400]):.2f}".replace(".", ","), "D"])
        linhas_conta.append([_dia_util(ano, mes, 22).strftime("%d/%m/%Y"), "DARF IRPF CARNE LEAO", f"{random.randint(380, 620):.2f}".replace(".", ","), "D"])
        linhas_conta.append([_dia_util(ano, mes, 15).strftime("%d/%m/%Y"), "PAGAMENTO DE FATURA CARTAO NUBANK", f"{random.randint(8200, 9800):.2f}".replace(".", ","), "D"])
        if indice >= 3:
            linhas_conta.append([_dia_util(ano, mes, 16).strftime("%d/%m/%Y"), "JUROS CHEQUE ESPECIAL", f"{random.randint(90, 210):.2f}".replace(".", ","), "D"])

    caminho_conta = destino / "extrato-conta-corrente.csv"
    with caminho_conta.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["Extrato de conta corrente"])
        escritor.writerow(["Agencia 0001 - Conta 12345-6"])
        escritor.writerow([])
        escritor.writerow(["Data", "Historico", "Valor", "Tipo"])
        escritor.writerows(sorted(linhas_conta, key=lambda l: l[0][6:] + l[0][3:5] + l[0][:2]))

    # --- Fatura do cartao (CSV en-US, gasto positivo) ------------------
    linhas_cartao: list[list[str]] = []
    for indice, (ano, mes) in enumerate(meses):
        for nome, valor in ASSINATURAS_CARTAO:
            # Reajuste no meio do periodo, como acontece de verdade.
            reajuste = 1.22 if (nome == "NETFLIX.COM" and indice >= 3) else 1.0
            linhas_cartao.append([
                _dia_util(ano, mes, random.randint(2, 26)).strftime("%Y-%m-%d"),
                nome,
                f"{valor * reajuste:.2f}",
            ])
        for nome, minimo, maximo, frequencia in VARIAVEIS_CARTAO:
            for _ in range(random.randint(max(frequencia - 2, 1), frequencia + 2)):
                crescimento = 1 + 0.05 * indice if nome.startswith(("IFOOD", "RAPPI")) else 1.0
                linhas_cartao.append([
                    _dia_util(ano, mes, random.randint(1, 28)).strftime("%Y-%m-%d"),
                    f"{nome} SAO PAULO",
                    f"{random.uniform(minimo, maximo) * crescimento:.2f}",
                ])
        for nome, valor, total, inicio in PARCELADOS:
            numero = indice - inicio + total
            if 1 <= numero <= total and indice >= inicio - total + 1:
                parcela = indice - (inicio - 1) + 1
                if 1 <= parcela <= total:
                    linhas_cartao.append([
                        _dia_util(ano, mes, 9).strftime("%Y-%m-%d"),
                        f"{nome} {parcela:02d}/{total:02d}",
                        f"{valor:.2f}",
                    ])
        if indice >= 3:
            linhas_cartao.append([_dia_util(ano, mes, 15).strftime("%Y-%m-%d"), "JUROS ROTATIVO CARTAO", f"{random.uniform(180, 340):.2f}"])
            linhas_cartao.append([_dia_util(ano, mes, 15).strftime("%Y-%m-%d"), "IOF SOBRE ROTATIVO", f"{random.uniform(12, 28):.2f}"])
        linhas_cartao.append([_dia_util(ano, mes, 3).strftime("%Y-%m-%d"), "ANUIDADE CARTAO PARCELA", "49.90"])

    caminho_cartao = destino / "fatura-cartao-nubank.csv"
    with caminho_cartao.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo)
        escritor.writerow(["date", "title", "amount"])
        escritor.writerows(sorted(linhas_cartao))

    # --- Segundo cartao em OFX ----------------------------------------
    blocos = []
    for ano, mes in meses[-3:]:
        for dia, descricao, valor in [
            (7, "UBER TRIP", -32.40),
            (11, "IFOOD IFOOD", -78.20),
            (19, "POSTO SHELL", -210.00),
            (24, "MERCADO LIVRE", -156.90),
        ]:
            blocos.append(
                f"<STMTTRN><TRNTYPE>DEBIT<DTPOSTED>{_dia_util(ano, mes, dia).strftime('%Y%m%d')}"
                f"<TRNAMT>{valor:.2f}<FITID>{ano}{mes:02d}{dia:02d}{abs(int(valor * 100))}"
                f"<MEMO>{descricao}</STMTTRN>"
            )
    caminho_ofx = destino / "cartao-inter.ofx"
    caminho_ofx.write_text(
        "OFXHEADER:100\nDATA:OFXSGML\n\n<OFX><CREDITCARDMSGSRSV1><CCSTMTTRNRS><CCSTMTRS>"
        "<CURDEF>BRL<BANKTRANLIST>" + "".join(blocos) +
        "</BANKTRANLIST></CCSTMTRS></CCSTMTTRNRS></CREDITCARDMSGSRSV1></OFX>",
        encoding="utf-8",
    )

    # --- Investimentos -------------------------------------------------
    caminho_investimentos = destino / "investimentos.csv"
    with caminho_investimentos.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["Nome", "Classe", "Instituicao", "Valor aplicado", "Valor atual", "Rentabilidade", "Liquidez"])
        escritor.writerows([
            ["CDB Liquidez Diaria 102% CDI", "renda_fixa", "Banco Inter", "28000,00", "31450,00", "10,4%", "0"],
            ["Tesouro Selic 2029", "renda_fixa", "Corretora XP", "15000,00", "16820,00", "10,1%", "1"],
            ["Poupanca", "poupanca", "Banco do Brasil", "12000,00", "12530,00", "6,2%", "0"],
            ["Conta corrente parada", "caixa", "Banco do Brasil", "8400,00", "8400,00", "0%", "0"],
            ["Fundo Multimercado Alpha", "fundos", "Corretora XP", "10000,00", "9450,00", "-5,5%", "30"],
            ["Carteira de acoes B3", "acoes", "Corretora XP", "18000,00", "21300,00", "18,3%", "2"],
            ["Bitcoin", "cripto", "Mercado Bitcoin", "4000,00", "6900,00", "72,5%", "0"],
        ])

    # --- Dividas --------------------------------------------------------
    caminho_dividas = destino / "dividas.csv"
    with caminho_dividas.open("w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["Nome", "Saldo devedor", "Juros mes", "Parcela mensal", "Parcelas restantes"])
        escritor.writerows([
            ["Rotativo cartao Nubank", "4200,00", "13,5%", "0", ""],
            ["Cheque especial", "1800,00", "8,2%", "0", ""],
            ["Financiamento notebook", "4082,75", "2,1%", "583,25", "7"],
        ])

    return [caminho_conta, caminho_cartao, caminho_ofx, caminho_investimentos, caminho_dividas]
