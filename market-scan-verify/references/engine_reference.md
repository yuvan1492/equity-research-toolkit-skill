# Statement engine reference

Read this when filling or interpreting an engine payload. All code is in `scripts/fs_engine.py` (pure Python, no third-party packages).

## Payload

```json
{
  "_meta": {"unit": "INR crore", "basis": "standalone"},
  "inputs": {"goods_sold": 0, "...": 0},
  "reported": {"revenue_ops": 0, "pbt": 0, "pat": 0}
}
```

`_meta` is free-form. `reported` is optional; comparable metrics: `revenue_ops, gross_profit, op_ebitda, total_ebitda, ebit, pbt, total_tax, pat, cfo, cfi, cff, end_cash, total_assets, total_liabilities, total_equity, fcf`. A comparison is MATCH within 0.5% of the reported value. Missing inputs default to 0 (tax rate 25.17). Run `python scripts/fs_engine.py payload.json` or `python scripts/research.py verify payload.json`; `{"preset": "sample_company"}` runs a built-in balanced example.

## Python use

```python
from fs_engine import FinancialStatementEngine, run_payload
eng = FinancialStatementEngine(inputs)
stmts = eng.compute_all()      # {"pnl","bs","cf","tax": [(label, value, equation, rule)], "cfa": {...}}
eng.m                          # numeric metrics
eng.reconcile(reported)        # [{metric, reported, engine, diff, status}]
```

## Modelling rules

- Revenue = goods + services + other operating revenue. COGS = `raw_materials` (purchases) + `traded_goods` - change in total inventory.
- Operating EBITDA excludes other income; total EBITDA adds it. D&A = `existing_da` + (`new_capex` - `capex_salvage`) / `capex_life` when a life is given. PBT = EBIT - interest - exceptional items.
- Tax: taxable income = PBT - (tax depreciation - book D&A) + disallowed - exempt (floored at 0); current = taxable x rate; deferred = timing difference x rate. If either override is non-zero, the overrides replace the computed split. Loss carry-forward is not modelled.
- Equity: share capital + retained earnings (opening + PAT - dividends + OCI) + reserves (opening + premium + non-cash equity credit + FX).
- Cash flow (indirect): PBT + D&A + interest - non-cash gains + non-cash equity credit - interest/dividends received - change in receivables and inventory + change in payables and unearned revenue - cash taxes. Investing: capex, investment purchases/sales, interest/dividends received, net increase in other assets. Financing: equity raised, borrowings, debt and lease repayments, interest, dividends.
- Balance sheet: cash from the cash flow; fixed assets = opening + capex - D&A; investments = opening + bought - sold + non-cash gains; other assets = opening + net increase; debt = opening + issued - repaid; DTL = opening + deferred tax; other liabilities = opening + (current tax - cash tax) - OCI.
- Checks: opening balance check (must be 0) and closing balance check (must be 0).

## Input fields

| Group | Fields |
|---|---|
| Revenue and income | `goods_sold, services_rendered, other_op_rev, other_non_op_income, non_cash_gains` |
| Costs | `raw_materials, traded_goods, employee_cost, freight_marketing_other, interest_expense, exceptional_items` |
| Tax | `statutory_tax_rate_pct, tax_depreciation_wdv, disallowed_expenses_43b, exempt_income, cash_taxes_paid, current_tax_override, deferred_tax_override` |
| Capex and D&A | `existing_da, new_capex, capex_salvage, capex_life` |
| Opening balances | `beg_cash, beg_receivables, beg_inventory, beg_net_fixed_assets, beg_investments, beg_other_assets, beg_payables, beg_unearned_rev, beg_debt, beg_deferred_tax_liab, beg_other_liabilities, beg_share_capital, beg_retained_earnings, beg_other_reserves` |
| Closing balances | `end_receivables, end_inventory, end_payables, end_unearned_rev` |
| Flows | `investments_bought, investments_sold, other_assets_net_increase, interest_div_received, new_shares_face_val, new_securities_premium, other_noncash_equity, new_debt_issued, debt_lease_repaid, dividends_paid, oci_items, fx_cash_adj` |

## Typical, legitimate mismatches

The engine does not model: business disposals, lease additions/derecognition, accrual versus paid interest, impairment provisions, bonus-share reclassification, share-based payment timing, derivative/hedge reserves, partly realised investment gains. Cash flow totals, total assets and sometimes equity can differ for these reasons. Report each gap with its likely cause; never force a match.

## Technical indicator fields (`technicals.json`)

`last, asof, sma20/50/200, trend (up: price > SMA50 > SMA200; down: price < SMA50 < SMA200; else mixed/sideways), rsi14, macd, macd_signal, macd_hist, bollinger_width_pct, atr14, atr14_pct, vol_20d_ann_pct, vol_1y_ann_pct, hi_52w, lo_52w, pos_in_52w_range_pct, volume_vs_20d_avg, support_20d/60d, resistance_20d/60d, avg_traded_value_cr_20d`. Prices are unadjusted Yahoo Finance closes; splits and bonuses distort volatility around those dates.
