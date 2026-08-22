"""Relatório em HTML: um arquivo único, sem dependência externa.

Os gráficos são SVG escritos à mão e as cores vêm de variáveis CSS, então
a página funciona no tema claro e no escuro sem script nenhum.
"""

from __future__ import annotations

import html
from decimal import Decimal
from typing import Optional

from .analise import Analise, fluxo_por_origem, maiores_comerciantes
from .categorias import cobertura, nome_categoria, sugerir_regras
from .projecao import Projecao, formatar_prazo, objetivo_triplicar_renda, serie_projecao
from .utils import (
    formatar_dinheiro,
    formatar_dinheiro_curto,
    formatar_percentual,
    numero_br,
    plural_meses,
)
from .vazamentos import Vazamento, total_recuperavel

FONTES = (
    "https://fonts.googleapis.com/css2?"
    "family=Newsreader:ital,opsz,wght@0,6..72,400;0,600;1,6..72,400&"
    "family=Karla:wght@400;500;700&"
    "family=JetBrains+Mono:wght@400;600&display=swap"
)

ESTILO = """
:root {
  --ground: #f2f5f3;
  --surface: #ffffff;
  --surface-2: #e9efec;
  --ink: #101d1b;
  --ink-soft: #3c4d4a;
  --muted: #6b7d79;
  --hairline: #d3ded9;
  --accent: #0e5a51;
  --accent-soft: #cfe4df;
  --alto: #a8382c;
  --medio: #ab6f13;
  --baixo: #4a6b63;
  --positivo: #2b6f52;
  --negativo: #a8382c;
  --display: "Newsreader", Georgia, "Times New Roman", serif;
  --body: "Karla", "Helvetica Neue", Arial, sans-serif;
  --mono: "JetBrains Mono", "SF Mono", Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    --ground: #0b1413;
    --surface: #121e1c;
    --surface-2: #182725;
    --ink: #e6efec;
    --ink-soft: #b8c8c4;
    --muted: #859994;
    --hairline: #243935;
    --accent: #52c3ac;
    --accent-soft: #1b3a35;
    --alto: #e87c6c;
    --medio: #dda94e;
    --baixo: #8fa8a2;
    --positivo: #63c194;
    --negativo: #e87c6c;
  }
}
:root[data-theme="dark"] {
  --ground: #0b1413;
  --surface: #121e1c;
  --surface-2: #182725;
  --ink: #e6efec;
  --ink-soft: #b8c8c4;
  --muted: #859994;
  --hairline: #243935;
  --accent: #52c3ac;
  --accent-soft: #1b3a35;
  --alto: #e87c6c;
  --medio: #dda94e;
  --baixo: #8fa8a2;
  --positivo: #63c194;
  --negativo: #e87c6c;
}

* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--ground);
  color: var(--ink);
  font-family: var(--body);
  font-size: 16px;
  line-height: 1.6;
  -webkit-font-smoothing: antialiased;
}
.pagina {
  max-width: 1060px;
  margin: 0 auto;
  padding: 48px 24px 96px;
  display: flex;
  flex-direction: column;
  gap: 56px;
}

/* --- cabecalho --- */
.capa { display: flex; flex-direction: column; gap: 14px; }
.capa h1 {
  font-family: var(--display);
  font-weight: 600;
  font-size: clamp(2.4rem, 6vw, 3.9rem);
  line-height: 1.02;
  letter-spacing: -0.02em;
  margin: 0;
  text-wrap: balance;
}
.capa .linha-fina {
  font-family: var(--display);
  font-style: italic;
  font-size: clamp(1.05rem, 2.4vw, 1.3rem);
  color: var(--ink-soft);
  max-width: 62ch;
  margin: 0;
}
.selo {
  font-family: var(--mono);
  font-size: 0.7rem;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--accent);
}

/* --- faixa de indicadores --- */
.faixa {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  border-top: 1px solid var(--hairline);
  border-bottom: 1px solid var(--hairline);
}
.indicador {
  padding: 22px 20px 22px 0;
  border-right: 1px solid var(--hairline);
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.indicador:last-child { border-right: none; }
.indicador .rotulo {
  font-family: var(--mono);
  font-size: 0.68rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--muted);
}
.indicador .figura {
  font-family: var(--display);
  font-size: clamp(1.5rem, 3.4vw, 2.05rem);
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}
.indicador .nota { font-size: 0.84rem; color: var(--muted); }
.pos { color: var(--positivo); }
.neg { color: var(--negativo); }

/* --- secoes --- */
section { display: flex; flex-direction: column; gap: 20px; }
.eyebrow {
  font-family: var(--mono);
  font-size: 0.7rem;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--muted);
  display: flex;
  align-items: center;
  gap: 12px;
}
.eyebrow::after {
  content: "";
  flex: 1;
  height: 1px;
  background: var(--hairline);
}
h2 {
  font-family: var(--display);
  font-weight: 600;
  font-size: clamp(1.6rem, 3.6vw, 2.2rem);
  line-height: 1.15;
  letter-spacing: -0.015em;
  margin: 0;
  text-wrap: balance;
}
h3 {
  font-family: var(--body);
  font-weight: 700;
  font-size: 1rem;
  margin: 0;
  letter-spacing: -0.005em;
}
p { margin: 0; max-width: 68ch; }
.dica { color: var(--ink-soft); }

/* --- tabelas --- */
.rolagem { overflow-x: auto; }
table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.92rem;
}
th {
  text-align: left;
  font-family: var(--mono);
  font-size: 0.67rem;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--muted);
  font-weight: 400;
  padding: 0 12px 8px 0;
  border-bottom: 1px solid var(--hairline);
  white-space: nowrap;
}
td {
  padding: 9px 12px 9px 0;
  border-bottom: 1px solid var(--hairline);
  vertical-align: baseline;
}
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; font-family: var(--mono); font-size: 0.85rem; }
tbody tr:last-child td { border-bottom: none; }

/* --- barras de categoria --- */
.categorias { display: flex; flex-direction: column; }
.categoria {
  display: grid;
  grid-template-columns: minmax(140px, 1.1fr) minmax(110px, auto) minmax(90px, 2fr) 58px;
  gap: 16px;
  align-items: center;
  padding: 11px 0;
  border-bottom: 1px solid var(--hairline);
}
.categoria:last-child { border-bottom: none; }
.categoria .valor { font-family: var(--mono); font-size: 0.86rem; font-variant-numeric: tabular-nums; text-align: right; }
.categoria .trilho { height: 9px; background: var(--surface-2); position: relative; }
.categoria .preenche { height: 100%; background: var(--accent); }
.categoria .fatia { font-family: var(--mono); font-size: 0.78rem; color: var(--muted); text-align: right; }
.tend { font-size: 0.75rem; font-family: var(--mono); }

/* --- vazamentos --- */
.vazamentos { display: flex; flex-direction: column; gap: 2px; }
.vazamento {
  background: var(--surface);
  border-left: 4px solid var(--baixo);
  padding: 20px 22px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.vazamento.alto { border-left-color: var(--alto); }
.vazamento.medio { border-left-color: var(--medio); }
.vazamento .topo {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 16px;
  flex-wrap: wrap;
}
.vazamento .identidade { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.vazamento .preco {
  font-family: var(--display);
  font-size: 1.45rem;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}
.vazamento .por-ano { font-family: var(--body); font-size: 0.72rem; color: var(--muted); }
.etiqueta {
  font-family: var(--mono);
  font-size: 0.62rem;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  padding: 3px 8px;
  border: 1px solid currentColor;
  color: var(--baixo);
  /* Filha de um flex em coluna estica sozinha na largura toda. */
  align-self: flex-start;
  white-space: nowrap;
}
.vazamento.alto .etiqueta { color: var(--alto); }
.vazamento.medio .etiqueta { color: var(--medio); }
.provas { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 4px; }
.provas li { font-size: 0.87rem; color: var(--ink-soft); padding-left: 16px; position: relative; }
.provas li::before { content: "—"; position: absolute; left: 0; color: var(--muted); }
.acao {
  font-family: var(--display);
  font-size: 1.02rem;
  line-height: 1.5;
  color: var(--ink);
  border-top: 1px solid var(--hairline);
  padding-top: 10px;
  max-width: 70ch;
}

/* --- cenarios --- */
.cenarios { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 1px; background: var(--hairline); border: 1px solid var(--hairline); }
.cenario { background: var(--surface); padding: 20px; display: flex; flex-direction: column; gap: 10px; }
.cenario h3 { font-size: 0.95rem; }
.cenario .sub { font-size: 0.82rem; color: var(--muted); }
.cenario dl { margin: 0; display: flex; flex-direction: column; gap: 7px; }
.cenario .par { display: flex; justify-content: space-between; gap: 10px; align-items: baseline; border-top: 1px solid var(--hairline); padding-top: 7px; }
.cenario dt { font-family: var(--mono); font-size: 0.66rem; letter-spacing: 0.1em; text-transform: uppercase; color: var(--muted); }
.cenario dd { margin: 0; font-family: var(--display); font-size: 1.05rem; text-align: right; font-variant-numeric: tabular-nums; }
.destaque { border: 1px solid var(--accent); background: var(--accent-soft); padding: 22px; display: flex; flex-direction: column; gap: 8px; }
.destaque .grande { font-family: var(--display); font-size: clamp(1.5rem, 4vw, 2.1rem); line-height: 1.15; }

figure { margin: 0; display: flex; flex-direction: column; gap: 8px; }
figcaption { font-size: 0.82rem; color: var(--muted); }
svg { display: block; width: 100%; height: auto; }
.legenda { display: flex; gap: 18px; flex-wrap: wrap; font-family: var(--mono); font-size: 0.72rem; color: var(--muted); }
.legenda span { display: flex; align-items: center; gap: 6px; }
.chip { width: 11px; height: 11px; display: inline-block; }

.rodape {
  border-top: 1px solid var(--hairline);
  padding-top: 20px;
  font-size: 0.83rem;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
@media (max-width: 640px) {
  .categoria { grid-template-columns: 1fr auto; }
  .categoria .trilho, .categoria .fatia { display: none; }
  .indicador { border-right: none; border-bottom: 1px solid var(--hairline); padding-right: 0; }
}
"""


