"""Saída em texto para o terminal."""

from __future__ import annotations

from decimal import Decimal
from typing import Optional

from .analise import Analise, fluxo_por_origem, maiores_comerciantes, maiores_gastos
from .categorias import cobertura, nome_categoria, sugerir_regras
from .projecao import Projecao, formatar_prazo, objetivo_triplicar_renda
from .utils import formatar_dinheiro, formatar_percentual, numero_br, plural_meses, rotulo_competencia
from .vazamentos import Vazamento, total_recuperavel

LARGURA = 78


def _titulo(texto: str) -> str:
    return f"\n{texto.upper()}\n{'=' * min(len(texto), LARGURA)}"


def _subtitulo(texto: str) -> str:
    return f"\n{texto}\n{'-' * min(len(texto), LARGURA)}"


def _barra(fracao: float, largura: int = 24) -> str:
    cheios = max(0, min(largura, round(fracao * largura)))
    return "#" * cheios + "." * (largura - cheios)


def _sinal(variacao: Optional[float]) -> str:
    if variacao is None:
        return ""
    if variacao > 0.05:
        return f"  (subiu {formatar_percentual(variacao, 0)})"
    if variacao < -0.05:
        return f"  (caiu {formatar_percentual(abs(variacao), 0)})"
    return "  (estável)"


