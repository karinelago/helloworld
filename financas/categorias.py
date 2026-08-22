"""Classificacao de lancamentos em categorias de gasto.

As regras sao pares (categoria, padrao). Vence a primeira que casar, entao
a ordem importa: padroes especificos vem antes dos genericos. Da para
acrescentar ou sobrescrever regras com um arquivo JSON proprio.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path
from typing import Iterable, Optional

from .modelos import Transacao
from .utils import normalizar

# Rotulos legiveis para o relatorio.
NOMES = {
    "moradia": "Moradia",
    "mercado": "Mercado",
    "alimentacao_fora": "Comer fora e delivery",
    "transporte": "Transporte",
    "saude": "Saúde",
    "educacao": "Educação",
    "lazer": "Lazer",
    "assinaturas": "Assinaturas",
    "compras": "Compras",
    "cuidado_pessoal": "Cuidado pessoal",
    "pets": "Pets",
    "familia": "Família e presentes",
    "trabalho": "Trabalho e negócio",
    "impostos": "Impostos e contribuições",
    "tarifas_juros": "Tarifas, juros e multas",
    "seguros": "Seguros",
    "viagem": "Viagem",
    "doacoes": "Doações",
    "investimento": "Aporte em investimento",
    "transferencia": "Transferência entre contas",
    "pagamento_fatura": "Pagamento de fatura",
    "saque": "Saque em dinheiro",
    "renda_trabalho": "Renda do trabalho",
    "renda_extra": "Renda extra",
    "renda_passiva": "Renda passiva",
    "estorno": "Estorno e reembolso",
    "nao_classificado": "Não classificado",
}

# Categorias que nao sao consumo: nao entram no calculo de gasto de vida.
NAO_SAO_GASTO = {"investimento", "transferencia", "pagamento_fatura", "estorno"}
CATEGORIAS_RENDA = {"renda_trabalho", "renda_extra", "renda_passiva"}

REGRAS_PADRAO: tuple[tuple[str, str], ...] = (
    # Tarifas, juros e multas: o que mais dreno silencioso causa.
    ("tarifas_juros", r"juros|jur\.|rotativ|encargo|multa|mora|iof|anuidade|tarifa|cesta de servic|manuten[cç]|pacote de servic|taxa de|cheque especial|adiantamento a deposit|limite emergencial|refinanciamento de fatura|parcelamento de fatura|atraso"),
    ("tarifas_juros", r"\bted\b.*tarifa|tarifa.*\bted\b|doc tarifa"),
    # Impostos.
    ("impostos", r"\bdarf\b|\bgps\b|\bdas\b|simples nacional|imposto de renda|\birpf\b|\bipva\b|\biptu\b|\bdpvat\b|receita federal|inss|licenciamento"),
    # Moradia.
    ("moradia", r"alugu|imobiliar|condominio|condomin|energia|eletropaulo|enel|cemig|copel|light servi|cpfl|neoenergia|equatorial|sabesp|copasa|sanepar|caesb|cagece|embasa|\bgas\b|comgas|ultragaz|liquigas|internet|vivo fibra|net claro|oi fibra|algar|tim live|\bnet\b servi|financiamento imob|caixa habit"),
    ("moradia", r"telefon|\bvivo\b|\bclaro\b|\btim\b|oi movel|celular"),
    # Mercado e feira.
    # "mercado" precisa excluir Mercado Livre, Mercado Pago e Mercado Bitcoin,
    # que sao marketplace, meio de pagamento e corretora, nao supermercado.
    ("mercado", r"supermerc|\bmercado(?! ?livre| ?pago| ?bitcoin)|hipermerc|atacad|assai|carrefour|\bpao de acucar\b|extra hiper|sendas|\bdia supermerc|big bompreco|zona sul|prezunic|guanabara|sam.?s club|makro|tenda atacado|super nosso|verdemar|hortifruti|sacolao|\bfeira\b|acougue|padaria|panific|quitanda|\boxxo\b|natural da terra"),
    # Comer fora e delivery.
    ("alimentacao_fora", r"ifood|rappi|uber ?eats|99food|delivery|restaurant|lanchonete|pizzar|hamburg|burger|mc ?donald|bobs|subway|habib|giraffas|outback|madero|coco bambu|starbucks|cafeteria|\bcafe\b|\bbar\b|boteco|pub\b|choperia|sushi|temaki|churrascar|espetinho|doceria|sorveteria|acai|kopenhagen|cacau show|bk\b|kfc|china in box|spoleto|divino fogao|vivenda do camarao|food ?park"),
    # Transporte.
    ("transporte", r"uber|99 ?(?:app|pop|taxi|tecnologia)|cabify|indriver|taxi|bilhete unico|metro\b|\bcptm\b|supervia|brt\b|onibus|buser|clickbus|posto\b|ipiranga|shell|petrobras|br mania|combustivel|gasolina|etanol|alcool|estacionamento|zona azul|estapar|multipark|pedagio|sem parar|conectcar|veloe|autopass|mecanic|auto center|pneu|oficina|lavagem|lava rapido|dpvat|seguro auto|porto seguro auto|localiza|movida|unidas|kinto|turbi"),
    # Saude.
    ("saude", r"farmac|drogar|droga ?raia|drogasil|pacheco|paguemenos|panvel|nissei|venancio|extrafarma|hospital|clinic|laborator|dasa|fleury|sabin|hermes pardini|delboni|exame|consulta|medic|dentist|odonto|psicolog|terapia|fisioterap|nutricion|oftalmo|dermato|unimed|amil|sulamerica saude|bradesco saude|hapvida|notredame|prevent senior|golden cross|plano de saude|otica|oculos|vacina"),
    # Educacao.
    ("educacao", r"faculdade|universidade|\bescola|colegio|creche|curso|alura|udemy|coursera|hotmart|kiwify|eduzz|braip|monetizze|domestika|rocketseat|descomplica|kultivi|estacio|anhanguera|unip|puc\b|fgv\b|senac|sesi|sebrae|ingles|wizard|cultura inglesa|fisk|ccaa|cna\b|apostila|material escolar|livraria|amazon.*livro|kindle"),
    # Assinaturas e servicos digitais.
    ("assinaturas", r"netflix|spotify|amazon prime|prime video|disney|star\+|hbo|max\b|globoplay|paramount|apple\.com/bill|apple services|itunes|icloud|google (?:one|storage|play)|youtube premium|deezer|tidal|kindle unlimited|audible|crunchyroll|telecine|looke|mubi|dropbox|notion|canva|adobe|microsoft ?365|office 365|chatgpt|openai|anthropic|claude\.ai|midjourney|github|figma|slack|zoom|linkedin premium|duolingo|strava|tinder|bumble|gympass|totalpass|assinatura|subscription|recorrente"),
    # Lazer.
    ("lazer", r"cinema|cinemark|kinoplex|uci\b|teatro|show|ingresso|ticket ?master|sympla|eventim|balada|clube|academia|smart ?fit|bluefit|selfit|bodytech|crossfit|pilates|yoga|natacao|futebol|parque|zoolog|museu|steam|playstation|xbox|nintendo|riot games|epic games|blizzard|jogos"),
    # Compras.
    ("compras", r"mercado ?livre|mercadolivre|shopee|amazon|americanas|magazine ?luiza|magalu|casas bahia|ponto ?frio|submarino|shoptime|aliexpress|shein|temu|renner|riachuelo|c&a|zara|hering|marisa|pernambucanas|centauro|netshoes|nike|adidas|decathlon|leroy merlin|telha norte|c&c|havan|kalunga|fast ?shop|shopping|loja"),
    # Cuidado pessoal.
    ("cuidado_pessoal", r"salao|cabelele|barbear|barber|manicure|pedicure|estetic|spa\b|massagem|depilacao|sobrancelha|boticario|natura|avon|eudora|sephora|beleza na web|perfumaria"),
    # Pets.
    ("pets", r"petz|cobasi|petlove|pet ?shop|veterinar|racao|banho e tosa|dogs?\b|gato"),
    # Familia e presentes.
    ("familia", r"presente|aniversari|mesada|pensao|escolar.*filho|babá|baba\b|diarista|domestica"),
    # Trabalho e negocio.
    ("trabalho", r"contador|contabil|\bcnpj\b|junta comercial|coworking|wework|impact hub|dominio|hospedagem|hostgator|locaweb|godaddy|registro\.br|umbler|vercel|aws\b|amazon web|google cloud|azure|digitalocean|cloudflare|stripe|pagarme|pagar\.me|mercado pago taxa|\bstone\b|pagseguro|sumup|cielo|\brede\b|getnet|meta ads|facebook ?ads|google ?ads|tiktok ads|correios|sedex|jadlog|melhor envio"),
    # Seguros.
    ("seguros", r"seguro|segurador|prudential|metlife|icatu|zurich|allianz|hdi\b|azul seguros|tokio marine|mapfre|assistencia"),
    # Viagem.
    ("viagem", r"latam|gol linhas|azul linhas|voe azul|passagem aerea|decolar|booking|airbnb|hotel|pousada|hostel|resort|cvc\b|123 ?milhas|hurb|maxmilhas|expedia|trip\.com|rentcars|aeroporto|duty free"),
    # Doacoes.
    ("doacoes", r"doacao|doar|vakinha|catarse|apoia\.se|patreon|igreja|dizimo|oferta|unicef|medicos sem front|greenpeace|caritas"),
    # Movimentacoes que nao sao consumo.
    ("investimento", r"aplicacao|aplic\.|cdb\b|tesouro direto|tesouro sel|lci\b|lca\b|\bcri\b|\bcra\b|debentur|fundo de invest|previdencia|\bpgbl\b|\bvgbl\b|corretora|\bxp\b invest|rico invest|clear corr|btg pactual|nuinvest|easynvest|avenue|inter invest|toro invest|genial|modalmais|binance|coinbase|mercado bitcoin|foxbit|novadax|bitcoin|cripto|compra de acoes|b3\b|bolsa de valores|caixinha|reserva de emergencia|cofrinho|guardar dinheiro"),
    ("pagamento_fatura", r"pagamento de fatura|pgto fatura|pagto fatura|fatura cartao|pagamento cartao de credito|pagto cartao"),
    ("saque", r"saque|banco24horas|banco 24 ?horas|24 ?horas|retirada em dinheiro|atm\b"),
    ("transferencia", r"transferencia|transf\b|\bted\b|\bdoc\b|\bpix\b enviado|pix transf|entre contas|conta propria|mesma titularidade|resgate"),
    # Rendas.
    ("renda_trabalho", r"salario|sal\.|folha de pagamento|remuneracao|pro ?labore|prolabore|vencimento|13o? salario|decimo terceiro|ferias|adiantamento salarial|honorario|\brpa\b|vale alimenta|vale refei|\bvr\b\b|\bva\b\b|beneficio flex"),
    ("renda_passiva", r"rendimento|dividendo|juros sobre capital|\bjcp\b|proventos|aluguel recebido|amortizacao|cupom|renda fixa credito"),
    ("renda_extra", r"reembolso|estorno|cashback|premio|restituicao|freela|freelance|comissao|bonus|venda de|recebimento"),
)


class Classificador:
    """Aplica as regras de categoria sobre os lancamentos."""

    def __init__(self, regras: Optional[Iterable[tuple[str, str]]] = None):
        self.regras = list(regras if regras is not None else REGRAS_PADRAO)
        self.regras_invalidas: list[tuple[str, str, str]] = []
        self._compiladas = []
        for categoria, padrao in self.regras:
            try:
                self._compiladas.append((categoria, re.compile(padrao)))
            except re.error as erro:
                # Regra sua com erro de sintaxe e avisada, nao derruba o resto.
                self.regras_invalidas.append((categoria, padrao, str(erro)))

    @classmethod
    def com_arquivo(cls, caminho: Optional[Path]) -> "Classificador":
        """Carrega regras extras de um JSON, na frente das regras padrao.

        Formato aceito: {"categoria": "padrao"}, {"categoria": ["p1", "p2"]}
        ou {"minhas_regras": [["categoria", "padrao"], ...]}. Chaves que
        comecam com "_" sao comentarios e nao viram regra.
        """
        if not caminho:
            return cls()
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        extras: list[tuple[str, str]] = []
        if isinstance(dados, dict) and "minhas_regras" in dados:
            extras = [(str(c), str(p)) for c, p in dados["minhas_regras"]]
        elif isinstance(dados, dict):
            for categoria, padroes in dados.items():
                if categoria.startswith("_"):
                    continue
                if isinstance(padroes, str):
                    padroes = [padroes]
                extras.extend((str(categoria), str(p)) for p in padroes)
        elif isinstance(dados, list):
            extras = [(str(c), str(p)) for c, p in dados]
        return cls(extras + list(REGRAS_PADRAO))

    def classificar_uma(self, transacao: Transacao) -> str:
        """Devolve a categoria do lancamento."""
        # Categoria vinda do proprio arquivo tem prioridade.
        if transacao.categoria and transacao.categoria not in {"nao_classificado", ""}:
            return transacao.categoria

        alvo = normalizar(transacao.descricao)
        for categoria, padrao in self._compiladas:
            if padrao.search(alvo):
                # Entrada de dinheiro nunca deve virar categoria de gasto.
                if transacao.entrada and categoria not in CATEGORIAS_RENDA | NAO_SAO_GASTO:
                    continue
                # Saida de dinheiro nunca deve virar categoria de renda.
                if transacao.saida and categoria in CATEGORIAS_RENDA:
                    continue
                return categoria

        if transacao.entrada:
            return "renda_extra"
        return "nao_classificado"

    def classificar(self, transacoes: Iterable[Transacao]) -> list[Transacao]:
        """Classifica a lista inteira, alterando os objetos no lugar."""
        for transacao in transacoes:
            transacao.categoria = self.classificar_uma(transacao)
        return list(transacoes)


def nome_categoria(chave: str) -> str:
    """Rotulo legivel da categoria."""
    return NOMES.get(chave, chave.replace("_", " ").capitalize())


def cobertura(transacoes: Iterable[Transacao]) -> float:
    """Fracao de lancamentos que a classificacao conseguiu identificar."""
    lista = list(transacoes)
    if not lista:
        return 1.0
    conhecidas = sum(1 for t in lista if t.categoria != "nao_classificado")
    return conhecidas / len(lista)


def sugerir_regras(transacoes: Iterable[Transacao], minimo: int = 2) -> list[tuple[str, int, "Decimal"]]:
    """Lista os comerciantes nao classificados que mais pesam.

    Serve para o relatorio dizer exatamente quais regras valem a pena criar.
    """
    from decimal import Decimal

    contador: Counter = Counter()
    volume: dict[str, Decimal] = {}
    for transacao in transacoes:
        if transacao.categoria != "nao_classificado" or not transacao.saida:
            continue
        chave = transacao.comerciante
        contador[chave] += 1
        volume[chave] = volume.get(chave, Decimal("0")) + transacao.modulo
    return sorted(
        ((chave, qtd, volume[chave]) for chave, qtd in contador.items() if qtd >= minimo),
        key=lambda item: item[2],
        reverse=True,
    )