def _e(texto) -> str:
    return html.escape(str(texto), quote=True)


def _classe_valor(valor: Decimal) -> str:
    return "pos" if valor > 0 else ("neg" if valor < 0 else "")


# ----------------------------------------------------------------------
# Graficos
# ----------------------------------------------------------------------

def _grafico_meses(analise: Analise) -> str:
    """Barras de entrada e saída por mês, com a linha de sobra."""
    meses = analise.meses
    if len(meses) < 2:
        return ""

    largura, altura = 960, 300
    margem_e, margem_d, margem_t, margem_b = 8, 8, 20, 34
    util_l = largura - margem_e - margem_d
    util_a = altura - margem_t - margem_b

    teto = max(
        max((float(m.entradas) for m in meses), default=1),
        max((float(m.saidas) for m in meses), default=1),
        1,
    )
    passo = util_l / len(meses)
    largura_barra = min(passo * 0.30, 46)

    partes = [f'<svg viewBox="0 0 {largura} {altura}" role="img" aria-label="Entradas e saídas por mês">']
    # Linhas-guia horizontais.
    for fracao in (0.25, 0.5, 0.75, 1.0):
        y = margem_t + util_a * (1 - fracao)
        partes.append(
            f'<line x1="{margem_e}" y1="{y:.1f}" x2="{largura - margem_d}" y2="{y:.1f}" '
            f'stroke="var(--hairline)" stroke-width="1"/>'
        )

    pontos = []
    for indice, mes in enumerate(meses):
        centro = margem_e + passo * (indice + 0.5)
        alt_e = util_a * float(mes.entradas) / teto
        alt_s = util_a * float(mes.saidas) / teto
        x_e = centro - largura_barra - 3
        x_s = centro + 3
        partes.append(
            f'<rect x="{x_e:.1f}" y="{margem_t + util_a - alt_e:.1f}" width="{largura_barra:.1f}" '
            f'height="{alt_e:.1f}" fill="var(--accent)" opacity="0.85"/>'
        )
        partes.append(
            f'<rect x="{x_s:.1f}" y="{margem_t + util_a - alt_s:.1f}" width="{largura_barra:.1f}" '
            f'height="{alt_s:.1f}" fill="var(--alto)" opacity="0.8"/>'
        )
        partes.append(
            f'<text x="{centro:.1f}" y="{altura - 12}" text-anchor="middle" '
            f'font-family="var(--mono)" font-size="12" fill="var(--muted)">{_e(mes.rotulo)}</text>'
        )
        sobra = float(mes.sobra)
        pontos.append((centro, margem_t + util_a - util_a * max(sobra, 0) / teto))

    caminho = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(pontos))
    partes.append(f'<path d="{caminho}" fill="none" stroke="var(--ink)" stroke-width="1.5" stroke-dasharray="4 3"/>')
    for x, y in pontos:
        partes.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="var(--ground)" stroke="var(--ink)" stroke-width="1.5"/>')
    partes.append("</svg>")

    legenda = (
        '<div class="legenda">'
        '<span><i class="chip" style="background:var(--accent)"></i>entrou</span>'
        '<span><i class="chip" style="background:var(--alto)"></i>saiu</span>'
        '<span><i class="chip" style="background:var(--ink)"></i>sobrou</span>'
        "</div>"
    )
    return f'<figure>{"".join(partes)}{legenda}</figure>'