def montar_texto(analise: Analise, vazamentos: list[Vazamento], projecao: Projecao) -> str:
    """Monta o relatório completo em texto puro."""
    linhas: list[str] = []
    carteira = analise.carteira

    # --- Cabecalho ---------------------------------------------------
    periodo = "sem lançamentos"
    if analise.inicio and analise.fim:
        periodo = f"{analise.inicio.strftime('%d/%m/%Y')} a {analise.fim.strftime('%d/%m/%Y')}"
    linhas.append("=" * LARGURA)
    linhas.append("RAIO-X DAS SUAS FINANÇAS".center(LARGURA))
    linhas.append(f"{periodo}  |  {len(carteira.transacoes)} lançamentos  |  {plural_meses(analise.n_meses)}".center(LARGURA))
    linhas.append("=" * LARGURA)

    # --- Resumo ------------------------------------------------------
    linhas.append(_titulo("O retrato do mês"))
    linhas.append(f"  Entra em média       {formatar_dinheiro(analise.renda_media)}")
    linhas.append(f"  Sai em média         {formatar_dinheiro(analise.gasto_medio)}")
    linhas.append(f"  Sobra               {formatar_dinheiro(analise.sobra_media)}   ({formatar_percentual(analise.taxa_poupanca)} da renda)")
    if analise.aporte_medio > 0:
        linhas.append(f"  Vai para investir    {formatar_dinheiro(analise.aporte_medio)}")
    linhas.append("")
    linhas.append(f"  Patrimônio investido {formatar_dinheiro(carteira.patrimonio_investido)}")
    if carteira.total_dividas > 0:
        linhas.append(f"  Dívidas              {formatar_dinheiro(-carteira.total_dividas)}")
        linhas.append(f"  Patrimônio líquido   {formatar_dinheiro(carteira.patrimonio_liquido)}")
    folego = analise.meses_de_folego
    if folego is not None:
        linhas.append(f"  Fôlego               {numero_br(folego)} meses de vida sem nenhuma renda nova")

    if analise.taxa_poupanca < 0:
        linhas.append("\n  ATENÇÃO: você está gastando mais do que ganha no período lido.")
    elif analise.taxa_poupanca < 0.10:
        linhas.append("\n  Guardar menos de 10% da renda trava qualquer projeção de longo prazo.")

    # --- Para onde vai o dinheiro ------------------------------------
    linhas.append(_titulo("Para onde o dinheiro está indo"))
    if not analise.categorias:
        linhas.append("  (sem gastos classificados no período)")
    for linha in analise.categorias[:14]:
        rotulo = linha.nome[:26].ljust(26)
        linhas.append(
            f"  {rotulo} {formatar_dinheiro(linha.media_mensal).rjust(14)}/mês  "
            f"{_barra(linha.fatia)} {formatar_percentual(linha.fatia, 0).rjust(5)}{_sinal(linha.variacao)}"
        )

    # --- Recebedores -------------------------------------------------
    ranking = maiores_comerciantes(carteira.transacoes, 10)
    if ranking:
        linhas.append(_subtitulo("Quem mais recebeu seu dinheiro"))
        for nome, total, quantidade in ranking:
            linhas.append(f"  {nome[:34].ljust(34)} {formatar_dinheiro(total).rjust(14)}  ({quantidade}x)")

    # --- Mes a mes ---------------------------------------------------
    if len(analise.meses) > 1:
        linhas.append(_subtitulo("Mês a mês"))
        linhas.append(f"  {'mês'.ljust(10)}{'entrou'.rjust(14)}{'saiu'.rjust(14)}{'sobrou'.rjust(14)}{'   guardou'}")
        for resumo in analise.meses:
            linhas.append(
                f"  {resumo.rotulo.ljust(10)}"
                f"{formatar_dinheiro(resumo.entradas).rjust(14)}"
                f"{formatar_dinheiro(resumo.saidas).rjust(14)}"
                f"{formatar_dinheiro(resumo.sobra).rjust(14)}"
                f"   {formatar_percentual(resumo.taxa_poupanca, 0).rjust(6)}"
            )

    # --- Recorrencias ------------------------------------------------
    ativas = [r for r in analise.recorrencias if r.ativa]
    if ativas:
        linhas.append(_titulo("O que se repete todo mês"))
        total_mes = sum((r.valor_tipico for r in ativas), Decimal("0"))
        linhas.append(
            f"  {len(ativas)} cobrança(s) recorrente(s), {formatar_dinheiro(total_mes)}/mês "
            f"= {formatar_dinheiro(total_mes * 12)}/ano\n"
        )
        for recorrencia in ativas[:16]:
            marca = " [parcelado]" if recorrencia.parcelada else ""
            linhas.append(
                f"  {recorrencia.comerciante[:30].ljust(30)} {formatar_dinheiro(recorrencia.valor_tipico).rjust(12)}/mês  "
                f"{recorrencia.meses_distintos} meses  {nome_categoria(recorrencia.categoria)[:18]}{marca}"
            )

    # --- Vazamentos --------------------------------------------------
    linhas.append(_titulo("Onde você está perdendo dinheiro"))
    if not vazamentos:
        linhas.append("  Nenhum vazamento relevante apareceu nos dados lidos.")
    else:
        recuperavel = total_recuperavel(vazamentos)
        linhas.append(
            f"  Somando tudo, dá para recuperar cerca de {formatar_dinheiro(recuperavel)} por ano "
            f"({formatar_dinheiro(recuperavel / 12)}/mês).\n"
        )
        for indice, vazamento in enumerate(vazamentos, start=1):
            linhas.append(
                f"  {indice}. [{vazamento.impacto.upper()}] {vazamento.titulo} "
                f"-- {formatar_dinheiro(vazamento.valor_ano)}/ano"
            )
            for evidencia in vazamento.evidencia[:6]:
                linhas.append(f"       . {evidencia}")
            if vazamento.acao:
                linhas.append(f"       -> {vazamento.acao}")
            linhas.append("")

    # --- Maiores gastos ----------------------------------------------
    recorrentes = {r.comerciante for r in analise.recorrencias}
    maiores = maiores_gastos(carteira.transacoes, 8, ignorar=recorrentes)
    if maiores:
        linhas.append(_subtitulo("Maiores gastos fora do que já se repete todo mês"))
        for transacao in maiores:
            linhas.append(
                f"  {transacao.data.strftime('%d/%m')}  {formatar_dinheiro(transacao.modulo).rjust(14)}  "
                f"{transacao.descricao[:38]}"
            )

    # --- Projecao ----------------------------------------------------
    linhas.append(_titulo("Em quanto tempo o dinheiro multiplica"))
    for observacao in projecao.observacoes:
        linhas.append(f"  {observacao}")
    linhas.append("")
    for cenario in projecao.cenarios:
        linhas.append(f"  {cenario.nome} -- {cenario.descricao}")
        linhas.append(f"      dobra em     {cenario.prazo_dobrar}")
        linhas.append(f"      triplica em  {cenario.prazo_triplicar}")
        linhas.append(
            f"      em 10 anos   {formatar_dinheiro(cenario.patrimonio_10_anos)} "
            f"(renda passiva de {formatar_dinheiro(cenario.renda_passiva_10_anos)}/mês)"
        )
        linhas.append("")

    if projecao.numero_independencia > 0:
        linhas.append(
            f"  Para nunca mais depender de trabalhar mantendo esse padrão de vida "
            f"({formatar_dinheiro(projecao.gasto_mensal)}/mês), você precisa de "
            f"{formatar_dinheiro(projecao.numero_independencia)}."
        )
        base = projecao.base
        if base and base.meses_para_independencia is not None:
            linhas.append(f"  No ritmo atual isso chega em {formatar_prazo(base.meses_para_independencia)}.")

    triplicar_renda = objetivo_triplicar_renda(analise, projecao)
    if triplicar_renda:
        linhas.append(_subtitulo("E se 'triplicar os ganhos' for triplicar a renda?"))
        linhas.append(
            f"  Sua renda hoje: {formatar_dinheiro(triplicar_renda['renda_atual'])}/mês.\n"
            f"  Para o patrimônio pagar essa renda sozinho: "
            f"{formatar_dinheiro(triplicar_renda['patrimonio_para_substituir'])} "
            f"({formatar_prazo(triplicar_renda['prazo_substituir'])}).\n"
            f"  Para a renda total triplicar sem trabalhar mais: "
            f"{formatar_dinheiro(triplicar_renda['patrimonio_para_triplicar'])} "
            + (
                "(o ritmo atual não alcança)."
                if triplicar_renda["prazo_triplicar"] is None
                else f"({formatar_prazo(triplicar_renda['prazo_triplicar'])})."
            )
        )
        linhas.append(
            "  Por esse caminho é devagar. Em prazo curto a renda triplica aumentando o quanto"
            "\n  você ganha por hora de trabalho, não o rendimento sobre o que já foi guardado."
        )

    if projecao.alavancas:
        linhas.append(_subtitulo("O que encurta mais o prazo"))
        for nome, detalhe, meses in projecao.alavancas:
            linhas.append(f"  {nome[:42].ljust(42)} triplica em {formatar_prazo(meses).ljust(20)} ({detalhe})")

    # --- Qualidade dos dados ------------------------------------------
    indice = cobertura(carteira.transacoes)
    linhas.append(_titulo("Qualidade da leitura"))
    linhas.append(f"  {formatar_percentual(indice)} dos lançamentos foram classificados automaticamente.")
    origens = fluxo_por_origem(carteira.transacoes)
    if origens:
        linhas.append("")
        linhas.append(f"  {'arquivo'.ljust(32)}{'entrou'.rjust(16)}{'saiu'.rjust(16)}")
        for origem, entradas, saidas in origens:
            linhas.append(
                f"  {origem[:32].ljust(32)}{formatar_dinheiro(entradas).rjust(16)}"
                f"{formatar_dinheiro(saidas).rjust(16)}"
            )
        linhas.append("  Se faltar uma conta ou um cartão seu nessa lista, o retrato está incompleto.")

    sugestoes = sugerir_regras(carteira.transacoes)
    if sugestoes:
        linhas.append("  Estabelecimentos que valeria a pena ensinar (arquivo --regras):")
        for nome, quantidade, volume in sugestoes[:10]:
            linhas.append(f"    . {nome[:34].ljust(34)} {quantidade}x  {formatar_dinheiro(volume)}")
    if carteira.avisos:
        linhas.append("\n  Avisos da leitura dos arquivos:")
        for aviso in carteira.avisos:
            linhas.append(f"    . {aviso}")

    linhas.append("")
    linhas.append("-" * LARGURA)
    linhas.append("Isto é organização de dados, não recomendação de investimento.")
    linhas.append("-" * LARGURA)
    return "\n".join(linhas)
