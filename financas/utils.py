"""Funcoes utilitarias: dinheiro, datas e normalizacao de texto."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

_LIXO_MONETARIO = re.compile(r"[^\d,.\-+]")
_ESPACOS = re.compile(r"\s+")

FORMATOS_DATA = (
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d/%m/%y",
    "%d-%m-%Y",
    "%Y/%m/%d",
    "%d.%m.%Y",
    "%Y%m%d",
    "%d de %B de %Y",
)

MESES_PT = {
    "jan": 1, "fev": 2, "mar": 3, "abr": 4, "mai": 5, "jun": 6,
    "jul": 7, "ago": 8, "set": 9, "out": 10, "nov": 11, "dez": 12,
}


class ErroDeLeitura(ValueError):
    """Levantado quando um valor do arquivo de entrada nao pode ser lido."""


def para_decimal(bruto) -> Decimal:
    """Converte texto monetario em Decimal, aceitando pt-BR e en-US.

    Entende "R$ 1.234,56", "1,234.56", "(120,00)" (negativo contabil),
    "1234.56-" (sinal a direita, comum em extratos de banco) e numeros.
    """
    if isinstance(bruto, Decimal):
        return bruto
    if isinstance(bruto, (int, float)):
        return Decimal(str(bruto))

    texto = (bruto or "").strip()
    if not texto:
        return Decimal("0")

    negativo = False
    if texto.startswith("(") and texto.endswith(")"):
        negativo = True
        texto = texto[1:-1]
    if texto.endswith("-"):
        negativo = True
        texto = texto[:-1]
    # Extratos marcam saida com D (debito) e entrada com C (credito).
    if re.search(r"\bD\b\s*$", texto):
        negativo = True
    texto = re.sub(r"\b[CD]\b\s*$", "", texto)

    # Texto com letras e sem nenhum digito nao e um valor: virar zero em
    # silencio esconderia um erro de leitura dentro do relatorio.
    if not any(c.isdigit() for c in texto) and any(c.isalpha() for c in texto):
        raise ErroDeLeitura(f"valor monetário inválido: {bruto!r}")

    texto = _LIXO_MONETARIO.sub("", texto)
    if not texto or texto in {"-", "+", ".", ","}:
        return Decimal("0")

    if "," in texto and "." in texto:
        # O separador decimal e o que aparece por ultimo.
        if texto.rfind(",") > texto.rfind("."):
            texto = texto.replace(".", "").replace(",", ".")
        else:
            texto = texto.replace(",", "")
    elif "," in texto:
        # Virgula como milhar so faz sentido em grupos exatos de 3 digitos.
        inteiro, _, resto = texto.partition(",")
        if len(resto) == 3 and "," not in resto and len(inteiro.lstrip("-+")) > 0 and resto.isdigit():
            texto = texto.replace(",", "") if texto.count(",") > 1 else texto.replace(",", ".")
        else:
            texto = texto.replace(",", ".")

    try:
        valor = Decimal(texto)
    except InvalidOperation as erro:
        raise ErroDeLeitura(f"valor monetário inválido: {bruto!r}") from erro

    return -valor if negativo and valor > 0 else valor


def para_data(bruto) -> date:
    """Converte texto em data, tentando os formatos usuais de extrato."""
    if isinstance(bruto, datetime):
        return bruto.date()
    if isinstance(bruto, date):
        return bruto

    texto = (bruto or "").strip()
    if not texto:
        raise ErroDeLeitura("data vazia")

    # Timestamps ISO com hora.
    if "T" in texto or (" " in texto and ":" in texto):
        cabeca = re.split(r"[T ]", texto, maxsplit=1)[0]
        if cabeca:
            texto = cabeca

    for formato in FORMATOS_DATA:
        try:
            return datetime.strptime(texto, formato).date()
        except ValueError:
            continue

    # Formato "12 jan 2026" / "12/jan/2026".
    achado = re.match(r"(\d{1,2})[\s/-]+([a-zA-Zçã]{3,})[\s/-]+(\d{2,4})", texto)
    if achado:
        dia, mes_txt, ano = achado.groups()
        mes = MESES_PT.get(sem_acento(mes_txt)[:3].lower())
        if mes:
            ano_int = int(ano)
            if ano_int < 100:
                ano_int += 2000
            return date(ano_int, mes, int(dia))

    raise ErroDeLeitura(f"data inválida: {bruto!r}")


def sem_acento(texto: str) -> str:
    """Remove acentos preservando as demais letras."""
    normalizado = unicodedata.normalize("NFD", texto or "")
    return "".join(c for c in normalizado if unicodedata.category(c) != "Mn")


def normalizar(texto: str) -> str:
    """Deixa a descricao comparavel: sem acento, minuscula, espaco unico."""
    return _ESPACOS.sub(" ", sem_acento(texto or "").lower()).strip()


def chave_comerciante(descricao: str) -> str:
    """Reduz a descricao ao nome do estabelecimento.

    Extratos poluem a descricao com data, parcela, cidade e identificadores
    que mudam a cada compra; para agrupar compras recorrentes precisamos de
    uma chave estavel.
    """
    texto = normalizar(descricao)
    texto = re.sub(r"\b\d{1,2}\s*/\s*\d{1,2}\b", " ", texto)      # parcela 3/12
    texto = re.sub(r"\bparcela\s*\d+\b", " ", texto)
    texto = re.sub(r"\b\d{2}/\d{2}(?:/\d{2,4})?\b", " ", texto)   # datas
    texto = re.sub(r"\*+", " ", texto)
    texto = re.sub(r"\b(compra|cartao|debito|credito|pagamento|pag|com|ltda|me|sa|s a|eireli)\b", " ", texto)
    texto = re.sub(r"\b\d{4,}\b", " ", texto)                      # ids longos
    texto = re.sub(r"[^a-z0-9 ]", " ", texto)
    texto = _ESPACOS.sub(" ", texto).strip()
    partes = [p for p in texto.split(" ") if len(p) > 1]
    return " ".join(partes[:4]) or texto or "sem descricao"


def formatar_dinheiro(valor: Decimal, moeda: str = "R$") -> str:
    """Formata Decimal no padrao brasileiro: R$ 1.234,56."""
    quantia = Decimal(valor).quantize(Decimal("0.01"))
    sinal = "-" if quantia < 0 else ""
    inteiro, _, centavos = f"{abs(quantia):.2f}".partition(".")
    grupos = []
    while len(inteiro) > 3:
        grupos.insert(0, inteiro[-3:])
        inteiro = inteiro[:-3]
    grupos.insert(0, inteiro)
    return f"{sinal}{moeda} {'.'.join(grupos)},{centavos}"


def formatar_dinheiro_curto(valor: Decimal, moeda: str = "R$") -> str:
    """Versao compacta para eixo de grafico: R$ 4,2 mi, R$ 850 mil."""
    quantia = abs(Decimal(valor))
    sinal = "-" if valor < 0 else ""
    if quantia >= 1_000_000:
        return f"{sinal}{moeda} {numero_br(float(quantia) / 1_000_000)} mi"
    if quantia >= 1_000:
        return f"{sinal}{moeda} {numero_br(float(quantia) / 1_000, 0)} mil"
    return f"{sinal}{moeda} {numero_br(float(quantia), 0)}"


def formatar_percentual(fracao: float, casas: int = 1) -> str:
    """Formata 0.1234 como '12,3%'."""
    return f"{fracao * 100:.{casas}f}".replace(".", ",") + "%"


def plural_meses(quantidade) -> str:
    """'1 mês' / '6 meses', sem a gambiarra do 'mes(es)'."""
    numero = int(quantidade)
    return f"{numero} mês" if numero == 1 else f"{numero} meses"


def numero_br(valor: float, casas: int = 1) -> str:
    """Numero decimal com virgula, como se escreve em portugues."""
    return f"{valor:.{casas}f}".replace(".", ",")


def competencia(dia: date) -> str:
    """Mes de competencia no formato AAAA-MM."""
    return f"{dia.year:04d}-{dia.month:02d}"


def rotulo_competencia(comp: str) -> str:
    """Converte '2026-03' em 'mar/2026'."""
    ano, _, mes = comp.partition("-")
    nomes = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
    try:
        return f"{nomes[int(mes) - 1]}/{ano}"
    except (ValueError, IndexError):
        return comp
