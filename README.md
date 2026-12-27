<p align="center"><img src="assets/logo.jpeg" alt="Equity Research Toolkit logo" width="300"></p>

# Equity Research Toolkit

A self-contained kit for researching NSE/BSE listed companies: scan market conditions, shortlist volatile liquid stocks, pull each company's official annual report, reconcile its numbers with a three-statement engine, and write fundamental and technical analysis. It is an aid for study and research, not investment advice.

## Contents

```
equity_research_toolkit/
  market-scan-verify/                 The importable skill (self-contained; this is what you install)
    pyproject.toml                    Python package metadata and console entry points
    README.md                          Package installation and usage
    __init__.py                        Public Python API and version
    SKILL.md                          Skill instructions with front matter (name, description)
    requirements.txt                  Python dependencies
    scripts/
      __init__.py                     Importable module package
      research.py                     CLI: check | scan | lookup | fetch | verify
      fs_engine.py                    Headless three-statement + tax engine (standard library only)
      market_scan.py                  Market context, sector strength, volatility ranking
      technicals.py                   Price indicators for one NSE symbol
      bse_report.py                   BSE company lookup and annual report listing/download
      pdf_extract.py                  Finds the balance sheet, P&L and cash flow pages in a report PDF
    data/universe.json                Editable sector -> NSE symbol lists used by the scan
    references/engine_reference.md    Engine rules, input fields, indicator fields (loaded on demand)
  extras/fs_gui.py                    Optional Tkinter app for learning and what-if testing
  build_skill.py                      Builds dist/market-scan-verify.zip
  dist/market-scan-verify.zip         Ready-to-upload package (created by build_skill.py)
```

Everything the skill needs is inside `market-scan-verify/`. All internal paths are relative to the skill folder, and outputs go to the current working directory, so the skill runs the same wherever it is installed.

## Importing the skill into an AI assistant

1. Build the package (or use the existing zip): `python build_skill.py` creates `dist/market-scan-verify.zip` with the `market-scan-verify/` folder at its root.
2. Install it where your assistant loads skills:
   - **Claude (claude.ai / desktop):** Settings > Capabilities > Skills > upload the zip. Code execution and network access must be enabled for the scripts to run.
   - **Claude Code:** unzip into `~/.claude/skills/` (all projects) or `<project>/.claude/skills/` (one project).
   - **VS Code / GitHub Copilot agent skills:** copy the folder to `<workspace>/.github/skills/market-scan-verify/`.
   - **Any other assistant:** give it `SKILL.md` as instructions and make the folder reachable so it can run `python <folder>/scripts/research.py ...`.
3. Ask for a research run, for example: "Run the market-scan-verify skill: scan Indian markets, pick three volatile stocks and verify their latest annual reports."

The skill starts with `research.py check`, which reports missing packages and whether Yahoo Finance and BSE are reachable. If the environment has no Python or no network, the skill tells the assistant to say so and fall back to manual analysis instead of guessing numbers.

Paths and outputs:

- Skill files are located through the script's own location (`SKILL_DIR/scripts/...`), never through absolute paths.
- Outputs go to `./research_runs/` in the current directory. Override with `--runs-dir DIR` (placed before the subcommand) or the environment variable `RESEARCH_RUNS_DIR`.
- To use your own universe without editing the skill, copy `data/universe.json` elsewhere and pass `--universe FILE`.

## Install as a Python package

The package is published on PyPI. Install it from any directory with:

```bash
python -m pip install market-scan-verify
market-scan-verify check
market-scan-verify scan --top 3
```

If your system's command is `python3`, use `python3 -m pip install market-scan-verify` instead. To update an existing installation, run `python -m pip install --upgrade market-scan-verify`.

The installed commands are `market-scan-verify` (research workflow) and `market-scan-engine` (JSON statement engine). The engine API can also be imported as `from market_scan_verify import FinancialStatementEngine, run_payload`.

## Requirements

- Python 3.10 or newer.
- Installing `market-scan-verify` installs the required packages (yfinance, pandas, requests, pypdf).
- Internet access (Yahoo Finance for prices, BSE for filings).
- The GUI needs Tkinter (included with the standard Windows/macOS Python installers).

