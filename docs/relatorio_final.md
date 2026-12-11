# Bank Valuation 2.0 — Relatório final

Itaú Unibanco (ITUB4), Bradesco (BBDC4), Banco do Brasil (BBAS3) e Santander Brasil (SANB11). Data de valuation: 31/12/2025. Histórico: 2010–2025.

## 1. Pergunta

O que os preços dos quatro maiores bancos listados do Brasil assumem sobre a rentabilidade futura deles, e essa hipótese é razoável diante da própria história de cada banco?

Não usamos DCF: para um banco, dívida (depósitos e captações) é matéria-prima, então fluxo de caixa livre e WACC não têm o significado habitual. Usamos o modelo de **lucro excedente (Excess Return / Residual Income)** sobre o patrimônio líquido.

## 2. Método

**Valor do patrimônio** = PL₀ + Σ (ROEₜ − Ke) · PLₜ₋₁ / (1+Ke)ᵗ + VT / (1+Ke)ᴺ, com VT = (ROE_LP − Ke) · PL_N / (Ke − g).

- **Ke = 13,6%** (CAPM em reais, igual para os quatro bancos): Rf 11,10% (NTN-B de ~10 anos a 7,34% real + IPCA esperado do Focus, equação de Fisher) + β 0,586 × ERP 4,23%. O ERP é o prêmio implícito do S&P 500 (Damodaran) tratado como prêmio de mercado maduro; o risco-país já está no juro da NTN-B e **não** é somado de novo. O β é o setorial do Damodaran (bancos de mercados emergentes, *Money Center*). Todas essas escolhas foram fixadas antes de ver os resultados.
- **PL e ROE sem ágio.** Se o PL cresce a g, o ágio cresceria junto, o que não faz sentido. O ágio fica fixo e o valor é calculado sobre o PL ex-ágio. Santander: R$ 27,8 bi (linha *Goodwill* do BPA da CVM). Itaú (~R$ 6 bi) e Bradesco (~R$ 9 bi) são **estimativas** a partir das conciliações BRGAAP→IFRS; BB, imaterial. Também se desconta o híbrido do BB (R$ 4,1 bi, instrumento dentro do PL dos controladores).
- **Trajetória do ROE:** convergência linear em 5 anos do ROE contábil de 2025 (ex-ágio) até o **ROE de longo prazo = média dos últimos 10 anos** do ROE contábil ex-ágio de cada banco. O payout é derivado (1 − g/ROE), de modo que o PL cresce exatamente a g.
- **Cenários** (deltas fixados antes dos resultados): base (g = 5%); pessimista (Ke +1,5 p.p., ROE_LP −3 p.p., g = 3,5%); otimista (Ke −1,0 p.p., ROE_LP +2 p.p., g = 6%, partindo do ROE recorrente divulgado).
- **Valor de mercado por classe** (ON × preço ON + PN × preço PN). Aplicar o preço da PN a todas as ações superestimaria o Itaú em 3,7% e o Bradesco em 7,1%.

## 3. Dados e verificação

Base: demonstrações da CVM (DFP, IFRS consolidado, parcela dos controladores), Banco Central (Focus, IPCA), Tesouro Transparente (NTN-B), Damodaran, FRED e Yahoo Finance. Verificações feitas:

- Lucro, PL, dividendos e ações de 2025 conferidos contra os relatórios de RI dos quatro bancos (batem, a menos de arredondamento).
- Preços de 30/12/2025 conferidos contra o arquivo oficial de cotações da B3 (COTAHIST): iguais nos quatro.
- 59 de 64 bank-anos passam nos checks da DMPL; os 5 que não passam são do Santander e ficam fora das médias de payout.

Erros encontrados e corrigidos em relação à v1: lucro contado em dobro; Ke calculado com o retorno realizado do Ibovespa; Bradesco, BB e Santander sem dados após 2019; PL com colunas trocadas na CVM; ações em unidades ou milhares conforme a empresa; preço da PN aplicado a todas as ações; dupla dedução de proventos no arquivo da DMPL do BB em 2022.

## 4. Resultados (caso-base e faixa de cenários)

| Banco | Valor do modelo (R$ bi) | Mercado por classe (R$ bi) | Valor ÷ mercado (pessimista / base / otimista) | P/VP modelo × mercado (ex-ágio) |
|---|---|---|---|---|
| Itaú | 355,9 | 416,4 | 0,60× / 0,85× / 1,18× | 1,79× × 2,10× |
| Bradesco | 202,2 | 178,7 | 0,76× / 1,13× / 1,60× | 1,19× × 1,06× |
| Banco do Brasil | 173,1 | 125,1 | 0,87× / 1,38× / 2,11× | 0,94× × 0,68× |
| Santander | 138,3 | 125,8 | 0,74× / 1,10× / 1,54× | 1,42× × 1,29× |

**ROE de longo prazo implícito no preço** (Ke 13,6%, g 5%) contra a média de 10 anos do banco:

| Banco | ROE implícito | Média de 10 anos | ROE ex-ágio 2025 |
|---|---|---|---|
| Itaú | 23,2% | 20,1% | 21,9% |
| Bradesco | 13,9% | 15,3% | 14,9% |
| Banco do Brasil | 11,3% | 13,9% | 7,8% |
| Santander | 16,4% | 17,7% | 13,9% |

## 5. Como ler