def _grafico_projecao(projecao: Projecao) -> str:
    """Curvas de patrimônio por cenário ao longo de 20 anos."""
    if not projecao.cenarios:
        return ""
    series = [(c, serie_projecao(c, 20)) for c in projecao.cenarios]
    teto = max(float(valor) for _, serie in series for _, valor in serie) or 1

    largura, altura = 960, 330
    margem_e, margem_d, margem_t, margem_b = 8, 8, 16, 34
    util_l = largura - margem_e - margem_d
    util_a = altura - margem_t - margem_b
    # Cinza, verde e tinta: tres tons que se distinguem nos dois temas.
    cores = ["var(--muted)", "var(--accent)", "var(--ink)"]

    partes = [f'<svg viewBox="0 0 {largura} {altura}" role="img" aria-label="Projeção de patrimônio">']
    for fracao in (0.25, 0.5, 0.75, 1.0):
        y = margem_t + util_a * (1 - fracao)
        partes.append(
            f'<line x1="{margem_e}" y1="{y:.1f}" x2="{largura - margem_d}" y2="{y:.1f}" '
            f'stroke="var(--hairline)" stroke-width="1"/>'
        )
        partes.append(
            f'<text x="{margem_e + 4}" y="{y - 5:.1f}" font-family="var(--mono)" font-size="11" '
            f'fill="var(--muted)">{_e(formatar_dinheiro_curto(Decimal(str(teto * fracao))))}</text>'
        )

    # Marca do alvo de triplicar.
    if projecao.patrimonio_atual > 0:
        alvo = float(projecao.patrimonio_atual) * 3
        if alvo <= teto:
            y = margem_t + util_a * (1 - alvo / teto)
            partes.append(
                f'<line x1="{margem_e}" y1="{y:.1f}" x2="{largura - margem_d}" y2="{y:.1f}" '
                f'stroke="var(--medio)" stroke-width="1.5" stroke-dasharray="6 4"/>'
            )
            partes.append(
                f'<text x="{largura - margem_d - 4}" y="{y - 7:.1f}" text-anchor="end" '
                f'font-family="var(--mono)" font-size="11" fill="var(--medio)">patrimônio triplicado</text>'
            )

    for indice, (cenario, serie) in enumerate(series):
        cor = cores[indice % len(cores)]
        pontos = [
            (margem_e + util_l * ano / 20, margem_t + util_a * (1 - float(valor) / teto))
            for ano, valor in serie
        ]
        caminho = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(pontos))
        if indice == len(series) - 1:
            area = caminho + f" L{pontos[-1][0]:.1f},{margem_t + util_a:.1f} L{pontos[0][0]:.1f},{margem_t + util_a:.1f} Z"
            partes.append(f'<path d="{area}" fill="{cor}" opacity="0.10"/>')
        partes.append(f'<path d="{caminho}" fill="none" stroke="{cor}" stroke-width="2.2"/>')
        partes.append(f'<circle cx="{pontos[-1][0]:.1f}" cy="{pontos[-1][1]:.1f}" r="4" fill="{cor}"/>')

    for ano in (0, 5, 10, 15, 20):
        x = margem_e + util_l * ano / 20
        ancora = "start" if ano == 0 else ("end" if ano == 20 else "middle")
        partes.append(
            f'<text x="{x:.1f}" y="{altura - 12}" text-anchor="{ancora}" font-family="var(--mono)" '
            f'font-size="12" fill="var(--muted)">{"hoje" if ano == 0 else f"{ano} anos"}</text>'
        )
    partes.append("</svg>")

    legenda = '<div class="legenda">' + "".join(
        f'<span><i class="chip" style="background:{cores[i % len(cores)]}"></i>{_e(c.nome)}</span>'
        for i, (c, _) in enumerate(series)
    ) + "</div>"
    return f'<figure>{"".join(partes)}{legenda}</figure>'