## The workflow

```
news + market context -> sector filter -> volatility picks -> annual report fetch
        -> map statements into a payload -> engine verification -> fundamental + technical analysis -> report
```

| Step | Tool | Output |
|---|---|---|
| 1. Macro and news scan | Agent reads primary/reputable sources | Theme table with sources and dates |
| 2. Market context and sector filter | `research.py scan` | India VIX, Nifty vs 200-day average, sector strength |
| 3. Volatile liquid picks | `research.py scan` | Ranked list and top picks |
| 4. Annual report | `research.py lookup`, `research.py fetch` | PDF, statement pages, technicals, empty payload |
| 5. Map statements to inputs | Agent or you, using the table in SKILL.md | Filled payload file |
| 6. Verify | `research.py verify` | Balance checks and reported-vs-engine comparison |
| 7. Fundamentals | Agent from verified numbers | Margins, cash quality, working capital, leverage |
| 8. Technicals | Agent from `technicals.json` | Trend, momentum, support/resistance |

## Command line

Run from any directory; paths inside the skill are resolved relative to the script and outputs go to `./research_runs/`. Examples below assume you are in the skill folder (`market-scan-verify/`). Use the full interpreter path if `python` is not on your PATH. Global option `--runs-dir DIR` goes before the subcommand.

### check

```
python scripts/research.py check
```

Prints the Python version, required packages, output directory and whether Yahoo Finance and BSE are reachable.

### scan

```
python scripts/research.py scan [--universe FILE] [--sectors NAME ...] [--days 20] [--top 3] [--out FILE]
```

- Reports India VIX with its 5-day change, Nifty versus its 200-day average, and each sector's median 20-day return minus Nifty's.
- Ranks every symbol in the universe by 20-day annualised volatility, keeps those with average traded value of at least 10 crore, and takes at most 2 per sector until `--top` picks are chosen.
- `--sectors` restricts the ranking and picks to the named sectors (use it after choosing sectors from the strength table and the news).
- Prints a summary and writes the full ranking to `research_runs/scan_<date>.json` (or `--out`).
- Symbols that return no data are listed under `skipped`; check them (renamed or delisted tickers are the usual cause).

### lookup

```
python scripts/research.py lookup "company name"
```

Prints BSE scrip codes matching the name. Best effort: confirm the code on the BSE site. Names containing `&` may display incompletely, but the code is still correct.

### fetch

```
python scripts/research.py fetch --symbol SYM --code BSE_CODE [--year YYYY] [--consolidated]
```

Creates `research_runs/SYM/` containing:

- `annual_report.pdf`: the latest (or requested year's) filing from BSE.
- `statements.txt`: text of the balance sheet, P&L and cash flow pages, standalone by default.
- `technicals.json`: price indicators (skipped with a warning if `SYM` is not a valid NSE ticker).
- `payload.json`: template with every engine input at zero. Copy or edit it into a filled file.

The page finder classifies pages by content, since titles are often images. It handles pages holding several statements. It can still include a stray page (for example a cash flow summary in the directors' report) or miss unusual layouts; the printed page list is there so you can check, and you can locate pages manually if needed.

### verify

```
python scripts/research.py verify path/to/payload.json
```

Runs the engine, prints internal checks, reported-versus-engine comparison and ratios, and writes `verification.json` beside the payload.

## The statement engine

`scripts/fs_engine.py` computes an income statement, balance sheet, indirect cash flow statement, Ind AS 12 style book-to-tax reconciliation and a few ratios from one flat set of inputs. It has no GUI dependency.

### Use from code

```python
from fs_engine import FinancialStatementEngine, run_payload

eng = FinancialStatementEngine({"goods_sold": 1000, "raw_materials": 600, "beg_cash": 500, "beg_share_capital": 500})
stmts = eng.compute_all()        # {"pnl": [...], "bs": [...], "cf": [...], "tax": [...], "cfa": {...}}
eng.m                            # numeric metrics (pat, cfo, balance_diff, ...)
eng.reconcile({"pat": 123.4})    # compare against reported values
run_payload({"preset": "sample_company"})
```

Each statement row is `(label, value, equation, accounting rule)`. Missing inputs default to zero (tax rate defaults to 25.17).

### Command line

```
python scripts/fs_engine.py payload.json     (or JSON on stdin)
```

### Payload format

```json
{
  "_meta": {"unit": "INR crore", "basis": "standalone"},
  "inputs": {"goods_sold": 0, "...": 0},
  "reported": {"revenue_ops": 0, "pbt": 0, "pat": 0}
}
```

`_meta` is free-form and ignored. `reported` is optional; metrics available for comparison: `revenue_ops, gross_profit, op_ebitda, total_ebitda, ebit, pbt, total_tax, pat, cfo, cfi, cff, end_cash, total_assets, total_liabilities, total_equity, fcf`. A comparison is MATCH within 0.5% of the reported value.

### Modelling rules

- **Revenue and COGS.** Revenue = goods + services + other operating revenue. COGS = `raw_materials` (as purchases) + `traded_goods` - change in total inventory. To reproduce a reported COGS, set purchases = reported COGS-type expenses (materials consumed + stock-in-trade + change in inventories) + (closing - opening inventory).
- **Profit.** Operating EBITDA excludes other income; total EBITDA adds it. D&A = base D&A plus (new capex - salvage) / life when a life is given. PBT = EBIT - interest - exceptional items.
- **Tax.** By default taxable income = PBT - (tax depreciation - book D&A) + disallowed - exempt income (floored at zero), current tax = taxable income x rate, deferred tax = timing difference x rate. If `current_tax_override` or `deferred_tax_override` is non-zero, those reported values are used instead. Loss carry-forward is not modelled.
- **Equity.** Share capital + retained earnings (opening + PAT - dividends + OCI) + reserves (opening + share premium + non-cash equity credit + FX). Put all opening non-capital equity in `beg_retained_earnings`.
- **Cash flow (indirect).** PBT + D&A + interest - non-cash gains + non-cash equity credit - interest/dividends received (moved to investing) - change in receivables and inventory + change in payables and unearned revenue - cash taxes paid. Investing includes capex, investment purchases and sales, interest/dividends received and the net increase in other assets. Financing includes equity raised, borrowings, repayments of debt and leases, interest paid and dividends.
- **Balance sheet.** Cash comes from the cash flow statement. Fixed assets = opening + capex - D&A. Investments = opening + bought - sold + non-cash gains. Other assets = opening + net increase. Debt = opening + issued - repaid. Deferred tax liability = opening + deferred tax. Other liabilities = opening + (current tax - cash tax) - OCI.
- **Checks.** The engine reports an opening balance check (opening assets vs liabilities plus equity) and a closing balance check. The opening check must pass before anything else is trusted.

### Input fields

| Group | Fields |
|---|---|
| Revenue and income | `goods_sold, services_rendered, other_op_rev, other_non_op_income, non_cash_gains` |
| Costs | `raw_materials (purchases), traded_goods, employee_cost, freight_marketing_other, interest_expense, exceptional_items` |
| Tax | `statutory_tax_rate_pct, tax_depreciation_wdv, disallowed_expenses_43b, exempt_income, cash_taxes_paid, current_tax_override, deferred_tax_override` |
| Capex and D&A | `existing_da, new_capex, capex_salvage, capex_life` |
| Opening balances | `beg_cash, beg_receivables, beg_inventory, beg_net_fixed_assets, beg_investments, beg_other_assets, beg_payables, beg_unearned_rev, beg_debt, beg_deferred_tax_liab, beg_other_liabilities, beg_share_capital, beg_retained_earnings, beg_other_reserves` |
| Closing balances | `end_receivables, end_inventory, end_payables, end_unearned_rev` |
| Flows | `investments_bought, investments_sold, other_assets_net_increase, interest_div_received, new_shares_face_val, new_securities_premium, other_noncash_equity, new_debt_issued, debt_lease_repaid, dividends_paid, oci_items, fx_cash_adj` |

### Filling a payload from a report

1. Pick one unit (crore, lakh, million) and one basis (standalone or consolidated) and note them in `_meta`.
2. Income statement items map directly; compute `raw_materials` as described above.
3. Opening fixed assets = property, plant and equipment + capital work in progress + intangibles + right-of-use assets + goodwill.
4. Opening investments = current + non-current investments.
5. Set `beg_other_assets` and `beg_other_liabilities` as plugs: prior-year total assets (or liabilities) minus everything else you mapped. Record the arithmetic.
6. Opening equity: share capital in `beg_share_capital`, everything else in `beg_retained_earnings`.
7. Cash flow items go to the flow fields; interest and dividends received go to `interest_div_received`; changes in loans, deposits and sale of fixed assets net into `other_assets_net_increase` (maturities and proceeds negative).
8. Enter reported totals under `reported`, then run `verify`.

The full field-by-field table is in the skill file.

### Reading the verification

- Revenue, PBT, tax and PAT should MATCH. If not, a mapping is wrong.
- Cash flow totals, total assets and sometimes equity can differ legitimately because the engine does not model: business disposals, lease additions and derecognition, accrual versus paid interest, impairment provisions, bonus-share reclassification, share-based payment timing, derivative and hedge reserves, partly realised investment gains. Report each gap and its likely cause; never force a match.
- Typical red flags: operating cash flow well below profit, profit driven by other income or one-off gains (core PBT = PBT minus other income), receivable or inventory days rising faster than revenue, an effective tax rate far from statutory without explanation.

## The GUI

```
python extras/fs_gui.py
```

Run from the toolkit root; it imports the engine from `market-scan-verify/scripts`.

An interactive tool for learning and what-if testing. It has an intake bar to post transactions by paperwork type (they auto-route to the input blocks), a left panel of inputs grouped in six blocks, and right-hand tabs for the income statement, balance sheet, cash flow, and tax reconciliation, each row showing its value, equation and accounting rule. The balance sheet checksum turns red when assets differ from liabilities plus equity. Presets: a blank company, a small sample company and a SaaS example.

## Customising

- **Universe.** Edit `market-scan-verify/data/universe.json` (or pass your own copy with `--universe`): keys are sector names, values are NSE symbols as used on Yahoo Finance with the `.NS` suffix omitted (for example `M&M`, `BAJAJ-AUTO`). Add sectors freely; sector strength is computed per key.
- **Filters.** Liquidity floor, per-sector cap and lookback are arguments to `market_scan.scan` and `--days/--top` on the command line.
- **Exchange.** Annual reports come from BSE. For companies not found there, use NSE Corporate Filings and fill the payload manually.
- **Skill.** `market-scan-verify/SKILL.md` is the agent entry point; rebuild the zip with `python build_skill.py` after any change.

## Technical indicators

`technicals.py` returns: last price and date, SMA 20/50/200 and a trend label (up when price > SMA50 > SMA200, down when price < SMA50 < SMA200, otherwise mixed), RSI(14), MACD(12,26,9) with signal and histogram, Bollinger width, ATR(14) and ATR as a percent of price, 20-day and 1-year annualised volatility, 52-week high/low and position in that range, volume relative to the 20-day average, 20- and 60-day support and resistance, and 20-day average traded value in crore. Prices are unadjusted closes from Yahoo Finance.

## Limitations

- The engine is an analytical model, not a bookkeeping system: no ledgers, invoices, GST returns, consolidation or multi-year state.
- Statement mapping is manual and judgement-based; plugs absorb anything not modelled.
- Page detection depends on the PDF's text layer; scanned reports need OCR.
- Yahoo Finance data can have gaps, delays or unadjusted corporate-action effects (splits, bonuses), which distort volatility around those dates.
- Exchange and news websites may block automated requests; the workflow notes when a source is unavailable instead of guessing.
- Valuation is out of scope for the scripts. Holding-company style standalone statements may need the consolidated report for meaningful valuation.

## Troubleshooting

- `python` not recognised: use the full path to the interpreter.
- Redirected output looks garbled in PowerShell: `>` or `*>` can write UTF-16; use cmd redirection or a UTF-8 aware method.
- Yahoo certificate or cookie warnings on stderr are harmless if data is returned.
- Empty `statements.txt`: try `--consolidated`, or locate the pages manually and note them.
- Opening balance check fails: recheck the plugs and the opening components for double counting.

## Disclaimer

Output is for research and education. Verify against the original filings. Nothing here is investment, tax or legal advice.
