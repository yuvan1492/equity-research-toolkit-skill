---
name: market-scan-verify
description: Run a generic NSE/BSE equity research workflow for any company or sector. Scans macro news and market volatility, shortlists sectors, picks the most volatile liquid stocks, downloads each company's official annual report from BSE, verifies its statements with a bundled three-statement engine, and writes fundamental and technical analysis. Use for requests like "find volatile stocks", "sector scan", "research this NSE/BSE company", "verify annual report numbers", or "reconcile balance sheet and cash flow". Requires Python with network access.
---

# Equity research run (any NSE/BSE company)

Research aid only, not investment advice. Every figure needs a source (URL/page, date) or is marked "not found". Never estimate a missing number; list it as a gap.

## Where things are

`SKILL_DIR` is the folder containing this file. All commands use paths relative to it, so the skill works wherever it is installed:

```
SKILL_DIR/
  SKILL.md
  requirements.txt
  scripts/research.py      CLI: check | scan | lookup | fetch | verify
  scripts/fs_engine.py     statement engine (stdlib only)
  scripts/market_scan.py, technicals.py, bse_report.py, pdf_extract.py
  data/universe.json       editable sector -> NSE symbol lists
  references/engine_reference.md   engine rules, input fields, indicator fields
```

When the package is installed, prefer the `market-scan-verify` console command. If the assistant has only the extracted skill folder, run `python SKILL_DIR/scripts/research.py ...` (use its absolute path). Outputs are written to `./research_runs/` in the current directory; change it with the global option `--runs-dir DIR` (placed before the subcommand) or the env var `RESEARCH_RUNS_DIR`. Nothing is written inside SKILL_DIR.

## Step 0: environment check (always first)

1. If installed from PyPI, run `market-scan-verify check`. Otherwise install requirements with `pip install -r SKILL_DIR/requirements.txt` and run `python SKILL_DIR/scripts/research.py check`.
2. The check reports Python version, packages and whether Yahoo Finance and BSE are reachable.
3. If Python or network access is unavailable, say so. Fall back to: news and sector analysis from web sources, and manual reconciliation using the rules in `references/engine_reference.md`. Do not invent prices or filing numbers.

If the user names a company, skip to Step 4.

## 1. Macro and news scan
- Fetch current headlines from primary/reputable sources (RBI, SEBI, exchange circulars, Reuters, Bloomberg, Economic Times, Moneycontrol, Business Standard). If a source blocks or returns nothing, say so and use another.
- Tag items by theme: rates/inflation, crude/commodities, USD/INR, FII/DII flows, geopolitics, policy/budget, earnings season.
- Table: theme | direction | sectors helped | sectors hurt | source + date.

## 2. Market context and sector filter
`market-scan-verify scan --top 3` (installed) or `python SKILL_DIR/scripts/research.py scan --top 3` (skill folder only) prints India VIX (+5d change), Nifty vs 200-DMA, sector strength (median 20d return minus Nifty) and the picks.
- Combine sector strength with the news table and keep the top 2-3 sectors. Re-run with `--sectors "Auto" "Bank"` to restrict the picks. Edit `data/universe.json` (copy it elsewhere and pass `--universe FILE` to keep the skill unchanged) to change the universe; symbols are NSE tickers without the `.NS` suffix.

## 3. Pick the most volatile liquid names
The scan ranks by 20d annualised volatility, applies a 10 crore average-traded-value floor and at most 2 picks per sector, and lists `skipped` symbols (renamed/delisted/no data). Report `skipped`. Also exclude names under ASM/GSM, T2T or halts (check exchange lists manually).

## 4. Fetch the official annual report (per company)
1. BSE scrip code: `market-scan-verify lookup "<name>"` (installed) or `python SKILL_DIR/scripts/research.py lookup "<name>"` (best effort; confirm on the BSE site).
2. `market-scan-verify fetch --symbol SYM --code <scrip> [--year YYYY] [--consolidated]` (installed) or use the script path.
   Creates `./research_runs/SYM/` with `annual_report.pdf`, `statements.txt` (balance sheet, P&L and cash flow pages), `technicals.json` and an empty `payload.json`.
3. Check the printed page list. If statement pages are missing or extra, locate them manually in the PDF and note page numbers. NSE Corporate Filings is the fallback source.
4. Note the unit (lakh/crore/million) and use one unit throughout. Default basis is standalone; check consolidated for holding-company style businesses.