- **Itaú:** o preço exige um ROE de longo prazo acima da própria média histórica. É um prêmio de qualidade, não necessariamente sobrevalorização: o −15% do caso-base está dentro da margem de erro do modelo (no Itaú, ±1 p.p. de Ke move o valor em cerca de −10% a +13%).
- **Bradesco e Santander:** o preço assume ROE abaixo da média de 10 anos; o caso-base fica de 10% a 13% acima do mercado. Esse upside moderado depende de aceitar o Ke de 13,6% (beta setorial): com o beta de regressão (Ke de 15,1% a 15,6%) ele desaparece e vira downside (Bradesco −8%, Santander −7%). Por isso é um resultado condicionado ao método escolhido, não uma conclusão robusta.
- **Banco do Brasil:** a maior distância (+38%) e a maior incerteza. O ROE de 2025 é de 7,8% sem ágio e o valor depende de o ROE voltar a ~13,9%. O DuPont mostra o ROA caindo (0,70% contra 1,18% na média de 2016–2024) e a parcela dos controladores em 82% (89% na mesma média). O imposto foi um crédito de R$ 11,2 bi sobre lucro antes do imposto de R$ 5,6 bi; a origem está na subseção 5.1.
- **Santander:** o resultado é sensível à regra do ROE de longo prazo (média de 17,7% contra ROE de 2025 de 13,9%) e a alavancagem subiu (10,4× contra 8,3× na média de 2016–2024), então parte do ROE vem de alavancagem, não de margem.

### 5.1 Crédito fiscal do Banco do Brasil em 2025 (nota 29 do IFRS)

- **Itens permanentes.** Pela alíquota de 45%, o banco teria uma despesa de R$ 2,5 bi. Três itens a reverteram, num total de R$ 13,7 bi: juros sobre capital próprio (+R$ 2,3 bi), equivalência patrimonial não tributável (+R$ 3,5 bi) e outras receitas não tributáveis (+R$ 7,8 bi, principalmente as do Fundo Constitucional de Financiamento do Centro-Oeste).
- **Corrente × diferido.** No resultado corrente o banco pagou R$ 6,1 bi. O crédito vem de impostos diferidos (+R$ 17,3 bi): R$ 14,6 bi em "outras diferenças temporárias" (sem detalhe na nota) e R$ 5,4 bi em perdas de crédito.
- **Não é evento isolado.** Em 2024, com lucro antes do imposto de R$ 27,7 bi, o imposto também foi um crédito (R$ 1,5 bi). O crédito de 2025 aparece grande porque o lucro antes do imposto caiu de R$ 27,7 bi para R$ 5,6 bi e os itens permanentes ficaram. A queda do lucro antes do imposto é o que de fato mudou.
- **Ponto em aberto:** não investigamos o que compõe as "outras diferenças temporárias" de R$ 14,6 bi.

## 6. Robustez

- **Método do Ke.** Com o β de regressão (Ke de 15,1% a 15,6%), o valor cai de 16% a 21% e Itaú (−29%), Bradesco (−8%) e Santander (−7%) passam a ter downside; o BB mantém upside (+10%). Com a Opção A (T-bond 10 anos 4,18% + β × (ERP + risco-país 3,24%), convertida pela paridade de inflação) e β setorial, o Ke cai para 9,9% e o valor sobe de 75% a 83%; essa variante não é a base porque o T-bond não carrega o juro real alto do Brasil. A Opção A com β de regressão (12,6% a 13,5%) fica perto da base, por compensação de erros, não por confirmação.
- **Regra do ROE de longo prazo (Santander).** O ágio do Santander é quase constante (R$ 27,8–28,4 bi) enquanto o PL cresceu: era 36% do PL em 2015 e é 23% em 2025. O ROE ex-ágio de anos antigos é multiplicado por um fator maior (1,56× em 2016 contra 1,30× em 2025), o que eleva a média de 10 anos (17,7%) sobre o ROE ex-ágio de hoje (13,9%). Reescalando o ROE contábil médio (12,5%) pelo fator de 2025, a média seria cerca de 16,4%, e o valor do caso-base cai de R$ 138,3 bi para R$ 125,1 bi (de +10% para −0,5% sobre o mercado). Com ROE de longo prazo igual ao de 2025 (13,9%), o valor é R$ 101,4 bi (−19%). Mantivemos a regra original (definida antes dos resultados), mas o upside do Santander deve ser lido como **dentro da margem de erro**.
- **Ágio estimado.** Variar o ágio de Itaú (R$ 0–12 bi) e Bradesco (R$ 0–18 bi) muda o valor em no máximo ±2,4% e ±6%; BB (R$ 0–3 bi), ≤ 1,1%.
- **Ke × g e ROE_LP × g:** mapas completos em `outputs/figures/sensibilidade_ke_g.png` e `outputs/sens_roelp_g.csv`.

## 7. Limitações

- Ke único para os quatro bancos; o beta setorial ignora diferenças reais (por exemplo, o BB é estatal). Na Opção A, o risco-país entra multiplicado pelo beta: 3,24% × 0,586 = 1,9%, ou seja, quase metade do risco soberano some. Esse é um segundo motivo, além do juro real da NTN-B, para o Ke de 9,9% ser baixo demais.
- A regra do ROE de longo prazo pesa muito (ver seção 6, caso do Santander). Para Itaú e Bradesco, as médias usam um ágio estimado e constante em todos os anos; para o Santander, o ágio de cada ano vem da CVM. O híbrido do BB só entra em 2024–2025.
- Ágio de Itaú e Bradesco estimado; ágio do BB não confirmado.
- O β de regressão é instável (muda com janela e frequência) e o beta setorial é de uma data só (janeiro de 2026).
- O Focus cobre cerca de 4 a 5 anos; a inflação de longo prazo usa o último ano disponível.
- Uma única data de valuation. Isto é um exercício acadêmico, não recomendação de investimento.

## 8. Reprodutibilidade

`python run.py` executa tudo (coleta, limpeza, modelo, sensibilidades, DuPont, gráficos). 56 testes em `tests/`. Decisões e conferências registradas na ordem em que foram tomadas.