# ----------------------------------------------------------------------
# Blocos de conteudo
# ----------------------------------------------------------------------

def _bloco_indicadores(analise: Analise, projecao: Projecao, recuperavel: Decimal) -> str:
    carteira = analise.carteira
    folego = analise.meses_de_folego
    indicadores = [
        ("entra por mês", formatar_dinheiro(analise.renda_media), f"média de {plural_meses(analise.n_meses)}", ""),
        ("sai por mês", formatar_dinheiro(analise.gasto_medio), "fora aportes e transferências", ""),
        ("sobra por mês", formatar_dinheiro(analise.sobra_media),
         f"{formatar_percentual(analise.taxa_poupanca)} da renda", _classe_valor(analise.sobra_media)),
        ("patrimônio líquido", formatar_dinheiro(carteira.patrimonio_liquido),
         f"{numero_br(folego)} meses de fôlego" if folego is not None else "investido menos dívidas", ""),
        ("vazando por ano", formatar_dinheiro(recuperavel),
         f"{formatar_dinheiro(recuperavel / 12)}/mês recuperáveis", "neg" if recuperavel > 0 else ""),
    ]
    celulas = "".join(
        f'<div class="indicador"><span class="rotulo">{_e(rotulo)}</span>'
        f'<span class="figura {classe}">{_e(valor)}</span>'
        f'<span class="nota">{_e(nota)}</span></div>'
        for rotulo, valor, nota, classe in indicadores
    )
    return f'<div class="faixa">{celulas}</div>'


