# Valuation dos Bancos Brasileiros — Modelo de Excess Return (v2, em desenvolvimento)

> **Não é recomendação de investimento.** Projeto acadêmico e de portfólio.
> *A versão em inglês deste README será publicada ao final do projeto.*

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
| Preços e IBOV | Yahoo Finance (`yfinance`) |
| Betas setoriais | Damodaran (`betaemerg.xls`, `betaGlobal.xls`) |
| Margem financeira, PDD e carteira | BCB IF.data *(semana 6)* |

## Confiabilidade dos dados
Todos os dados vêm de fontes oficiais (CVM, BCB, Tesouro, Damodaran) e passam por validações cruzadas no código:
- **PL e lucro:** o PL vem do balanço e o lucro da DRE (linha do controlador); o lucro da DRE é conferido contra a DMPL.
- **Dividendos (DMPL):** a CVM às vezes publica o PL total em colunas com o nome trocado; a coluna certa é identificada **pelo valor** (fecha com o balanço). Anos em que a DMPL não fecha internamente (saldo inicial + transações + resultado ≠ saldo final) são marcados e **excluídos** das médias (`outputs/data_quality_distributions.csv`).
- **Ações:** a CVM informa em unidades para uns bancos e em milhares para outros; a escala é corrigida exigindo valor patrimonial por ação plausível (R$ 1–200).
- **Preços:** fechamento **sem ajuste por proventos** na última data de negociação até 31/12/2025.
- **Limitações:** preço da PN (ITUB4, BBDC4) aplicado a todas as ações; Santander em *units* (1 ON + 1 PN); possível instrumento híbrido no PL do BB a verificar.

## Metodologia
- **ROE** = lucro líquido atribuído aos controladores / PL do controlador no início do ano.
- **Rf (Opção B, decidida em 09/12/2026)** = (1 + juro real da NTN-B de ~10 anos) × (1 + IPCA esperado do Focus) − 1 (equação de Fisher). O risco-país já está dentro do juro da NTN-B e **não** é somado de novo no ERP. A Opção A (T-bond + risco-país) será calculada como sensibilidade.
- **Ke (CAPM, ex-ante)** = Rf + β × ERP. β por regressão de retornos semanais contra o IBOV (janela de 5 anos, ajuste de Blume). - **Beta (decidido em 10/12/2026):** a **base do valuation é o beta setorial do Damodaran** (bancos de mercados emergentes, *Money Center*, 0,59, sem ajuste de Blume nem re-alavancagem). A regressão (semanal, 5 anos) fica para estimação, diagnóstico econométrico (`src/beta_diagnostics.py`) e verificação cruzada.
- **ERP (decidido em 10/12/2026)** = prêmio implícito do S&P 500 no fim de cada ano (Damodaran), usado como prêmio de **mercado maduro**. Não se soma risco-país: ele já está no Rf (NTN-B). O risco-país do Brasil (3,24%, rating Ba1) fica guardado só para a sensibilidade da Opção A.
- **Modelo de Excess Return, P/VP justificado, cenários e decomposição do ROE** — em construção (ver roteiro).

## Estrutura do projeto
```
src/
  config.py      bancos, período, caminhos e premissas
  fetch.py       dados brutos -> data/raw/*.parquet
  transform.py   limpeza CVM -> data/processed/fundamentals.parquet
  erp.py         ERP de mercado maduro (Damodaran) -> data/processed/erp.parquet
  beta_sector.py beta setorial do Damodaran (base do valuation)
  beta_diagnostics.py testes econométricos da regressão do beta
  inputs.py      insumos do valuation (PL, payout, ações, preço, P/VP de mercado)
  rf.py          taxa livre de risco (NTN-B + Focus) -> data/processed/rf.parquet
  model.py       beta, Ke, spread -> data/processed/ke_spread.parquet
  report.py      gráficos e tabelas -> outputs/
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
pytest
```

## Roteiro
- [x] Reestruturação do repositório, camadas em Parquet e testes
- [x] Correção: dupla contagem do lucro; Ke calculado com o retorno realizado do IBOV
- [x] Correção: Bradesco/BB/Santander sem dados após 2019 (o PL passou da conta 2.08 para a 2.07 em 2020)
- [x] Rf em BRL: NTN-B + Focus (Opção B), série 2010–2025
- [x] ERP de mercado maduro (Damodaran), sem dupla contagem de risco-país
- [x] Diagnóstico econométrico do beta e beta setorial do Damodaran como base
- [ ] Opção A como sensibilidade (UST + risco-país)
- [ ] Valuation por Excess Return, valor por ação e upside/downside
- [ ] P/VP justificado × de mercado, cenários e sensibilidade Ke × g
- [ ] Decomposição do ROE (DuPont, IF.data)

## Limitações
Betas de bancos são instáveis (controle estatal no BB, crise do Bradesco em 2023); o valuation é muito sensível a Ke − g; há diferenças entre COSIF e IFRS e entre ROE recorrente e contábil.
