# Valuation dos Bancos Brasileiros — Modelo de Excess Return (v2)

[![Português](https://img.shields.io/badge/idioma-Português-009c3b)](README.md) [![English](https://img.shields.io/badge/language-English-lightgrey)](README.en.md)

> **Não é recomendação de investimento.** Projeto acadêmico e de portfólio.
> Relatório completo: [`docs/relatorio_final.md`](docs/relatorio_final.md)

Valuation dos quatro maiores bancos listados do Brasil — Itaú Unibanco (ITUB4), Bradesco (BBDC4), Banco do Brasil (BBAS3) e Santander Brasil (SANB11) — no período de 2010 a 2025.

## Problema
Um ROE alto não torna um banco caro ou barato; o que importa é o spread sobre o custo de capital próprio. A versão 1 media o spread histórico ROE − Ke. A versão 2 transforma isso em um valuation completo: valor intrínseco por ação × preço de mercado, P/VP justificado × P/VP de mercado, cenários e sensibilidade.

## Por que não DCF?
Em bancos, a dívida é insumo operacional, o capital regulatório limita o reinvestimento e o fluxo de caixa livre é difícil de definir. Modelos baseados no patrimônio (Excess Return / Residual Income) são o padrão para instituições financeiras.

## Dados
| Dado | Fonte |
|---|---|
| Lucro líquido e PL (DFP) | CVM Dados Abertos |
| Selic e IPCA | BCB SGS (séries 432 e 433) |
| ERP implícito (S&P 500) e risco-país | Damodaran (`histimpl.xls`, `ctryprem.xlsx`) |
| NTN-B (juro real) | Tesouro Transparente — taxas do Tesouro Direto |
| Expectativa de IPCA | BCB Focus (Olinda, mediana anual) |
| Preços e IBOV | Yahoo Finance (`yfinance`), conferidos contra o arquivo oficial de cotações da B3 (COTAHIST) |
| UST 10 anos e breakeven de inflação dos EUA | FRED (`DGS10`, `T10YIE`) — só na sensibilidade da Opção A |
| Betas setoriais | Damodaran (`betaemerg.xls`, `betaGlobal.xls`) |
| Ativo total, DRE e ágio | CVM Dados Abertos (BPA e DRE, IFRS consolidado) |

## Confiabilidade dos dados
Todos os dados vêm de fontes oficiais (CVM, BCB, Tesouro, Damodaran) e passam por validações cruzadas no código:
- **PL e lucro:** o PL vem do balanço e o lucro da DRE (linha do controlador); o lucro da DRE é conferido contra a DMPL.
- **Dividendos (DMPL):** a CVM às vezes publica o PL total em colunas com o nome trocado; a coluna certa é identificada **pelo valor** (fecha com o balanço). Anos em que a DMPL não fecha internamente (saldo inicial + transações + resultado ≠ saldo final) são marcados e **excluídos** das médias (`outputs/data_quality_distributions.csv`).
- **Ações:** a CVM informa em unidades para uns bancos e em milhares para outros; a escala é corrigida exigindo valor patrimonial por ação plausível (R$ 1–200).
- **Preços:** fechamento **sem ajuste por proventos** na última data de negociação até 31/12/2025; iguais ao arquivo oficial da B3 nos quatro bancos.
- **Conferência com os relatórios de RI:** lucro, PL, dividendos e ações de 2025 dos quatro bancos batem com os relatórios oficiais (a menos de arredondamento).
- **Valor de mercado:** por classe (ON × preço ON + PN × preço PN), com as ações em circulação da CVM.

## Metodologia
- **ROE** = lucro líquido atribuído aos controladores / PL do controlador no início do ano.
- **Rf (Opção B, decidida em 09/12/2026)** = (1 + juro real da NTN-B de ~10 anos) × (1 + IPCA esperado do Focus) − 1 (equação de Fisher). O risco-país já está dentro do juro da NTN-B e **não** é somado de novo no ERP. A Opção A (T-bond + risco-país) é calculada como sensibilidade.
- **Ke (CAPM, ex-ante)** = Rf + β × ERP. A base usa o β setorial (item abaixo); o β de regressão (retornos semanais contra o IBOV, janela de 5 anos, ajuste de Blume) serve de verificação cruzada.
- **Beta (decidido em 10/12/2026):** a **base do valuation é o beta setorial do Damodaran** (bancos de mercados emergentes, *Money Center*, 0,59, sem ajuste de Blume nem re-alavancagem). A regressão (semanal, 5 anos) fica para estimação, diagnóstico econométrico (`src/beta_diagnostics.py`) e verificação cruzada.
- **ERP (decidido em 10/12/2026)** = prêmio implícito do S&P 500 no fim de cada ano (Damodaran), usado como prêmio de **mercado maduro**. Não se soma risco-país: ele já está no Rf (NTN-B). O risco-país do Brasil (3,24%, rating Ba1) fica guardado só para a sensibilidade da Opção A.
- **Base de patrimônio (decisão 02, 10/12/2026): PL e ROE ex-ágio.** Com o PL crescendo a g, o ágio cresceria junto, o que não faz sentido. Mantemos o ágio fixo e valoramos sobre o PL ex-ágio (`src/basis.py`). Santander: ágio de R$ 27,8 bi da linha *Goodwill* do BPA da CVM. Itaú (~R$ 6 bi) e Bradesco (~R$ 9 bi): **estimativas** a partir da conciliação BRGAAP→IFRS dos releases; BB: imaterial. O BB também tem ~R$ 4,1 bi de instrumento híbrido (IECP) dentro do PL, descontado.
- **Excess Return (`src/excess_return.py`):** Valor = PL₀ + Σ (ROEₜ − Ke)·PLₜ₋₁/(1+Ke)ᵗ + VT/(1+Ke)ᴺ, com VT = (ROE_LP − Ke)·PL_N/(Ke − g). ROE converge linearmente em 5 anos do ROE contábil ex-ágio de 2025 até o ROE_LP; payout derivado = 1 − g/ROE (o PL cresce exatamente a g). **ROE_LP = média dos últimos 10 anos do ROE contábil ex-ágio de cada banco** (regra fixada antes de ver os resultados).
- **Cenários:** base (g = 5%), pessimista (Ke +1,5 p.p., ROE_LP −3 p.p., g = 3,5%) e otimista (Ke −1,0 p.p., ROE_LP +2 p.p., g = 6%, partindo do ROE recorrente divulgado). Sensibilidades Ke × g e ROE_LP × g e o ROE_LP implícito no preço de mercado saem em `outputs/`.
- **Sensibilidade do Ke (`src/ke_option_a.py`, `src/ke_sensitivity.py`):** Opção A = UST 10 anos (FRED, 4,18%) + β × (ERP 4,23% + risco-país 3,24%), convertida para BRL pela paridade de inflação (IPCA esperado 3,5% × breakeven EUA 2,25%). Com o β setorial, Ke(A) = 9,9% contra 13,6% da Opção B: a Opção A não captura o juro real alto do Brasil, e por isso **não** é a base. Valor recalculado com Ke de A e B, β setorial e de regressão (`outputs/ke_sensitivity.csv`).
- **Sensibilidade do ágio (`src/goodwill_sensitivity.py`):** variando o ágio estimado de Itaú (R$ 0–12 bi) e Bradesco (R$ 0–18 bi), o valor do caso-base muda no máximo ±2,4% (Itaú) e ±6% (Bradesco). Para o BB (R$ 0–3 bi) a mudança é ≤ 1,1%. A incerteza da estimativa não altera as conclusões.
- **Reconciliação da DMPL (BB 2022):** o arquivo da CVM deduz proventos e juros do híbrido duas vezes no saldo final. Regra: se o resíduo do roll-forward é igual a −(proventos) e saldo final + proventos = PL do balanço (±1%), o ano é marcado `cvm_double_deduction` e as linhas de movimento são aceitas. 59 de 64 bank-anos passam (antes 58); os 5 restantes são do Santander.
- **DuPont (`src/dupont.py`):** ROE = participação dos controladores × ROA consolidado × alavancagem, tudo sobre saldos do início do ano (identidade exata, erro < 1e-16). O ROA é aberto em margem bruta, outras receitas/despesas e imposto, em % do ativo. Usa a DRE e o BPA da CVM (IFRS, mesma base do modelo); as subcontas da DRE não são comparáveis entre bancos (o Itaú põe tarifas em 3.01 e provisões em 3.02), por isso só as linhas de 1º nível.
- **Valor de mercado por classe:** ON × preço ON + PN × preço PN (aplicar o preço da PN a todas as ações superestima Itaú em 3,7% e Bradesco em 7,1%).

## Resultados (31/12/2025)
Relatório completo: [`docs/relatorio_final.md`](docs/relatorio_final.md).

![Valor do modelo ÷ mercado](outputs/figures/football_field.png)
![ROE ex-ágio e trajetória](outputs/figures/roe_trajetoria.png)
![Sensibilidade Ke × g](outputs/figures/sensibilidade_ke_g.png)
![Métodos de Ke](outputs/figures/ke_metodos.png)

## Estrutura do projeto
```
src/
  config.py      bancos, período, caminhos e premissas
  fetch.py       dados brutos -> data/raw/*.parquet
  transform.py   limpeza CVM -> data/processed/fundamentals.parquet
  erp.py         ERP de mercado maduro (Damodaran) -> data/processed/erp.parquet
  beta_sector.py beta setorial do Damodaran (base do valuation)
  beta_diagnostics.py testes econométricos da regressão do beta
  basis.py       base ex-ágio/híbrido, ROE_LP e valor de mercado por classe ON/PN
  dupont.py      decomposição do ROE (DRE e BPA da CVM)
  goodwill_sensitivity.py sensibilidade ao ágio estimado
  ke_option_a.py Ke pela Opção A (sensibilidade)
  ke_sensitivity.py valor sob 4 variantes de Ke
  excess_return.py modelo Excess Return, cenários e sensibilidades
  inputs.py      insumos do valuation (PL, payout, ações, preço, P/VP de mercado)
  rf.py          taxa livre de risco (NTN-B + Focus) -> data/processed/rf.parquet
  model.py       beta, Ke, spread -> data/processed/ke_spread.parquet
  plots.py       gráficos do relatório (football field, ROE, mapas de calor, métodos de Ke)
  report.py      spread histórico ROE − Ke -> outputs/ke_spread.csv
  diagnose.py    diagnóstico de cobertura dos dados
tests/           pytest
legacy/          script da v1 (mantido como referência)
```

## Como rodar
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run.py              # fetch -> transform -> model -> report
python -m src.diagnose     # cobertura ano × banco
pytest                     # 56 testes; os de contrato sobre dados reais são pulados se o pipeline não rodou
pytest --cov=src           # cobertura
```

## Roteiro
- [x] Reestruturação do repositório, camadas em Parquet e testes
- [x] Correção: dupla contagem do lucro; Ke calculado com o retorno realizado do IBOV
- [x] Correção: Bradesco/BB/Santander sem dados após 2019 (o PL passou da conta 2.08 para a 2.07 em 2020)
- [x] Rf em BRL: NTN-B + Focus (Opção B), série 2010–2025
- [x] ERP de mercado maduro (Damodaran), sem dupla contagem de risco-país
- [x] Diagnóstico econométrico do beta e beta setorial do Damodaran como base
- [x] Opção A como sensibilidade (UST + risco-país)
- [x] Valuation por Excess Return, valor por ação e upside/downside
- [x] P/VP do modelo × de mercado, cenários e sensibilidades Ke × g e ROE_LP × g
- [x] Decomposição do ROE (DuPont, DRE/BPA da CVM)
- [x] Gráficos e relatório final
- [x] README em inglês

## Limitações
- O Ke domina o resultado: o beta de regressão (Ke de 15,1% a 15,6%) transforma o upside moderado de Bradesco e Santander em downside. O Ke é único para os quatro bancos (beta setorial).
- A regra do ROE de longo prazo (média de 10 anos ex-ágio) pesa muito, principalmente no Santander.
- Ágio de Itaú e Bradesco é estimado; ágio do BB não confirmado.
- Betas de regressão de bancos são instáveis (controle estatal no BB, crise do Bradesco em 2023).
- Os dados são IFRS (CVM), não COSIF; o ROE do modelo é contábil, não o recorrente divulgado pelos bancos.
- Detalhes e números no [relatório final](docs/relatorio_final.md). Exercício acadêmico, não recomendação de investimento.
