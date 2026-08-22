"""Onde o dinheiro entra, para onde ele vai e o que se repete todo mes."""

from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Iterable, Optional

from .categorias import NAO_SAO_GASTO, nome_categoria
from .modelos import Carteira, Transacao
from .utils import rotulo_competencia

CENTAVO = Decimal("0.01")


def _q(valor: Decimal) -> Decimal:
    return Decimal(valor).quantize(CENTAVO)


@dataclass
class ResumoMes:
    """Fechamento de um mes de competencia."""

    mes: str
    entradas: Decimal = Decimal("0")
    saidas: Decimal = Decimal("0")          # positivo: quanto saiu
    aportes: Decimal = Decimal("0")         # dinheiro que foi para investimento
    por_categoria: dict[str, Decimal] = field(default_factory=dict)
    contagem_categoria: dict[str, int] = field(default_factory=dict)

    @property
    def sobra(self) -> Decimal:
        """Quanto sobrou depois de viver o mes (antes de aportar)."""
        return _q(self.entradas - self.saidas)

    @property
    def taxa_poupanca(self) -> float:
        if self.entradas <= 0:
            return 0.0
        return float(self.sobra / self.entradas)

    @property
    def rotulo(self) -> str:
        return rotulo_competencia(self.mes)


@dataclass
class LinhaCategoria:
    """Uma categoria no consolidado do periodo."""

    categoria: str
    total: Decimal
    media_mensal: Decimal
    quantidade: int                    # lancamentos no periodo
    meses_presente: int                # em quantos meses a categoria apareceu
    fatia: float                       # fatia do gasto total
    variacao: Optional[float] = None   # ultimo mes contra media dos anteriores

    @property
    def nome(self) -> str:
        return nome_categoria(self.categoria)


@dataclass
class Recorrencia:
    """Cobranca que se repete: assinatura, mensalidade, parcela."""

    comerciante: str
    descricao: str
    categoria: str
    valor_tipico: Decimal
    ocorrencias: int
    meses_distintos: int
    intervalo_medio_dias: float
    primeiro: date
    ultimo: date
    ativa: bool
    total_pago: Decimal
    parcelada: bool = False
    estavel: bool = False    # valor praticamente identico a cada cobranca

    @property
    def custo_anual(self) -> Decimal:
        return _q(self.valor_tipico * 12)


@dataclass
class Analise:
    """Resultado completo da leitura da carteira."""

    carteira: Carteira
    meses: list[ResumoMes]
    categorias: list[LinhaCategoria]
    recorrencias: list[Recorrencia]
    inicio: Optional[date]
    fim: Optional[date]
    n_meses: int

    @property
    def entrada_total(self) -> Decimal:
        return _q(sum((m.entradas for m in self.meses), Decimal("0")))

    @property
    def saida_total(self) -> Decimal:
        return _q(sum((m.saidas for m in self.meses), Decimal("0")))

    @property
    def aporte_total(self) -> Decimal:
        return _q(sum((m.aportes for m in self.meses), Decimal("0")))

    @property
    def renda_media(self) -> Decimal:
        return _q(self.entrada_total / self.n_meses) if self.n_meses else Decimal("0")

    @property
    def gasto_medio(self) -> Decimal:
        return _q(self.saida_total / self.n_meses) if self.n_meses else Decimal("0")

    @property
    def aporte_medio(self) -> Decimal:
        return _q(self.aporte_total / self.n_meses) if self.n_meses else Decimal("0")

    @property
    def sobra_media(self) -> Decimal:
        return _q(self.renda_media - self.gasto_medio)

    @property
    def taxa_poupanca(self) -> float:
        if self.entrada_total <= 0:
            return 0.0
        return float((self.entrada_total - self.saida_total) / self.entrada_total)

    @property
    def meses_de_folego(self) -> Optional[float]:
        """Quantos meses o patrimonio liquido cobre o padrao de vida atual."""
        if self.gasto_medio <= 0:
            return None
        return float(self.carteira.patrimonio_liquido / self.gasto_medio)


def _e_gasto(transacao: Transacao) -> bool:
    return transacao.saida and transacao.categoria not in NAO_SAO_GASTO


def _ultimo_dia_observado(mes: str, transacoes: list[Transacao]) -> int:
    """Ultimo dia do mes que aparece nos lancamentos."""
    dias = [t.data.day for t in transacoes if t.mes == mes]
    return max(dias) if dias else 0


