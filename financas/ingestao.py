"""Leitura de extratos, faturas e posicoes de investimento.

Aceita CSV (qualquer separador e codificacao usual), OFX/OFC dos bancos e
JSON. As colunas sao descobertas pelo cabecalho, entao o mesmo codigo le
Nubank, Itau, Bradesco, Inter, C6, BB, Santander e planilhas montadas a mao.
"""

from __future__ import annotations

import csv
import io
import json
import re
from decimal import Decimal
from pathlib import Path
from typing import Iterable, Optional

from .modelos import Carteira, Divida, Investimento, Transacao
from .utils import ErroDeLeitura, normalizar, para_data, para_decimal

CODIFICACOES = ("utf-8-sig", "utf-8", "latin-1")

# Sinonimos de cabecalho encontrados nos exports dos bancos brasileiros.
COLUNAS_DATA = (
    "data", "date", "data lancamento", "data do lancamento", "data da compra",
    "data mov", "data movimentacao", "data de movimentacao", "dt", "data operacao",
    "data transacao", "data compra", "data de vencimento", "data efetiva",
)
COLUNAS_DESCRICAO = (
    "descricao", "description", "historico", "lancamento", "detalhes", "titulo", "title",
    "estabelecimento", "memo", "descricao da operacao", "movimentacao",
    "descricao lancamento", "nome", "beneficiario", "razao social",
)
COLUNAS_VALOR = (
    "valor", "amount", "value", "quantia", "valor r", "valor brl", "montante",
    "valor da compra", "valor lancamento", "valor em r", "vlr",
)
COLUNAS_ENTRADA = ("credito", "entrada", "receita", "credit", "valor credito", "recebido")
COLUNAS_SAIDA = ("debito", "saida", "despesa", "debit", "valor debito", "pago")
COLUNAS_TIPO = ("tipo", "tipo lancamento", "natureza", "d c", "dc", "tipo de transacao")
COLUNAS_SALDO = ("saldo", "balance", "saldo apos", "saldo atual")
COLUNAS_ID = ("id", "identificador", "codigo", "transaction id", "fitid")
COLUNAS_PARCELA = ("parcela", "parcelas", "installment")
COLUNAS_CATEGORIA = ("categoria", "category", "classificacao")

# Colunas de arquivos de investimento.
COLUNAS_CLASSE = ("classe", "tipo", "categoria", "class", "produto")
COLUNAS_INSTITUICAO = ("instituicao", "corretora", "banco", "broker", "custodiante")
COLUNAS_APLICADO = ("valor aplicado", "aplicado", "custo", "valor investido", "aporte", "preco medio total")
COLUNAS_ATUAL = ("valor atual", "saldo", "posicao", "valor bruto", "valor", "montante", "saldo bruto")
COLUNAS_RENDIMENTO = ("rentabilidade", "rendimento", "rentabilidade ano", "taxa", "rentabilidade a a")
COLUNAS_LIQUIDEZ = ("liquidez", "liquidez dias", "resgate", "carencia")

RE_PARCELA = re.compile(r"\b(\d{1,2})\s*(?:/|de)\s*(\d{1,2})\b")


def _ler_texto(caminho: Path) -> str:
    """Le o arquivo tentando as codificacoes usuais de export bancario."""
    dados = caminho.read_bytes()
    for codificacao in CODIFICACOES:
        try:
            return dados.decode(codificacao)
        except UnicodeDecodeError:
            continue
    return dados.decode("utf-8", errors="replace")


def _achar_cabecalho(linhas: list[str]) -> int:
    """Descobre a linha de cabecalho, pulando preambulos do banco.

    Varios bancos escrevem nome do titular, agencia e periodo antes da
    tabela; a linha de cabecalho e a primeira que cita uma coluna de data
    junto com valor ou descricao.
    """
    for indice, linha in enumerate(linhas[:30]):
        alvo = normalizar(linha)
        tem_data = any(nome in alvo for nome in ("data", "date"))
        tem_valor = any(nome in alvo for nome in ("valor", "amount", "credito", "debito", "value"))
        tem_desc = any(nome in alvo for nome in ("descricao", "historico", "lancamento", "estabelecimento", "memo", "title"))
        if tem_data and (tem_valor or tem_desc):
            return indice
    return 0


def _detectar_separador(amostra: str) -> str:
    try:
        return csv.Sniffer().sniff(amostra, delimiters=";,\t|").delimiter
    except csv.Error:
        # Sem sniff confiavel: escolhe o separador mais frequente.
        contagens = {sep: amostra.count(sep) for sep in ";,\t|"}
        melhor = max(contagens, key=contagens.get)
        return melhor if contagens[melhor] else ","


