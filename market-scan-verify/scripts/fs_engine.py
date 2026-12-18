"""Headless 3-statement + Ind AS 12 engine. No GUI dependency.

CLI:  python fs_engine.py payload.json   (or pipe JSON on stdin)
Payload: {"inputs": {...}} or {"preset": "sample_company"}, optional "reported": {metric: value}
Units are whatever the inputs use (e.g. INR crore); keep them consistent.
"""
import json
import sys

DEFAULTS = {k: 0.0 for k in [
    "goods_sold", "services_rendered", "other_op_rev", "other_non_op_income", "non_cash_gains",
    "raw_materials", "traded_goods", "employee_cost", "freight_marketing_other",
    "interest_expense", "exceptional_items", "tax_depreciation_wdv", "disallowed_expenses_43b",
    "exempt_income", "cash_taxes_paid", "current_tax_override", "deferred_tax_override",
    "existing_da", "new_capex", "capex_salvage", "capex_life",
    "beg_cash", "beg_receivables", "beg_inventory", "beg_net_fixed_assets", "beg_investments",
    "beg_other_assets", "beg_payables", "beg_unearned_rev", "beg_debt", "beg_deferred_tax_liab",
    "beg_other_liabilities", "beg_share_capital", "beg_retained_earnings", "beg_other_reserves",
    "end_receivables", "end_inventory", "end_payables", "end_unearned_rev",
    "investments_bought", "investments_sold", "other_assets_net_increase", "interest_div_received",
    "new_shares_face_val", "new_securities_premium", "other_noncash_equity", "new_debt_issued",
    "debt_lease_repaid", "dividends_paid", "oci_items", "fx_cash_adj",
]}
DEFAULTS["statutory_tax_rate_pct"] = 25.17

SAMPLE_COMPANY = {
    "beg_cash": 500000, "beg_share_capital": 500000, "new_capex": 100000, "existing_da": 20000,
    "raw_materials": 120000, "end_payables": 120000, "end_inventory": 30000,
    "goods_sold": 250000, "end_receivables": 70000, "employee_cost": 50000,
    "tax_depreciation_wdv": 30000, "dividends_paid": 15000,
}
PRESETS = {"sample_company": {"inputs": SAMPLE_COMPANY, "reported": {}}}