def _bloco_categorias(analise: Analise) -> str:
    if not analise.categorias:
        return ""
    maior = max(float(l.media_mensal) for l in analise.categorias) or 1
    linhas = []
    for linha in analise.categorias[:16]:
        largura = float(linha.media_mensal) / maior * 100
        tendencia = ""
        if linha.variacao is not None and abs(linha.variacao) > 0.10:
            classe = "neg" if linha.variacao > 0 else "pos"
            seta = "▲" if linha.variacao > 0 else "▼"
            tendencia = f'<span class="tend {classe}">{seta} {_e(formatar_percentual(abs(linha.variacao), 0))}</span>'
        linhas.append(
            f'<div class="categoria">'
            f'<span>{_e(linha.nome)} {tendencia}</span>'
            f'<span class="valor">{_e(formatar_dinheiro(linha.media_mensal))}/mês</span>'
            f'<span class="trilho"><span class="preenche" style="width:{largura:.1f}%"></span></span>'
            f'<span class="fatia">{_e(formatar_percentual(linha.fatia, 0))}</span>'
            f"</div>"
        )
    return f'<div class="categorias">{"".join(linhas)}</div>'


def _bloco_vazamentos(vazamentos: list[Vazamento]) -> str:
    if not vazamentos:
        return '<p class="dica">Nenhum vazamento relevante apareceu nos dados lidos.</p>'
    cartoes = []
    for vazamento in vazamentos:
        provas = "".join(f"<li>{_e(prova)}</li>" for prova in vazamento.evidencia[:7])
        acao = f'<p class="acao">{_e(vazamento.acao)}</p>' if vazamento.acao else ""
        cartoes.append(
            f'<article class="vazamento {vazamento.impacto}">'
            f'<div class="topo"><div class="identidade"><h3>{_e(vazamento.titulo)}</h3>'
            f'<span class="etiqueta">impacto {_e(vazamento.impacto)}</span></div>'
            f'<span class="preco">{_e(formatar_dinheiro(vazamento.valor_ano))}'
            f'<span class="por-ano">/ano</span></span></div>'
            f'<ul class="provas">{provas}</ul>{acao}'
            f"</article>"
        )
    return f'<div class="vazamentos">{"".join(cartoes)}</div>'


def _bloco_recorrencias(analise: Analise) -> str:
    ativas = [r for r in analise.recorrencias if r.ativa][:18]
    if not ativas:
        return ""
    marca_parcelado = '<span class="tend">parcelado</span>'
    linhas = "".join(
        f"<tr><td>{_e(r.comerciante)} {marca_parcelado if r.parcelada else ''}</td>"
        f"<td>{_e(nome_categoria(r.categoria))}</td>"
        f'<td class="num">{_e(formatar_dinheiro(r.valor_tipico))}</td>'
        f'<td class="num">{_e(formatar_dinheiro(r.custo_anual))}</td>'
        f'<td class="num">{r.meses_distintos}</td></tr>'
        for r in ativas
    )
    total = sum((r.valor_tipico for r in ativas), Decimal("0"))
    return (
        '<div class="rolagem"><table>'
        '<thead><tr><th>cobrança</th><th>categoria</th><th class="num">por mês</th>'
        '<th class="num">por ano</th><th class="num">meses</th></tr></thead>'
        f"<tbody>{linhas}</tbody>"
        f'<tfoot><tr><td colspan="2"><strong>{len(ativas)} cobrança(s) ativa(s)</strong></td>'
        f'<td class="num"><strong>{_e(formatar_dinheiro(total))}</strong></td>'
        f'<td class="num"><strong>{_e(formatar_dinheiro(total * 12))}</strong></td>'
        f'<td class="num"></td></tr></tfoot>'
        "</table></div>"
    )