def _mapear(cabecalhos: list[str], candidatos: Iterable[str]) -> Optional[str]:
    """Encontra o cabecalho real que corresponde a um dos sinonimos."""
    normalizados = {normalizar(c).replace("$", "").replace(".", "").strip(): c for c in cabecalhos}
    for candidato in candidatos:
        if candidato in normalizados:
            return normalizados[candidato]
    # Correspondencia por prefixo/contencao, para "valor (R$)" e afins.
    for chave, original in normalizados.items():
        for candidato in candidatos:
            if chave.startswith(candidato) or candidato in chave:
                return original
    return None


def _linhas_csv(caminho: Path) -> tuple[list[dict], list[str]]:
    """Devolve as linhas do CSV como dicionarios e a lista de cabecalhos."""
    texto = _ler_texto(caminho)
    linhas = texto.splitlines()
    if not linhas:
        return [], []
    inicio = _achar_cabecalho(linhas)
    corpo = "\n".join(linhas[inicio:])
    separador = _detectar_separador("\n".join(linhas[inicio:inicio + 10]))
    leitor = csv.DictReader(io.StringIO(corpo), delimiter=separador)
    cabecalhos = [c for c in (leitor.fieldnames or []) if c is not None]
    registros = [linha for linha in leitor if any((v or "").strip() for v in linha.values() if v is not None)]
    return registros, cabecalhos


def _valor_da_linha(linha: dict, col_valor, col_entrada, col_saida, col_tipo) -> Optional[Decimal]:
    """Extrai o valor assinado da linha, cobrindo os tres layouts comuns."""
    if col_entrada or col_saida:
        entrada = para_decimal(linha.get(col_entrada, "")) if col_entrada else Decimal("0")
        saida = para_decimal(linha.get(col_saida, "")) if col_saida else Decimal("0")
        if entrada or saida:
            return abs(entrada) - abs(saida)

    if not col_valor:
        return None

    bruto = (linha.get(col_valor) or "").strip()
    if not bruto:
        return None
    valor = para_decimal(bruto)

    if col_tipo:
        tipo = normalizar(linha.get(col_tipo, ""))
        if tipo:
            negativo = any(
                marca in tipo
                for marca in ("debito", "saida", "despesa", "pagamento", "compra", "saque", "d")
            ) and not any(marca in tipo for marca in ("credito", "entrada", "receita", "deposito"))
            if negativo and valor > 0:
                valor = -valor
            elif not negativo and any(m in tipo for m in ("credito", "entrada", "receita", "deposito")) and valor < 0:
                valor = abs(valor)
    return valor


def _parcela_de(linha: dict, col_parcela: Optional[str], descricao: str) -> Optional[str]:
    if col_parcela:
        bruto = (linha.get(col_parcela) or "").strip()
        if bruto:
            achado = RE_PARCELA.search(bruto)
            return f"{int(achado.group(1))}/{int(achado.group(2))}" if achado else bruto
    achado = RE_PARCELA.search(descricao)
    if achado and int(achado.group(2)) > 1 and int(achado.group(1)) <= int(achado.group(2)):
        return f"{int(achado.group(1))}/{int(achado.group(2))}"
    return None