class FinancialStatementEngine:
    def __init__(self, inputs: dict):
        self.d = {**DEFAULTS, **{k: float(v) for k, v in inputs.items() if v is not None}}
        self.m = {}

    def compute_all(self) -> dict:
        d = self.d

        revenue_ops = d["goods_sold"] + d["services_rendered"] + d["other_op_rev"]
        total_income = revenue_ops + d["other_non_op_income"]

        delta_inv = d["end_inventory"] - d["beg_inventory"]
        # raw_materials = purchases, so COGS uses the full change in total inventory
        cogs = d["raw_materials"] + d["traded_goods"] - delta_inv
        gross_profit = revenue_ops - cogs
        opex = d["employee_cost"] + d["freight_marketing_other"]
        op_ebitda = gross_profit - opex
        total_ebitda = op_ebitda + d["other_non_op_income"]

        new_da = (d["new_capex"] - d["capex_salvage"]) / d["capex_life"] if d["capex_life"] > 0 else 0.0
        book_da = d["existing_da"] + new_da
        ebit = total_ebitda - book_da
        pbt = ebit - d["interest_expense"] - d["exceptional_items"]

        rate = d["statutory_tax_rate_pct"] / 100.0
        timing = d["tax_depreciation_wdv"] - book_da
        perm = d["disallowed_expenses_43b"] - d["exempt_income"]
        taxable = max(0.0, pbt - timing + perm)
        use_override = d["current_tax_override"] or d["deferred_tax_override"]
        if use_override:
            current_tax, deferred_tax = d["current_tax_override"], d["deferred_tax_override"]
        else:
            current_tax, deferred_tax = taxable * rate, timing * rate
        total_tax = current_tax + deferred_tax
        etr = total_tax / pbt * 100.0 if pbt > 0 else 0.0
        pat = pbt - total_tax

        end_sc = d["beg_share_capital"] + d["new_shares_face_val"]
        end_re = d["beg_retained_earnings"] + pat - d["dividends_paid"] + d["oci_items"]
        end_res = (d["beg_other_reserves"] + d["new_securities_premium"]
                   + d["other_noncash_equity"] + d["fx_cash_adj"])
        equity = end_sc + end_re + end_res

        d_ar = d["end_receivables"] - d["beg_receivables"]
        d_ap = d["end_payables"] - d["beg_payables"]
        d_ur = d["end_unearned_rev"] - d["beg_unearned_rev"]
        cash_tax = d["cash_taxes_paid"]

        # Interest/dividend income received is reclassified to investing, so strip it from CFO
        cfo = (pbt + book_da + d["interest_expense"] - d["non_cash_gains"] + d["other_noncash_equity"]
               - d["interest_div_received"] - d_ar - delta_inv + d_ap + d_ur - cash_tax)
        cfi = (-d["new_capex"] - d["investments_bought"] + d["investments_sold"]
               + d["interest_div_received"] - d["other_assets_net_increase"])
        cff = (d["new_shares_face_val"] + d["new_securities_premium"] + d["new_debt_issued"]
               - d["debt_lease_repaid"] - d["dividends_paid"] - d["interest_expense"])
        net_cash = cfo + cfi + cff + d["fx_cash_adj"]
        end_cash = d["beg_cash"] + net_cash

        end_fixed = d["beg_net_fixed_assets"] + d["new_capex"] - book_da
        end_inv_assets = (d["beg_investments"] + d["investments_bought"]
                          - d["investments_sold"] + d["non_cash_gains"])
        end_other_assets = d["beg_other_assets"] + d["other_assets_net_increase"]
        total_assets = (end_cash + d["end_receivables"] + d["end_inventory"] + end_fixed
                        + end_inv_assets + end_other_assets)

        end_debt = d["beg_debt"] + d["new_debt_issued"] - d["debt_lease_repaid"]
        end_dtl = d["beg_deferred_tax_liab"] + deferred_tax
        # OCI (e.g. actuarial gain) is non-cash: it moves the obligation, not cash
        end_other_liab = d["beg_other_liabilities"] + (current_tax - cash_tax) - d["oci_items"]
        total_liab = d["end_payables"] + d["end_unearned_rev"] + end_debt + end_dtl + end_other_liab
        total_le = total_liab + equity
        diff = total_assets - total_le

        beg_assets = (d["beg_cash"] + d["beg_receivables"] + d["beg_inventory"]
                      + d["beg_net_fixed_assets"] + d["beg_investments"] + d["beg_other_assets"])
        beg_le = (d["beg_payables"] + d["beg_unearned_rev"] + d["beg_debt"]
                  + d["beg_deferred_tax_liab"] + d["beg_other_liabilities"]
                  + d["beg_share_capital"] + d["beg_retained_earnings"] + d["beg_other_reserves"])
        opening_diff = beg_assets - beg_le

        def pct(n, base):
            return n / base * 100 if base else 0.0

        fcf = cfo - d["new_capex"]
        self.m = {
            "revenue_ops": revenue_ops, "gross_profit": gross_profit, "op_ebitda": op_ebitda,
            "total_ebitda": total_ebitda, "ebit": ebit, "pbt": pbt, "total_tax": total_tax,
            "pat": pat, "cfo": cfo, "cfi": cfi, "cff": cff, "end_cash": end_cash,
            "total_assets": total_assets, "total_liabilities": total_liab, "total_equity": equity,
            "balance_diff": diff, "opening_diff": opening_diff, "fcf": fcf,
        }

        def row(label, val, eq, rule):
            return (label, val, eq, rule)

        pnl = [
            row("Revenue from Operations", revenue_ops, "Goods + Services + Other Op Rev", "Ind AS 115: recognised on delivery, not cash receipt."),
            row("Other Non-Operating Income", d["other_non_op_income"], "FD interest + investment gains", "Non-core; includes non-cash fair-value gains."),
            row("Total Income", total_income, "Revenue + Other Income", "Aggregate inflows earned in the period."),
            row("Cost of Goods Sold (COGS)", -cogs, "Purchases + Traded Goods - change in total inventory", "Matching: unsold stock stays on the Balance Sheet."),
            row("Gross Profit", gross_profit, "Revenue - COGS", "Profit after direct material cost."),
            row("Operating Expenses (OpEx)", -opex, "Employee + Other OpEx", "Period costs expensed as incurred."),
            row("Operating EBITDA", op_ebitda, "Gross Profit - OpEx", "Core profit before D&A, excludes other income."),
            row("Total EBITDA (incl. Other Inc)", total_ebitda, "Operating EBITDA + Other Income", "Statutory headline EBITDA."),
            row("Book Depreciation & Amortization", -book_da, "Base D&A + (CapEx - Salvage)/Life", "Ind AS 16/38 systematic allocation; goodwill not amortised."),
            row("Operating Profit (EBIT)", ebit, "Total EBITDA - D&A", "Earning power before financing and tax."),
            row("Finance / Interest Cost", -d["interest_expense"], "Interest on borrowings and leases", "Financing cost."),
            row("Exceptional Items", -d["exceptional_items"], "One-off items", "Shown separately so analysts can normalise."),
            row("Profit Before Tax (PBT)", pbt, "EBIT - Interest - Exceptional", "Starting point for tax reconciliation."),
            row("Current Tax Expense", -current_tax, "Override, else Taxable Income x Rate", "Income Tax Act payable for the year."),
            row("Deferred Tax Expense / (Benefit)", -deferred_tax, "Override, else (Tax D&A - Book D&A) x Rate", "Ind AS 12 timing differences."),
            row("Total Tax Expense", -total_tax, "Current + Deferred", "Tax charge matched to PBT."),
            row("Net Profit (PAT)", pat, "PBT - Total Tax", "Flows to Retained Earnings."),
        ]
        bs = [
            row("ASSETS", None, "What the company owns", ""),
            row("Cash & Bank Balances", end_cash, "Beg Cash + Net Cash Change", "Must tie to the cash flow statement."),
            row("Trade Receivables", d["end_receivables"], "Input (ending balance)", "Uncollected customer invoices."),
            row("Inventories", d["end_inventory"], "Input (ending balance)", "Ind AS 2: lower of cost and NRV."),
            row("Net Fixed & Intangible Assets", end_fixed, "Beg + CapEx - Book D&A", "Cost less accumulated D&A."),
            row("Investments", end_inv_assets, "Beg + Bought - Sold + FV Gains", "Ind AS 109."),
            row("Other Assets (FDs, ROU, etc.)", end_other_assets, "Beg Other Assets + Net Increase", "Everything not modelled separately."),
            row("TOTAL ASSETS", total_assets, "Sum of assets", "Left side of the equation."),
            row("LIABILITIES", None, "What the company owes", ""),
            row("Trade Payables", d["end_payables"], "Input (ending balance)", "Unpaid supplier bills."),
            row("Unearned Revenue / Advances", d["end_unearned_rev"], "Input (ending balance)", "Ind AS 115 contract liability."),
            row("Debt & Lease Liabilities", end_debt, "Beg + Issued - Repaid", "Ind AS 116 lease principal included."),
            row("Deferred Tax Liabilities", end_dtl, "Beg DTL + Deferred Tax Expense", "Ind AS 12."),
            row("Other Liabilities & Tax Provisions", end_other_liab, "Beg + (Current Tax - Cash Tax) - OCI", "Unpaid tax, provisions, remeasurements."),
            row("Total Liabilities", total_liab, "Sum of liabilities", "Creditor claims."),
            row("EQUITY", None, "Shareholders' net worth", ""),
            row("Equity Share Capital", end_sc, "Beg + New Shares x Par", "Face value only."),
            row("Retained Earnings", end_re, "Beg + PAT - Dividends + OCI", "Cumulative retained profit."),
            row("Securities Premium & Reserves", end_res, "Beg + Premium + ESOP credit + FX reserve", "Capital surplus and other reserves."),
            row("Total Equity", equity, "Capital + RE + Reserves", "Book value."),
            row("TOTAL LIABILITIES & EQUITY", total_le, "Liabilities + Equity", "Right side of the equation."),
            row("Opening Balance Check (Diff)", opening_diff, "Beg Assets - (Beg Liab + Beg Equity)", "Must be 0 or the opening inputs are inconsistent."),
            row("Balance Sheet Checksum (Diff)", diff, "Assets - (Liab + Equity)", "Must be 0.00."),
        ]
        cf = [
            row("Profit Before Tax (PBT)", pbt, "From P&L", "Indirect method start."),
            row("(+) Book D&A", book_da, "+D&A", "Non-cash."),
            row("(+) Finance Costs Added Back", d["interest_expense"], "+Interest", "Reclassified to financing."),
            row("(+) Non-Cash Equity Credit (ESOP)", d["other_noncash_equity"], "+Share-based payment expense", "Non-cash."),
            row("(-) Non-Cash Unrealized Gains", -d["non_cash_gains"], "-Fair value mark-ups", "Paper gains."),
            row("(-) Interest / Dividends Received", -d["interest_div_received"], "-Investment income", "Reclassified to investing."),
            row("(-) Increase in Receivables", -d_ar, "-(End AR - Beg AR)", "Cash trapped in credit sales."),
            row("(-) Increase in Inventory", -delta_inv, "-(End Inv - Beg Inv)", "Cash spent on stock."),
            row("(+) Increase in Payables", d_ap, "+(End AP - Beg AP)", "Supplier financing."),
            row("(+) Increase in Unearned Revenue", d_ur, "+(End - Beg)", "Cash before revenue."),
            row("(-) Cash Taxes Paid", -cash_tax, "-Tax paid", "Replaces accrual tax."),
            row("Cash Flow from Operations (CFO)", cfo, "Sum of above", "Core cash generation."),
            row("(-) CapEx", -d["new_capex"], "-Additions", "Long-term asset spend."),
            row("(-) Investments Purchased", -d["investments_bought"], "-Purchases", "Investing outflow."),
            row("(+) Investments Sold", d["investments_sold"], "+Proceeds", "Investing inflow."),
            row("(-) Net Increase in Other Assets (FDs)", -d["other_assets_net_increase"], "-Net increase (maturity is +)", "Bank deposits placed or matured."),
            row("(+) Interest / Dividends Received", d["interest_div_received"], "+Cash yield", "Investing inflow."),
            row("Cash Flow from Investing (CFI)", cfi, "Sum of investing flows", ""),
            row("(+) Equity Issued", d["new_shares_face_val"] + d["new_securities_premium"], "Par + Premium", "ESOP / share issues."),
            row("(+) Borrowings", d["new_debt_issued"], "+New loans", ""),
            row("(-) Debt & Lease Principal Repaid", -d["debt_lease_repaid"], "-Principal", ""),
            row("(-) Interest Paid", -d["interest_expense"], "-Interest", ""),
            row("(-) Dividends Paid", -d["dividends_paid"], "-Dividends", ""),
            row("Cash Flow from Financing (CFF)", cff, "Sum of financing flows", ""),
            row("FX / Other Cash Adjustments", d["fx_cash_adj"], "Input", "Booked to reserves (OCI)."),
            row("Net Change in Cash", net_cash, "CFO + CFI + CFF + FX", ""),
            row("Beginning Cash Balance", d["beg_cash"], "Prior year closing", ""),
            row("ENDING CASH BALANCE", end_cash, "Beg + Net Change", "Ties to the Balance Sheet."),
        ]
        tax = [
            row("BOOK-TO-TAX COMPUTATION", None, "", ""),
            row("Accounting PBT", pbt, "From P&L", ""),
            row("(+) Book D&A", book_da, "+Book D&A", ""),
            row("(-) Tax WDV Depreciation", -d["tax_depreciation_wdv"], "-IT Act depreciation", ""),
            row("(+) Disallowed Expenses", d["disallowed_expenses_43b"], "+Sec 43B/40A", ""),
            row("(-) Exempt Income", -d["exempt_income"], "-Exempt items", ""),
            row("Net Taxable Income", taxable, "max(0, PBT + BookDA - TaxDA + Perm)", "Loss carry-forward not modelled."),
            row("Statutory Tax Rate (%)", d["statutory_tax_rate_pct"], "25.17% under Sec 115BAA", ""),
            row("Current Tax", current_tax, "Taxable x Rate (or override)", ""),
            row("DEFERRED TAX ROLL-FORWARD", None, "", ""),
            row("Beginning DTL", d["beg_deferred_tax_liab"], "Prior year", ""),
            row("Timing Difference", timing, "Tax D&A - Book D&A", ""),
            row("(+) Deferred Tax Expense", deferred_tax, "Timing x Rate (or override)", ""),
            row("Ending DTL", end_dtl, "Beg + Deferred", ""),
            row("Total Tax Expense", total_tax, "Current + Deferred", ""),
            row("Effective Tax Rate (%)", etr, "Total Tax / PBT x 100", ""),
            row("Cash Taxes Paid", cash_tax, "Input", ""),
        ]
        cfa = {
            "Gross Margin (%)": f"{pct(gross_profit, revenue_ops):.2f}%",
            "Operating EBITDA Margin (%)": f"{pct(op_ebitda, revenue_ops):.2f}%",
            "Effective Tax Rate": f"{etr:.2f}%",
            "Free Cash Flow (FCF)": f"{fcf:,.2f}",
            "Cash Conversion (CFO / PAT)": f"{(cfo / pat if pat else 0.0):.2f}x",
            "Return on Equity (ROE %)": f"{pct(pat, equity):.2f}%",
        }
        return {"pnl": pnl, "bs": bs, "cf": cf, "tax": tax, "cfa": cfa}

    def reconcile(self, reported: dict, tol_pct: float = 0.5) -> list:
        """Compare engine metrics with reported figures; tolerance is % of the reported value."""
        if not self.m:
            self.compute_all()
        out = []
        for key, rep in reported.items():
            if key not in self.m:
                out.append({"metric": key, "status": "UNKNOWN_METRIC"})
                continue
            calc = self.m[key]
            diff = calc - rep
            ok = abs(diff) <= max(0.01, abs(rep) * tol_pct / 100.0)
            out.append({"metric": key, "reported": rep, "engine": round(calc, 4),
                        "diff": round(diff, 4), "status": "MATCH" if ok else "MISMATCH"})
        return out


