"""Projecao de patrimonio: em quanto tempo o dinheiro multiplica.

Trabalha com juros compostos mais aporte mensal. Os resultados saem em
valor real (ja descontada a inflacao), porque triplicar em numero nominal
com inflacao alta nao significa poder comprar tres vezes mais.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from .analise import Analise
from .utils import formatar_dinheiro, formatar_percentual

CENTAVO = Decimal("0.01")
LIMITE_MESES = 12 * 80   # 80 anos: alem disso o cenario nao diz mais nada


def _q(valor) -> Decimal:
    return Decimal(valor).quantize(CENTAVO)


def taxa_mensal(taxa_ano: float) -> float:
    """Converte taxa anual em mensal equivalente (juros compostos)."""
    return (1 + taxa_ano) ** (1 / 12) - 1


def taxa_real(taxa_nominal: float, inflacao: float) -> float:
    """Taxa real pela formula de Fisher: o ganho acima da inflacao."""
    return (1 + taxa_nominal) / (1 + inflacao) - 1


def patrimonio_em(meses: int, inicial: Decimal, aporte: Decimal, taxa_mes: float) -> Decimal:
    """Valor futuro de um patrimonio com aportes mensais."""
    if meses <= 0:
        return _q(inicial)
    fator = (1 + taxa_mes) ** meses
    if abs(taxa_mes) < 1e-12:
        return _q(inicial + aporte * meses)
    acumulado = Decimal(str(fator)) * inicial + aporte * Decimal(str((fator - 1) / taxa_mes))
    return _q(acumulado)


def meses_ate(alvo: Decimal, inicial: Decimal, aporte: Decimal, taxa_mes: float) -> Optional[int]:
    """Quantos meses ate o patrimonio alcancar `alvo`.

    Devolve None quando o alvo nao e alcancavel dentro do horizonte, o que
    acontece quando nao ha aporte nem rendimento.
    """
    if inicial >= alvo:
        return 0
    if aporte <= 0 and taxa_mes <= 0:
        return None

    baixo, alto = 0, 1
    while alto < LIMITE_MESES:
        if patrimonio_em(alto, inicial, aporte, taxa_mes) >= alvo:
            break
        alto *= 2
    else:
        return None

    if patrimonio_em(alto, inicial, aporte, taxa_mes) < alvo:
        return None

    while baixo < alto:
        meio = (baixo + alto) // 2
        if patrimonio_em(meio, inicial, aporte, taxa_mes) >= alvo:
            alto = meio
        else:
            baixo = meio + 1
    return baixo


def formatar_prazo(meses: Optional[int]) -> str:
    """Traduz meses em 'X anos e Y meses'."""
    if meses is None:
        return "não chega nesse ritmo"
    if meses == 0:
        return "já alcançado"
    anos, resto = divmod(meses, 12)
    if anos and resto:
        return f"{anos} ano{'s' if anos > 1 else ''} e {resto} {'meses' if resto > 1 else 'mês'}"
    if anos:
        return f"{anos} ano{'s' if anos > 1 else ''}"
    return f"{resto} {'meses' if resto > 1 else 'mês'}"


@dataclass
class Cenario:
    """Um ritmo de aporte e o que ele produz ao longo do tempo."""

    nome: str
    descricao: str
    aporte_mensal: Decimal
    patrimonio_inicial: Decimal
    taxa_ano_real: float
    meses_para_dobrar: Optional[int] = None
    meses_para_triplicar: Optional[int] = None
    meses_para_independencia: Optional[int] = None
    patrimonio_5_anos: Decimal = Decimal("0")
    patrimonio_10_anos: Decimal = Decimal("0")
    renda_passiva_10_anos: Decimal = Decimal("0")

    @property
    def prazo_triplicar(self) -> str:
        return formatar_prazo(self.meses_para_triplicar)

    @property
    def prazo_dobrar(self) -> str:
        return formatar_prazo(self.meses_para_dobrar)


@dataclass
class Projecao:
    """Resultado completo da projecao."""

    patrimonio_atual: Decimal
    gasto_mensal: Decimal
    renda_mensal: Decimal
    taxa_ano_nominal: float
    inflacao_ano: float
    taxa_ano_real: float
    taxa_retirada: float
    numero_independencia: Decimal
    cenarios: list[Cenario] = field(default_factory=list)
    alavancas: list[tuple[str, str, Optional[int]]] = field(default_factory=list)
    observacoes: list[str] = field(default_factory=list)

    @property
    def base(self) -> Optional[Cenario]:
        return self.cenarios[0] if self.cenarios else None


def _montar_cenario(
    nome: str,
    descricao: str,
    aporte: Decimal,
    inicial: Decimal,
    taxa_ano: float,
    numero_independencia: Decimal,
) -> Cenario:
    taxa_mes = taxa_mensal(taxa_ano)
    cenario = Cenario(
        nome=nome,
        descricao=descricao,
        aporte_mensal=_q(aporte),
        patrimonio_inicial=_q(inicial),
        taxa_ano_real=taxa_ano,
    )
    if inicial > 0:
        cenario.meses_para_dobrar = meses_ate(inicial * 2, inicial, aporte, taxa_mes)
        cenario.meses_para_triplicar = meses_ate(inicial * 3, inicial, aporte, taxa_mes)
    if numero_independencia > 0:
        cenario.meses_para_independencia = meses_ate(numero_independencia, inicial, aporte, taxa_mes)
    cenario.patrimonio_5_anos = patrimonio_em(60, inicial, aporte, taxa_mes)
    cenario.patrimonio_10_anos = patrimonio_em(120, inicial, aporte, taxa_mes)
    cenario.renda_passiva_10_anos = _q(cenario.patrimonio_10_anos * Decimal(str(taxa_ano)) / 12)
    return cenario


def projetar(
    analise: Analise,
    recuperavel_ano: Decimal = Decimal("0"),
    taxa_ano_nominal: float = 0.10,
    inflacao_ano: float = 0.045,
    taxa_retirada: float = 0.04,
) -> Projecao:
    """Monta os cenarios de multiplicacao do patrimonio.

    `recuperavel_ano` e quanto os vazamentos encontrados devolvem em doze
    meses; ele vira aporte extra no cenario "vazamentos fechados".
    """
    taxa_real_ano = taxa_real(taxa_ano_nominal, inflacao_ano)
    patrimonio = analise.carteira.patrimonio_liquido
    gasto = analise.gasto_medio
    renda = analise.renda_media

    # Quanto voce de fato consegue guardar hoje: sobra do mes mais o que ja
    # esta indo para investimento.
    aporte_atual = max(analise.sobra_media, Decimal("0")) + analise.aporte_medio
    numero_independencia = (
        _q(gasto * 12 / Decimal(str(taxa_retirada))) if taxa_retirada > 0 and gasto > 0 else Decimal("0")
    )

    projecao = Projecao(
        patrimonio_atual=_q(patrimonio),
        gasto_mensal=gasto,
        renda_mensal=renda,
        taxa_ano_nominal=taxa_ano_nominal,
        inflacao_ano=inflacao_ano,
        taxa_ano_real=taxa_real_ano,
        taxa_retirada=taxa_retirada,
        numero_independencia=numero_independencia,
    )

    cenarios = [
        _montar_cenario(
            "Ritmo atual",
            f"guardando {formatar_dinheiro(aporte_atual)} por mês, que é o que sobra hoje",
            aporte_atual,
            patrimonio,
            taxa_real_ano,
            numero_independencia,
        )
    ]

    if recuperavel_ano > 0:
        extra = _q(recuperavel_ano / 12)
        cenarios.append(
            _montar_cenario(
                "Vazamentos fechados",
                f"{formatar_dinheiro(aporte_atual)} + {formatar_dinheiro(extra)} que hoje vazam",
                aporte_atual + extra,
                patrimonio,
                taxa_real_ano,
                numero_independencia,
            )
        )

    if renda > 0:
        aumento = _q(renda * Decimal("0.20"))
        extra = _q(recuperavel_ano / 12) if recuperavel_ano > 0 else Decimal("0")
        cenarios.append(
            _montar_cenario(
                "Vazamentos fechados + 20% de renda",
                "vazamentos fechados e renda 20% maior, com o aumento inteiro virando aporte",
                aporte_atual + extra + aumento,
                patrimonio,
                taxa_real_ano,
                numero_independencia,
            )
        )

    projecao.cenarios = cenarios

    # Alavancas: o que muda mais o prazo de triplicar.
    if patrimonio > 0:
        alvo = patrimonio * 3
        base_meses = cenarios[0].meses_para_triplicar

        def prazo(aporte: Decimal, taxa: float) -> Optional[int]:
            return meses_ate(alvo, patrimonio, aporte, taxa_mensal(taxa))

        candidatos = [
            (
                "Cortar 10% do gasto mensal",
                f"+{formatar_dinheiro(_q(gasto * Decimal('0.10')))}/mês de aporte",
                prazo(aporte_atual + _q(gasto * Decimal("0.10")), taxa_real_ano),
            ),
            (
                "Aumentar a renda em 20%",
                f"+{formatar_dinheiro(_q(renda * Decimal('0.20')))}/mês, se o aumento não virar gasto",
                prazo(aporte_atual + _q(renda * Decimal("0.20")), taxa_real_ano),
            ),
            (
                "Dobrar o aporte mensal",
                f"{formatar_dinheiro(_q(aporte_atual * 2))}/mês",
                prazo(aporte_atual * 2, taxa_real_ano),
            ),
            (
                "Ganhar 2 pontos a mais de rentabilidade",
                f"{formatar_percentual(taxa_real_ano + 0.02)} real ao ano em vez de {formatar_percentual(taxa_real_ano)}",
                prazo(aporte_atual, taxa_real_ano + 0.02),
            ),
            (
                "Fechar todos os vazamentos",
                f"+{formatar_dinheiro(_q(recuperavel_ano / 12))}/mês",
                prazo(aporte_atual + _q(recuperavel_ano / 12), taxa_real_ano),
            ) if recuperavel_ano > 0 else None,
        ]
        projecao.alavancas = sorted(
            [c for c in candidatos if c and c[2] is not None],
            key=lambda c: c[2],
        )
        if base_meses is not None:
            projecao.observacoes.append(
                f"No ritmo atual o patrimônio triplica em {formatar_prazo(base_meses)}."
            )
    else:
        projecao.observacoes.append(
            "Sem patrimônio investido não dá para calcular 'triplicar': três vezes zero é zero. "
            "O primeiro alvo aqui é formar a reserva de emergência."
        )

    if aporte_atual <= 0:
        projecao.observacoes.append(
            "No período lido você gastou tudo o que entrou, então não há aporte para projetar. "
            "Os cenários abaixo mostram o que muda quando sobra dinheiro no mês."
        )

    projecao.observacoes.append(
        f"Números em valor real: rentabilidade de {formatar_percentual(taxa_ano_nominal)} ao ano com inflação de "
        f"{formatar_percentual(inflacao_ano)} dá {formatar_percentual(taxa_real_ano)} de ganho real. "
        "Triplicar aqui significa triplicar o poder de compra, não só o número na tela."
    )
    return projecao


def objetivo_triplicar_renda(analise: Analise, projecao: Projecao) -> dict:
    """Traduz 'triplicar os ganhos' em patrimonio e prazo.

    Renda passiva no lugar do trabalho: para a renda total triplicar sem
    trabalhar mais, o patrimonio precisa pagar duas vezes a renda de hoje.
    """
    renda = analise.renda_media
    if renda <= 0 or projecao.taxa_retirada <= 0:
        return {}

    alvo_substituir = _q(renda * 12 / Decimal(str(projecao.taxa_retirada)))
    alvo_triplicar = _q(alvo_substituir * 2)
    base = projecao.base
    if not base:
        return {}

    taxa_mes = taxa_mensal(projecao.taxa_ano_real)
    return {
        "renda_atual": renda,
        "patrimonio_para_substituir": alvo_substituir,
        "prazo_substituir": meses_ate(alvo_substituir, projecao.patrimonio_atual, base.aporte_mensal, taxa_mes),
        "patrimonio_para_triplicar": alvo_triplicar,
        "prazo_triplicar": meses_ate(alvo_triplicar, projecao.patrimonio_atual, base.aporte_mensal, taxa_mes),
    }


def serie_projecao(cenario: Cenario, anos: int = 20) -> list[tuple[int, Decimal]]:
    """Serie ano a ano do patrimonio, para desenhar o grafico."""
    taxa_mes = taxa_mensal(cenario.taxa_ano_real)
    return [
        (ano, patrimonio_em(ano * 12, cenario.patrimonio_inicial, cenario.aporte_mensal, taxa_mes))
        for ano in range(0, anos + 1)
    ]
