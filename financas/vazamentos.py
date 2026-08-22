"""Deteccao de vazamentos: onde o dinheiro sai sem virar nada.

Cada vazamento traz o valor estimado em doze meses, a evidencia que o
sustenta e a acao correspondente. Nada aqui e chute: tudo sai dos
lancamentos lidos.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional

from .analise import Analise, Recorrencia
from .categorias import nome_categoria
from .modelos import Carteira
from .utils import formatar_dinheiro, formatar_percentual, normalizar, numero_br

CENTAVO = Decimal("0.01")

# Familias de servico que costumam se sobrepor.
FAMILIAS = {
    "streaming de vídeo": ("netflix", "disney", "hbo", "max", "prime video", "amazon prime", "globoplay", "paramount", "star", "telecine", "looke", "apple tv", "crunchyroll", "mubi"),
    "streaming de música": ("spotify", "deezer", "tidal", "apple music", "youtube premium", "amazon music"),
    "armazenamento em nuvem": ("icloud", "google one", "dropbox", "onedrive", "mega", "box com"),
    "academia": ("smart fit", "bluefit", "selfit", "bodytech", "gympass", "totalpass", "crossfit", "academia"),
    "delivery de comida": ("ifood", "rappi", "uber eats", "99food"),
    "assistente de IA": ("chatgpt", "openai", "claude", "anthropic", "gemini advanced", "copilot", "perplexity"),
}


@dataclass
class Vazamento:
    """Um ponto de perda de dinheiro, com tamanho e acao."""

    chave: str
    titulo: str
    valor_ano: Decimal                    # perda estimada em 12 meses
    impacto: str                          # alto | medio | baixo
    evidencia: list[str] = field(default_factory=list)
    acao: str = ""
    recuperavel: Decimal = Decimal("0")   # quanto da pra recuperar de fato


def _q(valor) -> Decimal:
    return Decimal(valor).quantize(CENTAVO)


def _impacto(valor_ano: Decimal, renda_anual: Decimal) -> str:
    """Classifica o tamanho do vazamento em relacao a renda."""
    if renda_anual <= 0:
        return "medio"
    fatia = valor_ano / renda_anual
    if fatia >= Decimal("0.03"):
        return "alto"
    if fatia >= Decimal("0.01"):
        return "medio"
    return "baixo"


def _familia_de(texto: str) -> Optional[str]:
    alvo = normalizar(texto)
    for familia, marcas in FAMILIAS.items():
        if any(marca in alvo for marca in marcas):
            return familia
    return None


def _juros_e_tarifas(analise: Analise, renda_anual: Decimal) -> Optional[Vazamento]:
    """Juros, multas, IOF, anuidade e tarifa: perda pura."""
    linha = next((l for l in analise.categorias if l.categoria == "tarifas_juros"), None)
    if not linha or linha.total <= 0:
        return None

    detalhes: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for transacao in analise.carteira.transacoes:
        if transacao.categoria == "tarifas_juros" and transacao.saida:
            detalhes[transacao.comerciante] += transacao.modulo
    principais = sorted(detalhes.items(), key=lambda i: i[1], reverse=True)[:5]

    anual = _q(linha.media_mensal * 12)
    return Vazamento(
        chave="juros_tarifas",
        titulo="Juros, tarifas e multas",
        valor_ano=anual,
        impacto="alto" if anual > 0 else "baixo",
        evidencia=[f"{formatar_dinheiro(linha.media_mensal)}/mês em média, em {linha.quantidade} cobrança(s) no período"]
        + [f"{nome}: {formatar_dinheiro(valor)}" for nome, valor in principais],
        acao="Dinheiro que sai sem virar nada. Zerar a tarifa da conta, cortar a anuidade e sair do rotativo devolvem isso quase por inteiro.",
        recuperavel=_q(anual * Decimal("0.9")),
    )


def _assinaturas(analise: Analise, renda_anual: Decimal) -> list[Vazamento]:
    """Peso das assinaturas ativas, servicos duplicados e reajustes."""
    vazamentos: list[Vazamento] = []
    ativas = [
        r for r in analise.recorrencias
        if r.ativa
        and not r.parcelada
        and r.categoria in {"assinaturas", "lazer", "educacao", "trabalho"}
        and (r.estavel or r.categoria == "assinaturas")
    ]
    if not ativas:
        return vazamentos

    custo_anual = _q(sum((r.custo_anual for r in ativas), Decimal("0")))
    if custo_anual > 0:
        vazamentos.append(
            Vazamento(
                chave="assinaturas",
                titulo=f"{len(ativas)} assinatura(s) ativa(s)",
                valor_ano=custo_anual,
                impacto=_impacto(custo_anual, renda_anual),
                evidencia=[
                    f"{r.comerciante}: {formatar_dinheiro(r.valor_tipico)}/mês ({formatar_dinheiro(r.custo_anual)}/ano)"
                    for r in ativas[:10]
                ],
                acao="Cobrança automática é a mais fácil de esquecer. Passe essa lista e cancele o que você não usou nas últimas quatro semanas.",
                recuperavel=_q(custo_anual * Decimal("0.3")),
            )
        )

    # Servicos da mesma familia cobrados ao mesmo tempo.
    por_familia: dict[str, list[Recorrencia]] = defaultdict(list)
    for recorrencia in ativas:
        familia = _familia_de(recorrencia.comerciante) or _familia_de(recorrencia.descricao)
        if familia:
            por_familia[familia].append(recorrencia)

    duplicados = {f: rs for f, rs in por_familia.items() if len(rs) > 1}
    if duplicados:
        # A economia realista e manter o mais caro e cortar os demais.
        economia = Decimal("0")
        evidencia = []
        for familia, itens in duplicados.items():
            ordenados = sorted(itens, key=lambda r: r.valor_tipico, reverse=True)
            economia += sum((r.custo_anual for r in ordenados[1:]), Decimal("0"))
            nomes = ", ".join(f"{r.comerciante} ({formatar_dinheiro(r.valor_tipico)})" for r in ordenados)
            evidencia.append(f"{familia}: {nomes}")
        vazamentos.append(
            Vazamento(
                chave="assinaturas_sobrepostas",
                titulo="Serviços sobrepostos pagos ao mesmo tempo",
                valor_ano=_q(economia),
                impacto=_impacto(_q(economia), renda_anual),
                evidencia=evidencia,
                acao="Manter um por família e alternar quando enjoar. Dificilmente você usa dois ao mesmo tempo no mesmo mês.",
                recuperavel=_q(economia),
            )
        )

    # Assinatura que subiu de preco sem aviso.
    reajustadas = []
    for recorrencia in ativas:
        historico = [
            t for t in analise.carteira.transacoes
            if t.saida and t.comerciante == recorrencia.comerciante
        ]
        historico.sort(key=lambda t: t.data)
        if len(historico) >= 4:
            antigo = historico[0].modulo
            novo = historico[-1].modulo
            if antigo > 0 and novo > antigo * Decimal("1.15"):
                reajustadas.append((recorrencia, antigo, novo))

    if reajustadas:
        extra = sum(((novo - antigo) * 12 for _, antigo, novo in reajustadas), Decimal("0"))
        vazamentos.append(
            Vazamento(
                chave="assinaturas_reajustadas",
                titulo="Assinaturas que subiram de preço no período",
                valor_ano=_q(extra),
                impacto=_impacto(_q(extra), renda_anual),
                evidencia=[
                    f"{r.comerciante}: de {formatar_dinheiro(antigo)} para {formatar_dinheiro(novo)} "
                    f"(+{formatar_percentual(float((novo - antigo) / antigo))})"
                    for r, antigo, novo in reajustadas
                ],
                acao="Reajuste silencioso é o jeito mais comum de perder dinheiro sem perceber. Renegocie ou troque de plano.",
                recuperavel=_q(extra),
            )
        )
    return vazamentos


def _parcelamentos(analise: Analise, renda_anual: Decimal) -> Optional[Vazamento]:
    """Compras parceladas ja comprometem a renda dos proximos meses."""
    parcelas = [t for t in analise.carteira.transacoes if t.parcela and t.saida]
    if not parcelas:
        return None

    ultimo_mes = max(t.mes for t in analise.carteira.transacoes)
    em_aberto: dict[str, tuple] = {}
    for transacao in parcelas:
        if transacao.mes != ultimo_mes:
            continue
        try:
            atual, total = (int(p) for p in transacao.parcela.split("/"))
        except (ValueError, AttributeError):
            continue
        restantes = max(total - atual, 0)
        if restantes:
            em_aberto[transacao.comerciante] = (transacao.modulo, restantes, transacao.descricao)

    if not em_aberto:
        return None

    compromisso = sum((valor * restantes for valor, restantes, _ in em_aberto.values()), Decimal("0"))
    mensal = sum((valor for valor, _, _ in em_aberto.values()), Decimal("0"))
    return Vazamento(
        chave="parcelamentos",
        titulo="Renda futura já comprometida com parcelas",
        valor_ano=_q(min(compromisso, mensal * 12)),
        impacto=_impacto(_q(mensal * 12), renda_anual),
        evidencia=[f"{formatar_dinheiro(mensal)}/mês de parcelas correndo agora"]
        + [
            f"{nome}: {formatar_dinheiro(valor)} x {restantes} restante(s) = {formatar_dinheiro(valor * restantes)}"
            for nome, (valor, restantes, _) in sorted(em_aberto.items(), key=lambda i: i[1][0] * i[1][1], reverse=True)[:8]
        ],
        acao=f"Total ainda a pagar: {formatar_dinheiro(compromisso)}. Não é perda, é renda que já tem dono. Antes de parcelar de novo, olhe esse número.",
        recuperavel=Decimal("0"),
    )


def _dividas_caras(
    carteira: Carteira,
    renda_anual: Decimal,
    taxa_investimento: float,
    reserva_emergencia: Decimal = Decimal("0"),
) -> Optional[Vazamento]:
    """Divida cara enquanto sobra dinheiro aplicado rendendo menos."""
    dividas = [d for d in carteira.dividas if d.juros_mes > 0]
    if not dividas:
        return None

    custo = sum((d.custo_anual for d in dividas), Decimal("0"))
    liquidez_bruta = sum(
        (i.valor_atual for i in carteira.investimentos if (i.liquidez_dias or 0) <= 30),
        Decimal("0"),
    )
    # A reserva de emergencia nao entra nessa conta: quitar divida com ela
    # troca um problema caro por um problema pior.
    liquidez = max(liquidez_bruta - reserva_emergencia, Decimal("0"))

    evidencia = [
        f"{d.nome}: {formatar_dinheiro(d.saldo_devedor)} a {formatar_percentual(d.juros_mes)} ao mês "
        f"= {formatar_dinheiro(d.custo_anual)}/ano de juros"
        for d in sorted(dividas, key=lambda d: d.custo_anual, reverse=True)
    ]

    acao = "Quitar a dívida mais cara primeiro rende mais do que qualquer investimento seguro."
    recuperavel = _q(custo)
    if liquidez > 0:
        aplicavel = min(liquidez, sum((d.saldo_devedor for d in dividas), Decimal("0")))
        ganho = aplicavel * Decimal(str(max(dividas, key=lambda d: d.juros_mes).juros_mes * 12 - taxa_investimento))
        if ganho > 0:
            evidencia.append(
                f"sobram {formatar_dinheiro(liquidez)} com liquidez em até 30 dias mesmo depois de separar "
                f"{formatar_dinheiro(reserva_emergencia)} de reserva de emergência, rendendo cerca de "
                f"{formatar_percentual(taxa_investimento)} ao ano"
            )
            acao = (
                f"Usar {formatar_dinheiro(aplicavel)} do que está aplicado para quitar a dívida cara "
                f"deixa cerca de {formatar_dinheiro(_q(ganho))}/ano no seu bolso — "
                "depois de garantir a reserva de emergência, nunca antes."
            )
            recuperavel = _q(ganho)

    return Vazamento(
        chave="dividas_caras",
        titulo="Juros de dívida acima do que seu dinheiro rende",
        valor_ano=_q(custo),
        impacto="alto",
        evidencia=evidencia,
        acao=acao,
        recuperavel=recuperavel,
    )


def _dinheiro_parado(analise: Analise, taxa_referencia: float) -> Optional[Vazamento]:
    """Saldo grande parado ou aplicado abaixo da taxa basica."""
    carteira = analise.carteira
    parados = [
        i for i in carteira.investimentos
        if (i.rendimento_ano is not None and i.rendimento_ano < taxa_referencia * 0.8)
        or normalizar(i.classe) in {"caixa", "conta_corrente", "poupanca"}
    ]
    if not parados:
        return None

    total = sum((i.valor_atual for i in parados), Decimal("0"))
    if total <= 0:
        return None

    # Reserva de emergencia legitima: 6 meses de gasto pode ficar liquida.
    reserva = analise.gasto_medio * 6
    excedente = max(total - reserva, Decimal("0"))
    perda = Decimal("0")
    evidencia = []
    for posicao in parados:
        taxa = posicao.rendimento_ano if posicao.rendimento_ano is not None else 0.0
        evidencia.append(
            f"{posicao.nome} ({posicao.classe}): {formatar_dinheiro(posicao.valor_atual)} rendendo "
            f"{formatar_percentual(taxa)} ao ano"
        )
        perda += posicao.valor_atual * Decimal(str(max(taxa_referencia - taxa, 0.0)))

    if excedente <= 0:
        evidencia.append(
            f"esse valor cabe dentro de uma reserva de emergência de seis meses ({formatar_dinheiro(reserva)}), "
            "então parte dele está parada de propósito"
        )

    perda_ajustada = _q(perda * (excedente / total)) if total else Decimal("0")
    if perda_ajustada <= 0:
        return None

    return Vazamento(
        chave="dinheiro_parado",
        titulo="Dinheiro rendendo abaixo da taxa básica",
        valor_ano=perda_ajustada,
        impacto=_impacto(perda_ajustada, analise.renda_media * 12),
        evidencia=evidencia,
        acao=(
            f"Mantenha {formatar_dinheiro(reserva)} líquidos como reserva e leve o excedente "
            f"({formatar_dinheiro(excedente)}) para algo que renda ao menos a taxa básica "
            f"({formatar_percentual(taxa_referencia)} ao ano)."
        ),
        recuperavel=perda_ajustada,
    )


def _gasto_por_impulso(analise: Analise, renda_anual: Decimal) -> Optional[Vazamento]:
    """Delivery e comer fora somados: muitos valores pequenos viram um grande."""
    linha = next((l for l in analise.categorias if l.categoria == "alimentacao_fora"), None)
    if not linha or linha.total <= 0:
        return None

    mercado = next((l for l in analise.categorias if l.categoria == "mercado"), None)
    anual = _q(linha.media_mensal * 12)
    evidencia = [
        f"{formatar_dinheiro(linha.media_mensal)}/mês em {linha.quantidade} lançamento(s) no período",
        f"{formatar_percentual(linha.fatia)} de tudo que você gasta",
    ]
    if mercado and mercado.total > 0:
        proporcao = float(linha.total / mercado.total)
        evidencia.append(
            f"é {numero_br(proporcao)}x o que você gasta de mercado "
            f"({formatar_dinheiro(mercado.media_mensal)}/mês)"
        )

    # So vira alerta quando pesa de verdade no orcamento.
    if renda_anual > 0 and anual / renda_anual < Decimal("0.05"):
        return None

    return Vazamento(
        chave="alimentacao_fora",
        titulo="Comer fora e delivery",
        valor_ano=anual,
        impacto=_impacto(anual, renda_anual),
        evidencia=evidencia,
        acao=(
            "Não é para zerar. Cortar um terço dessa categoria libera "
            f"{formatar_dinheiro(_q(anual / 3))} por ano sem mudar seu padrão de vida."
        ),
        recuperavel=_q(anual / 3),
    )


def _saques(analise: Analise, renda_anual: Decimal) -> Optional[Vazamento]:
    """Saque em dinheiro some do rastreamento e costuma esconder gasto."""
    saques = [t for t in analise.carteira.transacoes if t.categoria == "saque" and t.saida]
    if not saques:
        return None
    total = sum((t.modulo for t in saques), Decimal("0"))
    anual = _q(total / analise.n_meses * 12)
    if renda_anual > 0 and anual / renda_anual < Decimal("0.02"):
        return None
    return Vazamento(
        chave="saques",
        titulo="Dinheiro sacado que some do controle",
        valor_ano=anual,
        impacto=_impacto(anual, renda_anual),
        evidencia=[f"{len(saques)} saque(s), {formatar_dinheiro(total)} no período"],
        acao="Todo saque vira um ponto cego no extrato. Pagar no cartão ou no Pix mantém o gasto visível e categorizado.",
        recuperavel=Decimal("0"),
    )


def _inflacao_de_estilo(analise: Analise, renda_anual: Decimal) -> Optional[Vazamento]:
    """Categorias que cresceram bem acima da media dos meses anteriores."""
    if len(analise.meses) < 3:
        return None

    subiram = [
        l for l in analise.categorias
        if l.variacao is not None and l.variacao > 0.35 and l.media_mensal > 0 and l.categoria != "tarifas_juros"
    ]
    if not subiram:
        return None

    subiram.sort(key=lambda l: l.media_mensal * Decimal(str(l.variacao)), reverse=True)
    excesso = sum(
        (l.media_mensal * Decimal(str(l.variacao)) / (1 + Decimal(str(l.variacao))) * 12 for l in subiram[:5]),
        Decimal("0"),
    )
    return Vazamento(
        chave="inflacao_estilo",
        titulo="Categorias que cresceram no último mês",
        valor_ano=_q(excesso),
        impacto=_impacto(_q(excesso), renda_anual),
        evidencia=[
            f"{l.nome}: {formatar_dinheiro(l.media_mensal)}/mês na média, "
            f"{formatar_percentual(l.variacao)} acima no último mês"
            for l in subiram[:5]
        ],
        acao="Aumento pontual é normal. Aumento que se repete vira o novo padrão de vida e come o aumento de renda antes dele chegar.",
        recuperavel=_q(excesso / 2),
    )


def _nao_classificado(analise: Analise, renda_anual: Decimal) -> Optional[Vazamento]:
    """Gasto que nao deu para identificar tambem e ponto cego."""
    linha = next((l for l in analise.categorias if l.categoria == "nao_classificado"), None)
    if not linha or linha.fatia < 0.10:
        return None
    anual = _q(linha.media_mensal * 12)
    return Vazamento(
        chave="nao_classificado",
        titulo="Gasto sem identificação",
        valor_ano=anual,
        impacto="medio",
        evidencia=[
            f"{formatar_percentual(linha.fatia)} do gasto total ({formatar_dinheiro(linha.media_mensal)}/mês) "
            f"não casou com nenhuma regra"
        ],
        acao="Rode com --regras para ensinar os estabelecimentos que faltam. A lista de sugestões está no fim do relatório.",
        recuperavel=Decimal("0"),
    )


def encontrar_vazamentos(analise: Analise, taxa_referencia: float = 0.10) -> list[Vazamento]:
    """Roda todos os detectores e ordena pelo tamanho do vazamento.

    `taxa_referencia` e a taxa basica anual usada para medir custo de
    oportunidade do dinheiro parado (padrao: 10% ao ano).
    """
    renda_anual = analise.renda_media * 12
    encontrados: list[Optional[Vazamento]] = [
        _juros_e_tarifas(analise, renda_anual),
        _dividas_caras(analise.carteira, renda_anual, taxa_referencia, analise.gasto_medio * 6),
        _parcelamentos(analise, renda_anual),
        _dinheiro_parado(analise, taxa_referencia),
        _gasto_por_impulso(analise, renda_anual),
        _saques(analise, renda_anual),
        _inflacao_de_estilo(analise, renda_anual),
        _nao_classificado(analise, renda_anual),
    ]
    encontrados.extend(_assinaturas(analise, renda_anual))

    vazamentos = [v for v in encontrados if v and v.valor_ano > 0]
    ordem = {"alto": 0, "medio": 1, "baixo": 2}
    vazamentos.sort(key=lambda v: (ordem.get(v.impacto, 3), -float(v.valor_ano)))
    return vazamentos


def total_recuperavel(vazamentos: list[Vazamento]) -> Decimal:
    """Soma do que da para recuperar de verdade, em doze meses."""
    return _q(sum((v.recuperavel for v in vazamentos), Decimal("0")))
