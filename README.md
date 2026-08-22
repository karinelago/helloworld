# Raio-X das finanças

Ferramenta de linha de comando que lê seus extratos, faturas de cartão e posições de
investimento, junta tudo em um único livro-caixa, mostra para onde o dinheiro está indo,
aponta onde ele está vazando e projeta em quanto tempo o patrimônio multiplica.

**Roda inteiramente offline, sem nenhuma dependência externa.** Nada é enviado para lugar
nenhum: só Python 3.9+ e os arquivos que você mesmo baixou do banco.

```
python3 -m financas exemplo                      # cria dados fictícios em ./dados
python3 -m financas analisar --pasta dados       # relatório no terminal
python3 -m financas analisar --pasta dados --html relatorio.html
```

## O que ela responde

| Pergunta | Onde aparece |
| --- | --- |
| Para onde meu dinheiro está indo? | Gasto médio por categoria, com a variação do último mês |
| Quem mais recebeu meu dinheiro? | Ranking de estabelecimentos, somando as compras pequenas |
| O que se repete todo mês sem eu decidir? | Assinaturas e mensalidades detectadas, com o custo anual de cada uma |
| Onde estou perdendo dinheiro? | Lista de vazamentos ordenada por tamanho, cada um com evidência e ação |
| Em quanto tempo triplico? | Cenários de patrimônio em valor real, mais o que encurta o prazo |

## Como usar com os seus dados

### 1. Baixe os arquivos do banco

Coloque tudo numa pasta. **O nome do arquivo define como ele é lido:**

| Nome contém | Tratado como |
| --- | --- |
| `cartao`, `fatura`, `credito`, `card`, `invoice` | Fatura de cartão |
| `investimento`, `carteira`, `posicao`, `tesouro`, `cdb`, `acoes` | Posições de investimento |
| `divida`, `emprestimo`, `financiamento`, `rotativo`, `consignado` | Dívidas em aberto |
| qualquer outra coisa | Extrato de conta |

Exemplo de pasta:

```
dados/
├── extrato-conta-corrente.csv     ← extrato do banco
├── fatura-cartao-nubank.csv       ← fatura do cartão
├── cartao-inter.ofx               ← outro cartão, em OFX
├── investimentos.csv              ← suas posições
└── dividas.csv                    ← o que você deve
```

### 2. Rode

```bash
python3 -m financas analisar --pasta dados --html relatorio.html
```

O relatório sai no terminal e, com `--html`, também como uma página que abre em qualquer
navegador (com gráficos, e funcionando em tema claro e escuro).

## Formatos aceitos

**Extratos e faturas:** CSV (com `;`, `,`, tabulação ou `|`), OFX/OFC e JSON.
As colunas são descobertas pelo cabeçalho, então funciona com o export de Nubank, Itaú,
Bradesco, Inter, C6, Banco do Brasil, Santander e com planilha montada à mão. A leitura
entende:

- valores em pt-BR (`R$ 1.234,56`) e en-US (`1,234.56`);
- negativo entre parênteses (`(120,00)`) e com sinal à direita (`1234.56-`);
- coluna `Tipo` com `D`/`C`, e também colunas separadas de crédito e débito;
- preâmbulo antes do cabeçalho (nome do titular, agência, período);
- arquivos em UTF-8 e em Latin-1.

Fatura de cartão que exporta gasto como número positivo tem o sinal invertido
automaticamente. Se o seu banco fizer diferente, use `--cartao-normal` ou `--cartao-invertido`.

**Investimentos** (`investimentos.csv`) — colunas reconhecidas: nome, classe, instituição,
valor aplicado, valor atual, rentabilidade, liquidez.

```csv
Nome;Classe;Instituicao;Valor aplicado;Valor atual;Rentabilidade;Liquidez
CDB Liquidez Diaria;renda_fixa;Banco Inter;28000,00;31450,00;10,4%;0
Tesouro Selic 2029;renda_fixa;Corretora XP;15000,00;16820,00;10,1%;1
```

**Dívidas** (`dividas.csv`) — o campo de juros é a taxa **mensal**:

```csv
Nome;Saldo devedor;Juros mes;Parcela mensal;Parcelas restantes
Rotativo cartao;4200,00;13,5%;0;
Financiamento notebook;4082,75;2,1%;583,25;7
```