def run_payload(payload: dict) -> dict:
    if "preset" in payload:
        base = PRESETS[payload["preset"]]
        inputs, reported = base["inputs"], base["reported"]
    else:
        inputs, reported = payload["inputs"], payload.get("reported", {})
    eng = FinancialStatementEngine(inputs)
    stmts = eng.compute_all()
    internal = [
        {"check": "opening_balance_sheet_balances", "diff": round(eng.m["opening_diff"], 4),
         "status": "PASS" if abs(eng.m["opening_diff"]) < 0.01 else "FAIL"},
        {"check": "closing_balance_sheet_balances", "diff": round(eng.m["balance_diff"], 4),
         "status": "PASS" if abs(eng.m["balance_diff"]) < 0.01 else "FAIL"},
    ]
    return {
        "metrics": {k: round(v, 4) for k, v in eng.m.items()},
        "internal_checks": internal,
        "reported_vs_engine": eng.reconcile(reported) if reported else [],
        "statements": {k: [list(r) for r in v] for k, v in stmts.items() if k != "cfa"},
        "ratios": stmts["cfa"],
    }


def main():
    raw = open(sys.argv[1], encoding="utf-8").read() if len(sys.argv) > 1 else sys.stdin.read()
    print(json.dumps(run_payload(json.loads(raw)), indent=2))


if __name__ == "__main__":
    main()