def _mes_final_truncado(meses: list[ResumoMes], transacoes: list[Transacao]) -> bool:
    """Diz se o ultimo mes foi cortado no meio pela data do export.

    Comparar com um dia fixo do calendario nao serve: quem exporta sempre no
    dia 5 teria todos os meses considerados parciais. O sinal confiavel e o
    ultimo mes terminar bem antes de onde os meses anteriores costumam ir.
    """
    if len(meses) < 2:
        return False
    fim_do_ultimo = _ultimo_dia_observado(meses[-1].mes, transacoes)
    fins_anteriores = [_ultimo_dia_observado(m.mes, transacoes) for m in meses[:-1]]
    tipico = sorted(fins_anteriores)[len(fins_anteriores) // 2]
    return fim_do_ultimo < tipico - 7


def resumir_meses(transacoes: Iterable[Transacao]) -> list[ResumoMes]:
    """Fecha cada mes: entrou, saiu, aportou e quanto foi para cada categoria."""
    lista = list(transacoes)
    agrupado: dict[str, ResumoMes] = {}
    for transacao in lista:
        resumo = agrupado.setdefault(transacao.mes, ResumoMes(mes=transacao.mes))
        if transacao.categoria == "investimento" and transacao.saida:
            resumo.aportes += transacao.modulo
            continue
        if transacao.categoria in NAO_SAO_GASTO:
            continue
        if transacao.entrada:
            resumo.entradas += transacao.valor
        else:
            resumo.saidas += transacao.modulo
            resumo.por_categoria[transacao.categoria] = (
                resumo.por_categoria.get(transacao.categoria, Decimal("0")) + transacao.modulo
            )
            resumo.contagem_categoria[transacao.categoria] = (
                resumo.contagem_categoria.get(transacao.categoria, 0) + 1
            )
    for resumo in agrupado.values():
        resumo.entradas = _q(resumo.entradas)
        resumo.saidas = _q(resumo.saidas)
        resumo.aportes = _q(resumo.aportes)
        resumo.por_categoria = {k: _q(v) for k, v in resumo.por_categoria.items()}
    return [agrupado[mes] for mes in sorted(agrupado)]


def consolidar_categorias(meses: list[ResumoMes]) -> list[LinhaCategoria]:
    """Junta as categorias do periodo e mede a tendencia do ultimo mes."""
    totais: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    contagem: dict[str, int] = defaultdict(int)
    presenca: dict[str, int] = defaultdict(int)
    for resumo in meses:
        for categoria, valor in resumo.por_categoria.items():
            totais[categoria] += valor
            contagem[categoria] += resumo.contagem_categoria.get(categoria, 0)
            presenca[categoria] += 1

    gasto_total = sum(totais.values(), Decimal("0"))
    n_meses = max(len(meses), 1)

    linhas: list[LinhaCategoria] = []
    for categoria, total in totais.items():
        variacao = None
        if len(meses) >= 3:
            anteriores = [m.por_categoria.get(categoria, Decimal("0")) for m in meses[:-1]]
            ultimo = meses[-1].por_categoria.get(categoria, Decimal("0"))
            media_anterior = sum(anteriores, Decimal("0")) / len(anteriores)
            if media_anterior > 0:
                variacao = float((ultimo - media_anterior) / media_anterior)
        linhas.append(
            LinhaCategoria(
                categoria=categoria,
                total=_q(total),
                media_mensal=_q(total / n_meses),
                quantidade=contagem[categoria],
                meses_presente=presenca[categoria],
                fatia=float(total / gasto_total) if gasto_total else 0.0,
                variacao=variacao,
            )
        )
    return sorted(linhas, key=lambda l: l.total, reverse=True)


def detectar_recorrencias(
    transacoes: Iterable[Transacao],
    minimo_ocorrencias: int = 3,
    tolerancia: float = 0.25,
) -> list[Recorrencia]:
    """Encontra cobrancas que se repetem em meses diferentes.

    Uma cobranca vira recorrencia quando o mesmo comerciante aparece em pelo
    menos `minimo_ocorrencias` meses distintos com valor estavel (variacao
    dentro de `tolerancia`) ou com intervalo proximo de 30 dias.
    """
    lista = [t for t in transacoes if t.saida and t.categoria not in {"transferencia", "pagamento_fatura"}]
    if not lista:
        return []

    por_comerciante: dict[str, list[Transacao]] = defaultdict(list)
    for transacao in lista:
        por_comerciante[transacao.comerciante].append(transacao)

    # "Ativa" e uma questao de calendario, nao de posicao na lista: uma
    # cobranca que parou em marco continua inativa mesmo que marco seja o
    # penultimo mes com movimento no arquivo.
    fim_do_periodo = max(t.data for t in lista)
    limite_atividade = 62   # dois ciclos de cobranca

    recorrencias: list[Recorrencia] = []
    for comerciante, ocorrencias in por_comerciante.items():
        ocorrencias.sort(key=lambda t: t.data)
        meses_distintos = {t.mes for t in ocorrencias}
        if len(meses_distintos) < minimo_ocorrencias:
            continue

        valores = [float(t.modulo) for t in ocorrencias]
        mediana = statistics.median(valores)
        if mediana <= 0:
            continue
        desvio = statistics.pstdev(valores) / mediana if len(valores) > 1 else 0.0

        intervalos = [
            (b.data - a.data).days
            for a, b in zip(ocorrencias, ocorrencias[1:])
            if (b.data - a.data).days > 0
        ]
        intervalo_medio = statistics.mean(intervalos) if intervalos else 0.0
        cadencia_mensal = 20 <= intervalo_medio <= 45 if intervalos else False

        if desvio > tolerancia and not cadencia_mensal:
            continue

        parcelada = any(t.parcela for t in ocorrencias)
        recorrencias.append(
            Recorrencia(
                comerciante=comerciante,
                descricao=ocorrencias[-1].descricao,
                categoria=ocorrencias[-1].categoria,
                valor_tipico=_q(Decimal(str(mediana))),
                ocorrencias=len(ocorrencias),
                meses_distintos=len(meses_distintos),
                intervalo_medio_dias=round(intervalo_medio, 1),
                primeiro=ocorrencias[0].data,
                ultimo=ocorrencias[-1].data,
                ativa=(fim_do_periodo - ocorrencias[-1].data).days <= limite_atividade,
                total_pago=_q(sum((t.modulo for t in ocorrencias), Decimal("0"))),
                parcelada=parcelada,
                estavel=desvio <= 0.08,
            )
        )

    return sorted(recorrencias, key=lambda r: r.valor_tipico, reverse=True)


def analisar(carteira: Carteira) -> Analise:
    """Roda o pipeline de analise sobre uma carteira ja classificada."""
    meses = resumir_meses(carteira.transacoes)
    inicio, fim = carteira.periodo()

    # Um mes final com poucos dias observados distorce a media; o relatorio
    # continua mostrando o mes, mas as medias usam os meses completos.
    meses_para_media = meses
    if _mes_final_truncado(meses, carteira.transacoes):
        meses_para_media = meses[:-1]

    categorias = consolidar_categorias(meses_para_media)
    recorrencias = detectar_recorrencias(carteira.transacoes)

    return Analise(
        carteira=carteira,
        meses=meses,
        categorias=categorias,
        recorrencias=recorrencias,
        inicio=inicio,
        fim=fim,
        n_meses=max(len(meses_para_media), 1),
    )


def maiores_gastos(
    transacoes: Iterable[Transacao],
    quantos: int = 10,
    ignorar: Optional[set[str]] = None,
) -> list[Transacao]:
    """Os maiores lancamentos de saida, fora transferencias.

    `ignorar` recebe os comerciantes ja listados como recorrencia: repetir
    seis vezes o mesmo aluguel aqui nao informa nada.
    """
    excluir = ignorar or set()
    saidas = [t for t in transacoes if _e_gasto(t) and t.comerciante not in excluir]
    return sorted(saidas, key=lambda t: t.modulo, reverse=True)[:quantos]


def maiores_comerciantes(transacoes: Iterable[Transacao], quantos: int = 12) -> list[tuple[str, Decimal, int]]:
    """Ranking de para quem o dinheiro foi, somando compras pequenas."""
    totais: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    contagem: dict[str, int] = defaultdict(int)
    for transacao in transacoes:
        if not _e_gasto(transacao):
            continue
        totais[transacao.comerciante] += transacao.modulo
        contagem[transacao.comerciante] += 1
    ranking = sorted(totais.items(), key=lambda item: item[1], reverse=True)[:quantos]
    return [(nome, _q(total), contagem[nome]) for nome, total in ranking]


def fluxo_por_origem(transacoes: Iterable[Transacao]) -> list[tuple[str, Decimal, Decimal]]:
    """Entradas e saidas por conta/cartao, para conferir se falta arquivo."""
    entradas: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    saidas: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for transacao in transacoes:
        if transacao.entrada:
            entradas[transacao.origem] += transacao.valor
        else:
            saidas[transacao.origem] += transacao.modulo
    origens = sorted(set(entradas) | set(saidas))
    return [(origem, _q(entradas[origem]), _q(saidas[origem])) for origem in origens]