def _bloco_cenarios(projecao: Projecao) -> str:
    cartoes = []
    for cenario in projecao.cenarios:
        cartoes.append(
            f'<div class="cenario"><h3>{_e(cenario.nome)}</h3>'
            f'<span class="sub">{_e(cenario.descricao)}</span><dl>'
            f'<div class="par"><dt>dobra em</dt><dd>{_e(cenario.prazo_dobrar)}</dd></div>'
            f'<div class="par"><dt>triplica em</dt><dd>{_e(cenario.prazo_triplicar)}</dd></div>'
            f'<div class="par"><dt>em 10 anos</dt><dd>{_e(formatar_dinheiro(cenario.patrimonio_10_anos))}</dd></div>'
            f'<div class="par"><dt>renda passiva lá</dt><dd>{_e(formatar_dinheiro(cenario.renda_passiva_10_anos))}/mês</dd></div>'
            "</dl></div>"
        )
    return f'<div class="cenarios">{"".join(cartoes)}</div>'


def _bloco_alavancas(projecao: Projecao) -> str:
    if not projecao.alavancas:
        return ""
    linhas = "".join(
        f"<tr><td>{_e(nome)}</td><td>{_e(detalhe)}</td>"
        f'<td class="num">{_e(formatar_prazo(meses))}</td></tr>'
        for nome, detalhe, meses in projecao.alavancas
    )
    return (
        '<div class="rolagem"><table><thead><tr><th>alavanca</th><th>o que muda</th>'
        '<th class="num">triplica em</th></tr></thead>'
        f"<tbody>{linhas}</tbody></table></div>"
    )


def _bloco_comerciantes(analise: Analise) -> str:
    ranking = maiores_comerciantes(analise.carteira.transacoes, 12)
    if not ranking:
        return ""
    linhas = "".join(
        f"<tr><td>{_e(nome)}</td>"
        f'<td class="num">{_e(formatar_dinheiro(total))}</td>'
        f'<td class="num">{quantidade}x</td>'
        f'<td class="num">{_e(formatar_dinheiro(total / analise.n_meses))}/mês</td></tr>'
        for nome, total, quantidade in ranking
    )
    return (
        '<div class="rolagem"><table><thead><tr><th>quem recebeu</th><th class="num">total no período</th>'
        '<th class="num">vezes</th><th class="num">média mensal</th></tr></thead>'
        f"<tbody>{linhas}</tbody></table></div>"
    )


def _bloco_investimentos(analise: Analise) -> str:
    posicoes = sorted(analise.carteira.investimentos, key=lambda i: i.valor_atual, reverse=True)
    if not posicoes:
        return ""
    linhas = []
    for posicao in posicoes:
        rendimento = (
            formatar_percentual(posicao.rendimento_ano) if posicao.rendimento_ano is not None else "—"
        )
        classe = ""
        if posicao.rendimento_ano is not None:
            classe = "pos" if posicao.rendimento_ano > 0 else "neg"
        liquidez = f"D+{posicao.liquidez_dias}" if posicao.liquidez_dias is not None else "—"
        linhas.append(
            f"<tr><td>{_e(posicao.nome)}</td><td>{_e(nome_categoria(posicao.classe))}</td>"
            f'<td class="num">{_e(formatar_dinheiro(posicao.valor_atual))}</td>'
            f'<td class="num {classe}">{_e(rendimento)}</td>'
            f'<td class="num">{_e(liquidez)}</td></tr>'
        )
    total = analise.carteira.patrimonio_investido
    return (
        '<div class="rolagem"><table><thead><tr><th>posição</th><th>classe</th>'
        '<th class="num">valor</th><th class="num">rendimento</th><th class="num">liquidez</th></tr></thead>'
        f"<tbody>{''.join(linhas)}</tbody>"
        f'<tfoot><tr><td colspan="2"><strong>total investido</strong></td>'
        f'<td class="num"><strong>{_e(formatar_dinheiro(total))}</strong></td>'
        f'<td class="num"></td><td class="num"></td></tr></tfoot></table></div>'
    )