def ler_transacoes_csv(caminho: Path, origem: str, tipo_origem: str = "conta") -> tuple[list[Transacao], list[str]]:
    """Le um CSV de extrato ou fatura."""
    registros, cabecalhos = _linhas_csv(caminho)
    avisos: list[str] = []
    if not registros:
        return [], [f"{caminho.name}: nenhuma linha de dados encontrada"]

    col_data = _mapear(cabecalhos, COLUNAS_DATA)
    col_desc = _mapear(cabecalhos, COLUNAS_DESCRICAO)
    col_valor = _mapear(cabecalhos, COLUNAS_VALOR)
    col_entrada = _mapear(cabecalhos, COLUNAS_ENTRADA)
    col_saida = _mapear(cabecalhos, COLUNAS_SAIDA)
    col_tipo = _mapear(cabecalhos, COLUNAS_TIPO)
    col_id = _mapear(cabecalhos, COLUNAS_ID)
    col_parcela = _mapear(cabecalhos, COLUNAS_PARCELA)
    col_categoria = _mapear(cabecalhos, COLUNAS_CATEGORIA)

    if not col_data:
        return [], [f"{caminho.name}: não achei a coluna de data (cabeçalhos: {', '.join(cabecalhos[:8])})"]
    if not (col_valor or col_entrada or col_saida):
        return [], [f"{caminho.name}: não achei a coluna de valor (cabeçalhos: {', '.join(cabecalhos[:8])})"]

    # A coluna de saldo nao pode ser confundida com a de valor.
    col_saldo = _mapear(cabecalhos, COLUNAS_SALDO)
    if col_valor and col_saldo and col_valor == col_saldo:
        col_valor = None

    transacoes: list[Transacao] = []
    descartadas = 0
    for numero, linha in enumerate(registros, start=2):
        try:
            data = para_data(linha.get(col_data, ""))
        except ErroDeLeitura:
            descartadas += 1
            continue

        valor = _valor_da_linha(linha, col_valor, col_entrada, col_saida, col_tipo)
        if valor is None:
            descartadas += 1
            continue

        descricao = (linha.get(col_desc) or "").strip() if col_desc else ""
        if not descricao:
            descricao = "lançamento sem descrição"

        transacoes.append(
            Transacao(
                data=data,
                descricao=descricao,
                valor=valor,
                origem=origem,
                tipo_origem=tipo_origem,
                parcela=_parcela_de(linha, col_parcela, descricao),
                identificador=(linha.get(col_id) or "").strip() if col_id else "",
                categoria=normalizar(linha.get(col_categoria, "")).replace(" ", "_") if col_categoria and linha.get(col_categoria) else "nao_classificado",
            )
        )

    if descartadas:
        avisos.append(f"{caminho.name}: {descartadas} linha(s) ignorada(s) por data ou valor ilegível")
    return transacoes, avisos


def ler_transacoes_ofx(caminho: Path, origem: str, tipo_origem: str = "conta") -> tuple[list[Transacao], list[str]]:
    """Le OFX/OFC (o 'extrato para o gerenciador financeiro' dos bancos)."""
    texto = _ler_texto(caminho)
    blocos = re.findall(r"<STMTTRN>(.*?)</STMTTRN>", texto, flags=re.DOTALL | re.IGNORECASE)
    if not blocos:
        return [], [f"{caminho.name}: nenhuma transação <STMTTRN> encontrada"]

    def etiqueta(bloco: str, nome: str) -> str:
        achado = re.search(rf"<{nome}>([^<\r\n]*)", bloco, flags=re.IGNORECASE)
        return achado.group(1).strip() if achado else ""

    transacoes: list[Transacao] = []
    avisos: list[str] = []
    for bloco in blocos:
        bruto_data = etiqueta(bloco, "DTPOSTED")[:8]
        try:
            data = para_data(bruto_data)
        except ErroDeLeitura:
            continue
        descricao = etiqueta(bloco, "MEMO") or etiqueta(bloco, "NAME") or "lançamento sem descrição"
        valor = para_decimal(etiqueta(bloco, "TRNAMT"))
        transacoes.append(
            Transacao(
                data=data,
                descricao=descricao,
                valor=valor,
                origem=origem,
                tipo_origem=tipo_origem,
                parcela=_parcela_de({}, None, descricao),
                identificador=etiqueta(bloco, "FITID"),
            )
        )
    return transacoes, avisos


def _corrigir_sinal_cartao(transacoes: list[Transacao], origem: str) -> list[str]:
    """Inverte o sinal quando a fatura exporta gasto como valor positivo.

    Em fatura de cartao a maioria das linhas e gasto. Se a maior parte do
    volume esta positivo, o arquivo usa a convencao do emissor (gasto = +)
    e nao a do seu bolso.
    """
    if not transacoes:
        return []
    positivas = sum(1 for t in transacoes if t.valor > 0)
    negativas = sum(1 for t in transacoes if t.valor < 0)
    if positivas > negativas:
        for transacao in transacoes:
            transacao.valor = -transacao.valor
        return [f"{origem}: fatura com gastos positivos, sinais invertidos para saída de caixa"]
    return []