## Vazamentos que a ferramenta procura

Cada um vem com o valor estimado em doze meses, a evidência que o sustenta e a ação
correspondente:

- **Juros, tarifas e multas** — rotativo, cheque especial, IOF, anuidade, tarifa de pacote.
- **Dívida cara demais** — quando os juros que você paga superam o que o seu dinheiro rende,
  e quanto sobraria quitando (só com o que passa da reserva de emergência).
- **Assinaturas ativas** — todas as cobranças recorrentes de valor estável, somadas.
- **Serviços sobrepostos** — dois streamings de vídeo, duas academias, duas nuvens.
- **Assinaturas que subiram de preço** — reajuste silencioso no meio do período.
- **Parcelas em aberto** — quanto da renda futura já tem dono.
- **Dinheiro parado** — saldo acima da reserva rendendo menos que a taxa básica.
- **Comer fora e delivery** — quando a categoria pesa demais no orçamento.
- **Saques em dinheiro** — o que sai do extrato e vira ponto cego.
- **Inflação de estilo de vida** — categorias que cresceram acima da própria média.
- **Gasto sem identificação** — quando a classificação automática não deu conta.

## Projeção

A projeção usa juros compostos mais aporte mensal e trabalha em **valor real** (rentabilidade
já descontada da inflação) — triplicar aqui significa triplicar o poder de compra, não só o
número na tela. Os cenários são:

1. **Ritmo atual** — o que sobra hoje, mais o que já vai para investimento.
2. **Vazamentos fechados** — somando o que a análise identificou como recuperável.
3. **Vazamentos fechados + 20% de renda** — com o aumento inteiro virando aporte.

Além do prazo para dobrar e triplicar, ela calcula o patrimônio necessário para a renda
passiva substituir o seu trabalho, e lista qual alavanca (cortar gasto, aumentar renda,
dobrar aporte, melhorar rentabilidade) encurta mais o prazo.

## Opções

```
--pasta CAMINHO         pasta com os arquivos (padrão: dados)
--html CAMINHO          grava também o relatório em HTML
--regras ARQUIVO.json   suas regras de categoria, aplicadas antes das padrão
--taxa 0.10             rentabilidade nominal anual esperada
--inflacao 0.045        inflação anual esperada
--retirada 0.04         taxa de retirada segura para o cálculo de independência
--cartao-normal         mantém o sinal da fatura como está no arquivo
--cartao-invertido      força a inversão do sinal da fatura
--silencioso            não imprime no terminal (útil junto com --html)
```

As taxas padrão são premissas, não previsões — troque pelos números que você considera
realistas. Todos os prazos mudam junto.

## Ensinando novas categorias

A classificação já reconhece centenas de estabelecimentos brasileiros, mas o que ela não
souber aparece no fim do relatório, na seção **Qualidade da leitura**, ordenado por quanto
pesa no seu orçamento. Para ensinar, crie um JSON no modelo de `regras.exemplo.json`:

```json
{
  "trabalho": ["agencia criativa", "editor video"],
  "familia": "mesada joao"
}
```

O valor é uma expressão regular comparada contra a descrição em minúsculas e sem acento
(`SALÃO DA MÔNICA` casa com `salao da monica`). Chaves começando com `_` são comentários.
Suas regras vêm antes das padrão, então dá para sobrescrever qualquer classificação.

## Desenvolvimento

```bash
python3 -m unittest discover -s testes -v
```

```
financas/
├── cli.py             linha de comando
├── ingestao.py        leitura de CSV, OFX e JSON, com detecção de colunas
├── modelos.py         Transacao, Investimento, Divida, Carteira
├── categorias.py      motor de regras de classificação
├── analise.py         fechamento mensal, categorias e recorrências
├── vazamentos.py      detectores de perda de dinheiro
├── projecao.py        juros compostos, cenários e prazos
├── relatorio.py       saída em texto
├── relatorio_html.py  saída em HTML com gráficos SVG
├── exemplo.py         gerador de dados fictícios
└── utils.py           dinheiro, datas e normalização de texto
```

---

Isto é organização de dados, não recomendação de investimento.