def montar_html(analise: Analise, vazamentos: list[Vazamento], projecao: Projecao) -> str:
    """Gera a página completa do relatório."""
    recuperavel = total_recuperavel(vazamentos)
    periodo = ""
    if analise.inicio and analise.fim:
        periodo = f"{analise.inicio.strftime('%d/%m/%Y')} a {analise.fim.strftime('%d/%m/%Y')}"

    triplicar_renda = objetivo_triplicar_renda(analise, projecao)
    base = projecao.base

    # Frase de abertura, construida a partir dos numeros reais.
    if analise.sobra_media > 0:
        abertura = (
            f"De cada real que entra, {_e(formatar_percentual(analise.taxa_poupanca, 0))} fica com você. "
            f"O resto tem destino — e boa parte dele não era escolha sua."
        )
    else:
        abertura = (
            "No período lido saiu mais do que entrou. Antes de qualquer projeção, "
            "é esse buraco que precisa fechar."
        )

    destaque = ""
    if base and base.meses_para_triplicar is not None:
        cenario_melhor = projecao.cenarios[-1] if len(projecao.cenarios) > 1 else base
        ganho = ""
        if cenario_melhor is not base and cenario_melhor.meses_para_triplicar is not None:
            diferenca = base.meses_para_triplicar - cenario_melhor.meses_para_triplicar
            if diferenca > 0:
                ganho = (
                    f"Fechando os vazamentos e direcionando um aumento de renda, "
                    f"cai para {_e(formatar_prazo(cenario_melhor.meses_para_triplicar))} — "
                    f"{_e(formatar_prazo(diferenca))} a menos."
                )
        destaque = (
            f'<div class="destaque"><span class="rotulo" style="font-family:var(--mono);font-size:.68rem;'
            f'letter-spacing:.12em;text-transform:uppercase;color:var(--accent)">resposta curta</span>'
            f'<p class="grande">No ritmo de hoje, seu patrimônio triplica em '
            f"{_e(base.prazo_triplicar)}.</p><p>{ganho}</p></div>"
        )
    elif projecao.observacoes:
        destaque = (
            f'<div class="destaque"><p class="grande">{_e(projecao.observacoes[0])}</p></div>'
        )

    bloco_renda = ""
    if triplicar_renda:
        alvo_triplo = formatar_dinheiro(triplicar_renda["patrimonio_para_triplicar"])
        fecho_triplo = (
            f"{_e(alvo_triplo)}, que o ritmo atual não alcança."
            if triplicar_renda["prazo_triplicar"] is None
            else f"{_e(alvo_triplo)} — {_e(formatar_prazo(triplicar_renda['prazo_triplicar']))}."
        )
        bloco_renda = (
            "<section>"
            '<span class="eyebrow">triplicar a renda</span>'
            "<h2>E se triplicar os ganhos for triplicar a renda, e não o patrimônio?</h2>"
            f"<p>Sua renda hoje é {_e(formatar_dinheiro(triplicar_renda['renda_atual']))} por mês. "
            f"Para o patrimônio pagar essa renda sozinho, sem você trabalhar, ele precisa chegar a "
            f"{_e(formatar_dinheiro(triplicar_renda['patrimonio_para_substituir']))} — "
            f"{_e(formatar_prazo(triplicar_renda['prazo_substituir']))} no ritmo atual. "
            f"Para a renda total triplicar por esse caminho, o alvo dobra para {fecho_triplo}</p>"
            "<p class=\"dica\">Por rendimento, triplicar renda é lento. Em prazo curto ela triplica "
            "aumentando o quanto você ganha por hora de trabalho: preço, volume ou um produto que "
            "vende sem a sua presença. O patrimônio é o que sustenta o resultado depois.</p>"
            "</section>"
        )

    origens = fluxo_por_origem(analise.carteira.transacoes)
    bloco_origens = ""
    if origens:
        linhas_origem = "".join(
            f"<tr><td>{_e(origem)}</td>"
            f'<td class="num">{_e(formatar_dinheiro(entradas))}</td>'
            f'<td class="num">{_e(formatar_dinheiro(saidas))}</td></tr>'
            for origem, entradas, saidas in origens
        )
        bloco_origens = (
            '<div class="rolagem"><table><thead><tr><th>arquivo lido</th>'
            '<th class="num">entrou</th><th class="num">saiu</th></tr></thead>'
            f"<tbody>{linhas_origem}</tbody></table></div>"
            '<p class="dica">Se faltar uma conta ou um cartão seu nessa lista, o retrato está '
            "incompleto — e todo o resto do relatório sai junto.</p>"
        )

    sugestoes = sugerir_regras(analise.carteira.transacoes)[:8]
    bloco_qualidade = (
        f"<p>{_e(formatar_percentual(cobertura(analise.carteira.transacoes)))} dos "
        f"{len(analise.carteira.transacoes)} lançamentos foram classificados automaticamente.</p>"
    )
    if sugestoes:
        itens = "".join(
            f"<li>{_e(nome)} — {quantidade}x, {_e(formatar_dinheiro(volume))}</li>"
            for nome, quantidade, volume in sugestoes
        )
        bloco_qualidade += (
            "<p class=\"dica\">Estabelecimentos que ainda não têm regra e valeria a pena ensinar "
            "(arquivo passado em <code>--regras</code>):</p>"
            f'<ul class="provas">{itens}</ul>'
        )
    if analise.carteira.avisos:
        avisos = "".join(f"<li>{_e(aviso)}</li>" for aviso in analise.carteira.avisos)
        bloco_qualidade += f'<p class="dica">Avisos da leitura:</p><ul class="provas">{avisos}</ul>'

    return f"""<title>Raio-X do Dinheiro</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTES}">
<style>{ESTILO}</style>
<main class="pagina">

  <header class="capa">
    <span class="selo">{_e(periodo)} · {len(analise.carteira.transacoes)} lançamentos</span>
    <h1>Para onde o seu dinheiro está indo</h1>
    <p class="linha-fina">{abertura}</p>
  </header>

  {_bloco_indicadores(analise, projecao, recuperavel)}

  {destaque}

  <section>
    <span class="eyebrow">o mês a mês</span>
    <h2>O que entra, o que sai, o que sobra</h2>
    {_grafico_meses(analise)}
  </section>

  <section>
    <span class="eyebrow">destino do dinheiro</span>
    <h2>Onde ele para</h2>
    <p class="dica">Média mensal por categoria, já excluindo transferências entre suas contas,
    pagamento de fatura e aportes — esses movimentam dinheiro sem gastá-lo.</p>
    {_bloco_categorias(analise)}
  </section>

  <section>
    <span class="eyebrow">quem recebeu</span>
    <h2>Os nomes que mais aparecem no extrato</h2>
    {_bloco_comerciantes(analise)}
  </section>

  <section>
    <span class="eyebrow">vazamentos</span>
    <h2>Onde você está perdendo dinheiro</h2>
    <p>Somando tudo o que dá para recuperar de verdade:
    <strong>{_e(formatar_dinheiro(recuperavel))} por ano</strong>, ou
    {_e(formatar_dinheiro(recuperavel / 12))} por mês. Em ordem de tamanho.</p>
    {_bloco_vazamentos(vazamentos)}
  </section>

  <section>
    <span class="eyebrow">piloto automático</span>
    <h2>O que se repete todo mês sem você decidir</h2>
    {_bloco_recorrencias(analise)}
  </section>

  <section>
    <span class="eyebrow">patrimônio</span>
    <h2>Onde o dinheiro já guardado está</h2>
    {_bloco_investimentos(analise)}
  </section>

  <section>
    <span class="eyebrow">projeção</span>
    <h2>Em quanto tempo isso multiplica</h2>
    <p class="dica">{" ".join(_e(o) for o in projecao.observacoes)}</p>
    {_grafico_projecao(projecao)}
    {_bloco_cenarios(projecao)}
  </section>

  <section>
    <span class="eyebrow">alavancas</span>
    <h2>O que encurta mais o prazo</h2>
    <p>Cada linha muda uma coisa por vez, mantendo todo o resto igual.</p>
    {_bloco_alavancas(projecao)}
  </section>

  {bloco_renda}

  <section>
    <span class="eyebrow">qualidade da leitura</span>
    <h2>O que a ferramenta conseguiu ler</h2>
    {bloco_origens}
    {bloco_qualidade}
  </section>

  <footer class="rodape">
    <span>Gerado localmente a partir dos seus arquivos. Nenhum dado saiu da sua máquina.</span>
    <span>Isto é organização de dados, não recomendação de investimento.</span>
  </footer>
</main>"""