def ler_investimentos(caminho: Path) -> tuple[list[Investimento], list[str]]:
    """Le um CSV/JSON com as posicoes de investimento."""
    if caminho.suffix.lower() == ".json":
        dados = json.loads(_ler_texto(caminho))
        registros = dados if isinstance(dados, list) else dados.get("investimentos", [])
        cabecalhos = list(registros[0].keys()) if registros else []
    else:
        registros, cabecalhos = _linhas_csv(caminho)

    if not registros:
        return [], [f"{caminho.name}: nenhuma posição encontrada"]

    col_nome = _mapear(cabecalhos, ("nome", "ativo", "produto", "descricao", "papel"))
    col_classe = _mapear(cabecalhos, COLUNAS_CLASSE)
    col_inst = _mapear(cabecalhos, COLUNAS_INSTITUICAO)
    col_aplicado = _mapear(cabecalhos, COLUNAS_APLICADO)
    col_atual = _mapear(cabecalhos, COLUNAS_ATUAL)
    col_rend = _mapear(cabecalhos, COLUNAS_RENDIMENTO)
    col_liq = _mapear(cabecalhos, COLUNAS_LIQUIDEZ)

    if not col_atual:
        return [], [f"{caminho.name}: não achei a coluna de valor atual da posição"]

    investimentos: list[Investimento] = []
    for linha in registros:
        valor_atual = para_decimal(linha.get(col_atual, ""))
        if not valor_atual:
            continue
        rendimento = None
        if col_rend and (linha.get(col_rend) or "").strip():
            bruto = str(linha.get(col_rend)).strip()
            numero = para_decimal(bruto)
            # "10,5%" chega como 10.5; "0,105" ja e fracao.
            rendimento = float(numero / 100) if ("%" in bruto or abs(numero) > 1) else float(numero)
        liquidez = None
        if col_liq and (linha.get(col_liq) or "").strip():
            digitos = re.search(r"\d+", str(linha.get(col_liq)))
            if digitos:
                liquidez = int(digitos.group())
            elif normalizar(str(linha.get(col_liq))) in {"diaria", "d0", "imediata"}:
                liquidez = 0

        investimentos.append(
            Investimento(
                nome=(linha.get(col_nome) or "posição sem nome").strip() if col_nome else "posição sem nome",
                classe=normalizar(linha.get(col_classe, "")).replace(" ", "_") if col_classe else "nao_informado",
                valor_atual=valor_atual,
                instituicao=(linha.get(col_inst) or "").strip() if col_inst else "",
                valor_aplicado=para_decimal(linha.get(col_aplicado, "")) if col_aplicado else Decimal("0"),
                rendimento_ano=rendimento,
                liquidez_dias=liquidez,
            )
        )
    return investimentos, []


def ler_dividas(caminho: Path) -> tuple[list[Divida], list[str]]:
    """Le um CSV/JSON com as dividas em aberto."""
    if caminho.suffix.lower() == ".json":
        dados = json.loads(_ler_texto(caminho))
        registros = dados if isinstance(dados, list) else dados.get("dividas", [])
        cabecalhos = list(registros[0].keys()) if registros else []
    else:
        registros, cabecalhos = _linhas_csv(caminho)

    if not registros:
        return [], []

    col_nome = _mapear(cabecalhos, ("nome", "divida", "descricao", "contrato", "produto"))
    col_saldo = _mapear(cabecalhos, ("saldo devedor", "saldo", "valor", "total", "montante"))
    col_juros = _mapear(cabecalhos, ("juros", "juros mes", "taxa", "taxa mensal", "juros a m"))
    col_parcela = _mapear(cabecalhos, ("parcela", "parcela mensal", "prestacao", "valor parcela"))
    col_restantes = _mapear(cabecalhos, ("parcelas restantes", "restantes", "prazo", "meses"))

    if not col_saldo:
        return [], [f"{caminho.name}: não achei a coluna de saldo devedor"]

    dividas: list[Divida] = []
    for linha in registros:
        saldo = para_decimal(linha.get(col_saldo, ""))
        if not saldo:
            continue
        juros = 0.0
        if col_juros and (linha.get(col_juros) or "").strip():
            bruto = str(linha.get(col_juros))
            numero = para_decimal(bruto)
            juros = float(numero / 100) if ("%" in bruto or abs(numero) > 1) else float(numero)
        restantes = None
        if col_restantes and (linha.get(col_restantes) or "").strip():
            digitos = re.search(r"\d+", str(linha.get(col_restantes)))
            restantes = int(digitos.group()) if digitos else None

        dividas.append(
            Divida(
                nome=(linha.get(col_nome) or "divida").strip() if col_nome else "divida",
                saldo_devedor=abs(saldo),
                juros_mes=juros,
                parcela_mensal=abs(para_decimal(linha.get(col_parcela, ""))) if col_parcela else Decimal("0"),
                parcelas_restantes=restantes,
            )
        )
    return dividas, []