## 5. Map the statements into the payload
Copy `payload.json` to `filled.json`, fill `inputs` and `reported` from `statements.txt`, and record the unit in `_meta.unit`. Details of every field: `references/engine_reference.md`.

| Engine field | Source / rule |
|---|---|
| goods_sold, services_rendered, other_op_rev | Revenue from operations (split if the note allows, else all in goods_sold) |
| other_non_op_income, non_cash_gains | Other income (total); fair-value/unrealised gains inside it |
| raw_materials | **Purchases** = materials consumed + stock-in-trade + change in inventories (as reported in the P&L) + (closing inventory - opening inventory). Leave traded_goods 0 so engine COGS equals reported |
| employee_cost, freight_marketing_other | Employee benefits; Other expenses |
| interest_expense, exceptional_items, existing_da | Finance costs; exceptional items; depreciation and amortisation |
| current_tax_override, deferred_tax_override | Reported current and deferred tax (0 = compute) |
| cash_taxes_paid | Cash flow: income tax paid |
| beg_cash / receivables / inventory | Prior-year balance sheet |
| beg_net_fixed_assets | PPE + CWIP + intangibles + right-of-use + goodwill (prior year) |
| beg_investments | Current + non-current investments (prior year) |
| beg_other_assets | **Plug** = prior-year total assets - sum of the beg_ asset fields |
| beg_payables, beg_unearned_rev, beg_debt (borrowings + leases), beg_deferred_tax_liab | Prior-year balance sheet |
| beg_other_liabilities | **Plug** = prior-year total liabilities - the beg_ liability fields |
| beg_share_capital, beg_retained_earnings | Share capital; all other equity goes in beg_retained_earnings |
| end_receivables / inventory / payables / unearned_rev | Current-year balance sheet |
| new_capex, investments_bought / sold | Investing cash flow |
| other_assets_net_increase | Net increase in loans, deposits, bank balances; fixed-asset sale proceeds (maturities/proceeds negative) |
| interest_div_received | Interest + dividends received |
| new_shares_face_val, new_securities_premium, other_noncash_equity | Share issue par/premium; share-based payment expense |
| new_debt_issued, debt_lease_repaid, dividends_paid, oci_items, fx_cash_adj | Financing cash flow, OCI, FX |
| reported.* | revenue_ops, pbt, total_tax, pat, cfo, cfi, cff, total_assets, total_equity as printed |

Show the arithmetic for every plug and derived field in the report.

## 6. Verify
`market-scan-verify verify ./research_runs/SYM/filled.json` (installed) or `python SKILL_DIR/scripts/research.py verify ./research_runs/SYM/filled.json` (skill folder only).
- Internal checks (opening and closing balance) must PASS; if opening fails, fix the beg_ inputs first.
- Revenue, PBT, tax and PAT should MATCH; a mismatch means a mapping error.
- CFO/CFI/CFF/total-asset/equity mismatches are expected where the report has items the engine does not model. State each diff and its likely cause; never force a match.
- Red flags: CFO/PAT below 0.8 or negative; profit dominated by other income or one-offs (core PBT = PBT minus other income); receivable/inventory days rising faster than revenue; effective tax far from statutory; related-party or contingent items; auditor qualifications.

## 7. Fundamental analysis
Growth (YoY and 3-5y CAGR from earlier reports), margins (gross, operating EBITDA excluding other income, PAT), core PBT, ROE/ROCE (flag one-off inflation), debt/equity and interest cover on core EBIT, working-capital days (receivable = AR/revenue x365; inventory = inventory/COGS x365; payable = AP/COGS x365), FCF = CFO - capex, dividend payout, promoter holding/pledge, auditor remarks, contingent liabilities, related-party transactions. Valuation: P/E, EV/EBITDA, P/B vs peers; use consolidated for holding-company structures.

## 8. Technical analysis
Use `technicals.json`: trend, RSI, MACD, Bollinger width, ATR, 52-week position, volume ratio, 20/60-day support and resistance. State trend, momentum, nearest support/resistance and one invalidation level. Size by ATR, not conviction.

## Report template
1. Macro/news summary with VIX and Nifty context (sources, dates).
2. Sector shortlist table with reasons.
3. Picks table (20d vol, ATR%, liquidity, trend) and skipped symbols.
4. Per company: filing URL/year/basis/unit, verification table (reported vs engine, causes of gaps), fundamental scorecard, technical read, key risks.
5. Data gaps and assumptions.
6. Disclaimer: informational only, not investment advice.
