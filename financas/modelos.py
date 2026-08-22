"""Estruturas de dados do livro-caixa."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Optional

from .utils import chave_comerciante, competencia


@dataclass
class Transacao:
    """Uma linha de extrato ou fatura, ja normalizada.

    `valor` e sempre assinado do ponto de vista do seu bolso: negativo e
    saida de dinheiro, positivo e entrada. Faturas de cartao chegam com o
    sinal invertido em muitos bancos; a ingestao corrige isso.
    """

    data: date
    descricao: str
    valor: Decimal
    origem: str                      # nome da conta/cartao de onde veio
    tipo_origem: str = "conta"       # conta | cartao | investimento
    categoria: str = "nao_classificado"
    subcategoria: str = ""
    parcela: Optional[str] = None    # "3/12" quando identificado
    identificador: str = ""          # id do banco, quando disponivel

    @property
    def mes(self) -> str:
        return competencia(self.data)

    @property
    def comerciante(self) -> str:
        return chave_comerciante(self.descricao)

    @property
    def entrada(self) -> bool:
        return self.valor > 0

    @property
    def saida(self) -> bool:
        return self.valor < 0

    @property
    def modulo(self) -> Decimal:
        return abs(self.valor)


@dataclass
class Investimento:
    """Posicao de investimento em uma data de referencia."""

    nome: str
    classe: str                      # renda_fixa | acoes | fundos | cripto | previdencia | caixa
    valor_atual: Decimal
    instituicao: str = ""
    valor_aplicado: Decimal = Decimal("0")
    rendimento_ano: Optional[float] = None   # rentabilidade anual, ex.: 0.105
    liquidez_dias: Optional[int] = None
    data_referencia: Optional[date] = None

    @property
    def lucro(self) -> Decimal:
        if not self.valor_aplicado:
            return Decimal("0")
        return self.valor_atual - self.valor_aplicado


@dataclass
class Divida:
    """Divida em aberto: cartao rotativo, emprestimo, financiamento."""

    nome: str
    saldo_devedor: Decimal
    juros_mes: float = 0.0           # taxa mensal, ex.: 0.14 para 14% a.m.
    parcela_mensal: Decimal = Decimal("0")
    parcelas_restantes: Optional[int] = None

    @property
    def custo_anual(self) -> Decimal:
        """Quanto essa divida custa em juros ao longo de doze meses."""
        if self.juros_mes <= 0:
            return Decimal("0")
        fator = Decimal(str((1 + self.juros_mes) ** 12 - 1))
        return (self.saldo_devedor * fator).quantize(Decimal("0.01"))


@dataclass
class Carteira:
    """Tudo que foi lido dos arquivos, pronto para analise."""

    transacoes: list[Transacao] = field(default_factory=list)
    investimentos: list[Investimento] = field(default_factory=list)
    dividas: list[Divida] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)

    @property
    def patrimonio_investido(self) -> Decimal:
        return sum((i.valor_atual for i in self.investimentos), Decimal("0"))

    @property
    def total_dividas(self) -> Decimal:
        return sum((d.saldo_devedor for d in self.dividas), Decimal("0"))

    @property
    def patrimonio_liquido(self) -> Decimal:
        return self.patrimonio_investido - self.total_dividas

    @property
    def meses(self) -> list[str]:
        return sorted({t.mes for t in self.transacoes})

    def periodo(self) -> tuple[Optional[date], Optional[date]]:
        if not self.transacoes:
            return None, None
        datas = [t.data for t in self.transacoes]
        return min(datas), max(datas)