def _classificar_arquivo(caminho: Path) -> str:
    """Decide o papel do arquivo pelo nome: cartao, investimento, divida ou conta."""
    nome = normalizar(caminho.stem)
    if any(marca in nome for marca in ("investiment", "carteira", "posicao", "posicoes", "renda_fixa", "acoes", "tesouro", "cdb")):
        return "investimento"
    if any(marca in nome for marca in ("divida", "emprestimo", "financiamento", "consignado", "rotativo")):
        return "divida"
    if any(marca in nome for marca in ("cartao", "fatura", "credito", "card", "invoice")):
        return "cartao"
    return "conta"


def carregar_pasta(pasta: Path, moeda_cartao_invertida: Optional[bool] = None) -> Carteira:
    """Le todos os arquivos suportados de uma pasta e monta a carteira.

    O papel de cada arquivo vem do nome: `fatura-nubank.csv` vira cartao,
    `investimentos.csv` vira posicao, `dividas.csv` vira divida e o resto
    e tratado como extrato de conta.
    """
    carteira = Carteira()
    if not pasta.exists():
        carteira.avisos.append(f"pasta não encontrada: {pasta}")
        return carteira

    arquivos = sorted(
        p for p in pasta.rglob("*")
        if p.is_file() and p.suffix.lower() in {".csv", ".txt", ".tsv", ".ofx", ".ofc", ".json"}
    )
    if not arquivos:
        carteira.avisos.append(f"nenhum arquivo .csv/.ofx/.json em {pasta}")
        return carteira

    for arquivo in arquivos:
        papel = _classificar_arquivo(arquivo)
        origem = arquivo.stem
        try:
            if papel == "investimento":
                posicoes, avisos = ler_investimentos(arquivo)
                carteira.investimentos.extend(posicoes)
                carteira.avisos.extend(avisos)
                continue
            if papel == "divida":
                dividas, avisos = ler_dividas(arquivo)
                carteira.dividas.extend(dividas)
                carteira.avisos.extend(avisos)
                continue

            if arquivo.suffix.lower() in {".ofx", ".ofc"}:
                transacoes, avisos = ler_transacoes_ofx(arquivo, origem, papel)
            elif arquivo.suffix.lower() == ".json":
                dados = json.loads(_ler_texto(arquivo))
                registros = dados if isinstance(dados, list) else dados.get("transacoes", [])
                transacoes, avisos = [], []
                for registro in registros:
                    transacoes.append(
                        Transacao(
                            data=para_data(registro.get("data")),
                            descricao=str(registro.get("descricao", "lançamento sem descrição")),
                            valor=para_decimal(registro.get("valor")),
                            origem=str(registro.get("origem", origem)),
                            tipo_origem=str(registro.get("tipo_origem", papel)),
                        )
                    )
            else:
                transacoes, avisos = ler_transacoes_csv(arquivo, origem, papel)

            if papel == "cartao":
                if moeda_cartao_invertida is True:
                    for transacao in transacoes:
                        transacao.valor = -transacao.valor
                elif moeda_cartao_invertida is None:
                    avisos.extend(_corrigir_sinal_cartao(transacoes, origem))

            carteira.transacoes.extend(transacoes)
            carteira.avisos.extend(avisos)
        except (ErroDeLeitura, json.JSONDecodeError, OSError) as erro:
            carteira.avisos.append(f"{arquivo.name}: falha ao ler ({erro})")

    carteira.transacoes = deduplicar(carteira.transacoes, carteira.avisos)
    carteira.transacoes.sort(key=lambda t: (t.data, t.descricao))
    return carteira


def deduplicar(transacoes: list[Transacao], avisos: list[str]) -> list[Transacao]:
    """Remove lancamentos repetidos entre arquivos que se sobrepoem.

    Exports de meses vizinhos costumam repetir os mesmos dias; sem isso o
    gasto do periodo aparece inflado.
    """
    vistas: set[tuple] = set()
    unicas: list[Transacao] = []
    repetidas = 0
    for transacao in transacoes:
        if transacao.identificador:
            chave = (transacao.origem, transacao.identificador)
        else:
            chave = (transacao.origem, transacao.data, transacao.descricao.strip().lower(), transacao.valor)
        if chave in vistas:
            repetidas += 1
            continue
        vistas.add(chave)
        unicas.append(transacao)
    if repetidas:
        avisos.append(f"{repetidas} lançamento(s) duplicado(s) entre arquivos foram unificados")
    return unicas
