import tkinter as tk
from tkinter import ttk, messagebox


class ToolTip:
    """Hover tooltip helper for paperwork rules and beginner guidance."""

    def __init__(self, widget, text_func):
        self.widget = widget
        self.text_func = text_func
        self.tipwindow = None
        widget.bind("<Enter>", self.show_tip)
        widget.bind("<Leave>", self.hide_tip)

    def show_tip(self, event=None):
        text = self.text_func()
        if self.tipwindow or not text:
            return
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 5
        self.tipwindow = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        label = tk.Label(
            tw,
            text=text,
            justify=tk.LEFT,
            background="#0f172a",
            foreground="#f8fafc",
            relief=tk.SOLID,
            borderwidth=1,
            font=("Segoe UI", 9),
            padx=10,
            pady=6,
            wraplength=380,
        )
        label.pack()

    def hide_tip(self, event=None):
        if self.tipwindow:
            self.tipwindow.destroy()
            self.tipwindow = None


import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "market-scan-verify", "scripts"))
from fs_engine import FinancialStatementEngine, SAMPLE_COMPANY


class AccountingApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("CPA / CFA Smart Financial Statement & Tax Engine v4.0")
        self.geometry("1460x900")
        self.configure(bg="#f4f6f9")

        self.entries = {}
        self.presets = self._build_presets()
        self.paperwork_catalog = self._build_paperwork_catalog()
        self._setup_ui()
        self.load_preset("Blank Company (Start from Scratch)")

    def _build_paperwork_catalog(self) -> dict:
        return {
            "1. Customer Invoices & Bank Interest Slips": {
                "rule": (
                    "ACCRUAL RULE (Block 1): Record revenue when goods/services are DELIVERED, "
                    "even if the customer hasn't paid cash yet. Uncollected bills increase Ending Receivables."
                ),
                "actions": {
                    "Sold Goods on Credit (Unpaid Invoice)": [
                        ("goods_sold", 1.0),
                        ("end_receivables", 1.0),
                    ],
                    "Sold Goods for Immediate Cash": [
                        ("goods_sold", 1.0),
                    ],
                    "Delivered Services on Credit (Unpaid)": [
                        ("services_rendered", 1.0),
                        ("end_receivables", 1.0),
                    ],
                    "Collected Cash from Existing Receivable": [
                        ("end_receivables", -1.0),
                    ],
                    "Received Upfront Customer Advance (Unearned)": [
                        ("end_unearned_rev", 1.0),
                    ],
                    "Received Bank FD Interest (Cash)": [
                        ("other_non_op_income", 1.0),
                        ("interest_div_received", 1.0),
                    ],
                    "Booked Unrealized Fair-Value Gain (Non-Cash)": [
                        ("other_non_op_income", 1.0),
                        ("non_cash_gains", 1.0),
                    ],
                },
            },
            "2. Vendor Bills, Payroll & Loan Statements": {
                "rule": (
                    "MATCHING RULE (Block 2): Record expenses incurred to earn this year's sales. "
                    "Unpaid vendor bills increase Ending Payables; exclude long-term asset purchases."
                ),
                "actions": {
                    "Bought Raw Materials on Credit (Unpaid Bill)": [
                        ("raw_materials", 1.0),
                        ("end_payables", 1.0),
                    ],
                    "Bought Raw Materials for Immediate Cash": [
                        ("raw_materials", 1.0),
                    ],
                    "Paid Cash to Settle Existing Supplier Payable": [
                        ("end_payables", -1.0),
                    ],
                    "Paid Employee Salaries & Wages (Cash)": [
                        ("employee_cost", 1.0),
                    ],
                    "Paid Freight, Ads & Office OpEx (Cash)": [
                        ("freight_marketing_other", 1.0),
                    ],
                    "Paid Loan / Lease Interest (Cash)": [
                        ("interest_expense", 1.0),
                    ],
                },
            },
            "3. Tax Return & Asset Tax Register": {
                "rule": (
                    "INCOME TAX & IND AS 12 RULE (Block 3): Tax authorities allow fixed WDV depreciation "
                    "rates instead of book useful life, creating Deferred Tax Liabilities (DTL)."
                ),
                "actions": {
                    "Recorded Tax WDV Depreciation (IT Act Register)": [
                        ("tax_depreciation_wdv", 1.0),
                    ],
                    "Added Disallowed Expense (Sec 43B / CSR)": [
                        ("disallowed_expenses_43b", 1.0),
                    ],
                    "Recorded Exempt / Special Rate Income": [
                        ("exempt_income", 1.0),
                    ],
                    "Paid Income Tax Challan (Cash Outflow)": [
                        ("cash_taxes_paid", 1.0),
                    ],
                },
            },
            "4. Fixed Asset Register & CapEx Invoices": {
                "rule": (
                    "CAPITALIZATION RULE (Block 4): Assets lasting >1 year (machines, software) go into "
                    "New CapEx rather than OpEx, and are expensed gradually via Book D&A."
                ),
                "actions": {
                    "Purchased Machinery / Software (New CapEx Cash)": [
                        ("new_capex", 1.0),
                    ],
                    "Recorded Annual Book D&A Charge": [
                        ("existing_da", 1.0),
                    ],
                },
            },
            "5. Last Year's Annual Report (Opening Balances t-1)": {
                "rule": (
                    "OPENING STATE RULE (Block 5): Day 1 of this year equals Day 365 of last year. "
                    "Always keep Opening Assets = Opening Liabilities + Opening Equity."
                ),
                "actions": {
                    "Opening Cash + Opening Share Capital (Balanced)": [
                        ("beg_cash", 1.0),
                        ("beg_share_capital", 1.0),
                    ],
                    "Opening Inventory + Opening Retained Earnings": [
                        ("beg_inventory", 1.0),
                        ("end_inventory", 1.0),
                        ("beg_retained_earnings", 1.0),
                    ],
                    "Opening Fixed Assets + Opening Retained Earnings": [
                        ("beg_net_fixed_assets", 1.0),
                        ("beg_retained_earnings", 1.0),
                    ],
                    "Opening Receivables + Opening Retained Earnings": [
                        ("beg_receivables", 1.0),
                        ("end_receivables", 1.0),
                        ("beg_retained_earnings", 1.0),
                    ],
                    "Opening Debt + Opening Cash (Loan Carryforward)": [
                        ("beg_cash", 1.0),
                        ("beg_debt", 1.0),
                    ],
                },
            },
            "6. Year-End Warehouse Count & Financing Book": {
                "rule": (
                    "CASH REALITY & FINANCING RULE (Block 6): Unsold warehouse stock lowers COGS; "
                    "new shares, debt repayments, and dividends flow through Financing Cash Flow."
                ),
                "actions": {
                    "Year-End Warehouse Count: Increase Ending Inventory": [
                        ("end_inventory", 1.0),
                    ],
                    "Issued New Shares at Face Value (Cash Inflow)": [
                        ("new_shares_face_val", 1.0),
                    ],
                    "Collected Securities Premium on Shares (Cash)": [
                        ("new_securities_premium", 1.0),
                    ],
                    "Raised New Bank Loan (Cash Inflow)": [
                        ("new_debt_issued", 1.0),
                    ],
                    "Repaid Loan / Lease Principal (Cash Outflow)": [
                        ("debt_lease_repaid", 1.0),
                    ],
                    "Paid Cash Dividends to Shareholders": [
                        ("dividends_paid", 1.0),
                    ],
                },
            },
        }

    def _build_presets(self) -> dict:
        blank = {
            "goods_sold": 0.0,
            "services_rendered": 0.0,
            "other_op_rev": 0.0,
            "other_non_op_income": 0.0,
            "non_cash_gains": 0.0,
            "raw_materials": 0.0,
            "traded_goods": 0.0,
            "employee_cost": 0.0,
            "freight_marketing_other": 0.0,
            "interest_expense": 0.0,
            "exceptional_items": 0.0,
            "statutory_tax_rate_pct": 25.17,
            "tax_depreciation_wdv": 0.0,
            "disallowed_expenses_43b": 0.0,
            "exempt_income": 0.0,
            "cash_taxes_paid": 0.0,
            "existing_da": 0.0,
            "new_capex": 0.0,
            "capex_salvage": 0.0,
            "capex_life": 0.0,
            "beg_cash": 0.0,
            "beg_receivables": 0.0,
            "beg_inventory": 0.0,
            "beg_net_fixed_assets": 0.0,
            "beg_investments": 0.0,
            "beg_payables": 0.0,
            "beg_unearned_rev": 0.0,
            "beg_debt": 0.0,
            "beg_deferred_tax_liab": 0.0,
            "beg_other_liabilities": 0.0,
            "beg_share_capital": 0.0,
            "beg_retained_earnings": 0.0,
            "beg_other_reserves": 0.0,
            "end_receivables": 0.0,
            "end_inventory": 0.0,
            "end_payables": 0.0,
            "end_unearned_rev": 0.0,
            "investments_bought": 0.0,
            "investments_sold": 0.0,
            "interest_div_received": 0.0,
            "new_shares_face_val": 0.0,
            "new_securities_premium": 0.0,
            "new_debt_issued": 0.0,
            "debt_lease_repaid": 0.0,
            "dividends_paid": 0.0,
            "oci_items": 0.0,
            "fx_cash_adj": 0.0,
        }


        apex = {
            "goods_sold": 0.0,
            "services_rendered": 150000.0,
            "other_op_rev": 0.0,
            "other_non_op_income": 0.0,
            "non_cash_gains": 0.0,
            "raw_materials": 0.0,
            "traded_goods": 40000.0,
            "employee_cost": 35000.0,
            "freight_marketing_other": 15000.0,
            "interest_expense": 0.0,
            "exceptional_items": 0.0,
            "statutory_tax_rate_pct": 25.00,
            "tax_depreciation_wdv": 15000.0,
            "disallowed_expenses_43b": 0.0,
            "exempt_income": 0.0,
            "cash_taxes_paid": 11250.0,
            "existing_da": 0.0,
            "new_capex": 60000.0,
            "capex_salvage": 0.0,
            "capex_life": 5.0,
            "beg_cash": 200000.0,
            "beg_receivables": 0.0,
            "beg_inventory": 0.0,
            "beg_net_fixed_assets": 0.0,
            "beg_investments": 0.0,
            "beg_payables": 0.0,
            "beg_unearned_rev": 0.0,
            "beg_debt": 0.0,
            "beg_deferred_tax_liab": 0.0,
            "beg_other_liabilities": 0.0,
            "beg_share_capital": 200000.0,
            "beg_retained_earnings": 0.0,
            "beg_other_reserves": 0.0,
            "end_receivables": 25000.0,
            "end_inventory": 0.0,
            "end_payables": 8000.0,
            "end_unearned_rev": 60000.0,
            "investments_bought": 0.0,
            "investments_sold": 0.0,
            "interest_div_received": 0.0,
            "new_shares_face_val": 0.0,
            "new_securities_premium": 0.0,
            "new_debt_issued": 0.0,
            "debt_lease_repaid": 0.0,
            "dividends_paid": 0.0,
            "oci_items": 0.0,
            "fx_cash_adj": 0.0,
        }

        return {
            "Blank Company (Start from Scratch)": blank,
            "Sample Company (10-step script)": dict(blank, **SAMPLE_COMPANY),
            "Beginner SaaS Company (Apex Cloud)": apex,
        }

    def _setup_ui(self):
        # --- TOP BAR: TITLE & PRESETS ---
        top_bar = tk.Frame(self, bg="#1e293b", pady=8, padx=15)
        top_bar.pack(fill=tk.X)

        tk.Label(
            top_bar,
            text="Smart Paperwork Sorter & CPA/CFA Financial Engine (v4.0)",
            fg="white",
            bg="#1e293b",
            font=("Segoe UI", 12, "bold"),
        ).pack(side=tk.LEFT)

        btn_frame = tk.Frame(top_bar, bg="#1e293b")
        btn_frame.pack(side=tk.RIGHT)

        tk.Label(
            btn_frame, text="Preset:", fg="#cbd5e1", bg="#1e293b", font=("Segoe UI", 9)
        ).pack(side=tk.LEFT, padx=(0, 5))

        self.preset_var = tk.StringVar(value="Blank Company (Start from Scratch)")
        preset_menu = ttk.Combobox(
            btn_frame,
            textvariable=self.preset_var,
            values=list(self.presets.keys()),
            state="readonly",
            width=36,
        )
        preset_menu.pack(side=tk.LEFT, padx=5)
        preset_menu.bind(
            "<<ComboboxSelected>>", lambda e: self.load_preset(self.preset_var.get())
        )

        calc_btn = tk.Button(
            btn_frame,
            text="Recalculate All >",
            command=self.calculate,
            bg="#10b981",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=12,
            pady=4,
            cursor="hand2",
        )
        calc_btn.pack(side=tk.LEFT, padx=(8, 0))

        # --- MAIN SMART PAPERWORK INTAKE BAR ---
        intake_frame = tk.LabelFrame(
            self,
            text=" Main Smart Paperwork Intake (Hover over dropdown or 'i' for Accounting Rule -> Auto-Routes to Blocks 1-6) ",
            bg="#eff6ff",
            fg="#1e3a8a",
            font=("Segoe UI", 9, "bold"),
            padx=12,
            pady=8,
        )
        intake_frame.pack(fill=tk.X, padx=10, pady=(8, 2))

        tk.Label(
            intake_frame,
            text="1. What Paperwork You Have:",
            bg="#eff6ff",
            fg="#1e293b",
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(0, 5))

        paperwork_keys = list(self.paperwork_catalog.keys())
        self.paperwork_var = tk.StringVar(value=paperwork_keys[0])
        self.paperwork_combo = ttk.Combobox(
            intake_frame,
            textvariable=self.paperwork_var,
            values=paperwork_keys,
            state="readonly",
            width=40,
        )
        self.paperwork_combo.grid(row=0, column=1, padx=5)
        self.paperwork_combo.bind("<<ComboboxSelected>>", self._on_paperwork_change)

        info_badge = tk.Label(
            intake_frame,
            text=" i ",
            bg="#2563eb",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            cursor="question_arrow",
            padx=4,
        )
        info_badge.grid(row=0, column=2, padx=(0, 12))

        ToolTip(
            self.paperwork_combo,
            lambda: self.paperwork_catalog[self.paperwork_var.get()]["rule"],
        )
        ToolTip(
            info_badge,
            lambda: self.paperwork_catalog[self.paperwork_var.get()]["rule"],
        )

        tk.Label(
            intake_frame,
            text="2. Transaction Details (Sold/Bought/Paid):",
            bg="#eff6ff",
            fg="#1e293b",
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=3, sticky="w", padx=(0, 5))

        self.action_var = tk.StringVar()
        self.action_combo = ttk.Combobox(
            intake_frame,
            textvariable=self.action_var,
            state="readonly",
            width=42,
        )
        self.action_combo.grid(row=0, column=4, padx=5)
        self.action_combo.bind("<<ComboboxSelected>>", self._update_routing_preview)

        tk.Label(
            intake_frame,
            text="3. Amount:",
            bg="#eff6ff",
            fg="#1e293b",
            font=("Segoe UI", 9, "bold"),
        ).grid(row=0, column=5, sticky="w", padx=(10, 5))

        self.amount_entry = ttk.Entry(intake_frame, width=14, justify="right")
        self.amount_entry.grid(row=0, column=6, padx=5)
        self.amount_entry.bind("<Return>", lambda e: self.post_paperwork())

        post_btn = tk.Button(
            intake_frame,
            text="+ Auto-Sort & Post",
            command=self.post_paperwork,
            bg="#2563eb",
            fg="white",
            font=("Segoe UI", 9, "bold"),
            relief=tk.FLAT,
            padx=12,
            pady=3,
            cursor="hand2",
        )
        post_btn.grid(row=0, column=7, padx=(8, 0))

        self.rule_preview_var = tk.StringVar()
        tk.Label(
            intake_frame,
            textvariable=self.rule_preview_var,
            bg="#eff6ff",
            fg="#0369a1",
            font=("Segoe UI", 8, "italic"),
            anchor="w",
        ).grid(row=1, column=0, columnspan=8, sticky="w", pady=(5, 0))

        self._on_paperwork_change()

        # --- MAIN SPLIT PANE ---
        paned = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=10, pady=8)

        # LEFT PANEL: Categorized Inputs (Blocks 1-6)
        left_container = ttk.LabelFrame(
            paned, text=" Stage 0: Auto-Sorted Ledger Blocks (1 to 6) ", padding=5
        )
        paned.add(left_container, weight=1)

        canvas = tk.Canvas(left_container, bg="#ffffff", highlightthickness=0)
        scrollbar = ttk.Scrollbar(left_container, orient="vertical", command=canvas.yview)
        self.input_frame = tk.Frame(canvas, bg="#ffffff")

        self.input_frame.bind(
            "<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        canvas.create_window((0, 0), window=self.input_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._build_input_fields()

        # RIGHT PANEL: Outputs with Equations & Rules
        right_container = ttk.LabelFrame(
            paned,
            text=" Calculated Financial Statements (Value + Exact Equation + Accounting Rule) ",
            padding=8,
        )
        paned.add(right_container, weight=3)

        self.kpi_frame = tk.Frame(right_container, bg="#e2e8f0", pady=6, padx=8)
        self.kpi_frame.pack(fill=tk.X, pady=(0, 8))

        self.notebook = ttk.Notebook(right_container)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.trees = {}
        tabs = [
            ("pnl", "1. Income Statement (P&L)"),
            ("bs", "2. Balance Sheet (Snapshot)"),
            ("cf", "3. Cash Flow Statement"),
            ("tax", "4. Tax & Regulatory Recon"),
        ]
        for key, title in tabs:
            frame = tk.Frame(self.notebook)
            self.notebook.add(frame, text=title)

            tree = ttk.Treeview(
                frame,
                columns=("Line Item", "Amount", "Equation", "Rule"),
                show="headings",
                height=22,
            )
            tree.heading("Line Item", text="Financial Statement Line Item")
            tree.heading("Amount", text="Calculated Value")
            tree.heading("Equation", text="Exact Formula / Equation")
            tree.heading("Rule", text="Accounting Rule / Approximation")

            tree.column("Line Item", width=250, anchor="w")
            tree.column("Amount", width=120, anchor="e")
            tree.column("Equation", width=230, anchor="w")
            tree.column("Rule", width=360, anchor="w")

            tree.tag_configure(
                "header", background="#1e293b", foreground="white", font=("Segoe UI", 9, "bold")
            )
            tree.tag_configure("total", background="#dbeafe", font=("Segoe UI", 9, "bold"))
            tree.tag_configure(
                "warn", background="#fee2e2", foreground="#991b1b", font=("Segoe UI", 9, "bold")
            )

            y_scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
            tree.configure(yscrollcommand=y_scroll.set)
            tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            y_scroll.pack(side=tk.RIGHT, fill=tk.Y)
            self.trees[key] = tree

    def _on_paperwork_change(self, event=None):
        selected_folder = self.paperwork_var.get()
        actions = list(self.paperwork_catalog[selected_folder]["actions"].keys())
        self.action_combo["values"] = actions
        if actions:
            self.action_var.set(actions[0])
        self._update_routing_preview()

    def _update_routing_preview(self, event=None):
        folder = self.paperwork_var.get()
        action = self.action_var.get()
        if not folder or not action:
            return
        rule_text = self.paperwork_catalog[folder]["rule"]
        targets = self.paperwork_catalog[folder]["actions"][action]
        target_str = ", ".join(
            [f"{'+' if mult > 0 else '-'}{field}" for field, mult in targets]
        )
        self.rule_preview_var.set(f"{rule_text}   |   Auto-Routes To: [{target_str}]")

    def post_paperwork(self):
        try:
            amt = float(self.amount_entry.get())
        except ValueError:
            messagebox.showwarning("Invalid Amount", "Please enter a valid numeric amount.")
            return

        if amt == 0:
            return

        folder = self.paperwork_var.get()
        action = self.action_var.get()
        targets = self.paperwork_catalog[folder]["actions"][action]

        for field_key, multiplier in targets:
            if field_key in self.entries:
                curr_val = float(self.entries[field_key].get() or 0.0)
                new_val = round(curr_val + (amt * multiplier), 4)
                self.entries[field_key].delete(0, tk.END)
                self.entries[field_key].insert(0, str(new_val))
                self.entries[field_key].configure(background="#fef08a")

        self.amount_entry.delete(0, tk.END)
        self.calculate()

    def _build_input_fields(self):
        groups = [
            (
                "1. Revenue & Non-Operating Income",
                [
                    ("goods_sold", "Product / Goods Revenue"),
                    ("services_rendered", "Service Revenue"),
                    ("other_op_rev", "Other Operating Revenue"),
                    ("other_non_op_income", "Other Income (FD / Fair Value)"),
                    ("non_cash_gains", "Of which: Non-Cash Gains"),
                ],
            ),
            (
                "2. Direct Costs & Operating Expenses",
                [
                    ("raw_materials", "Raw Material Purchases (consumed + stock build)"),
                    ("traded_goods", "Purchases of Traded Goods"),
                    ("employee_cost", "Employee Benefits & Salaries"),
                    ("freight_marketing_other", "Other OpEx (Freight, Ads, Admin)"),
                    ("interest_expense", "Interest / Finance Cost"),
                    ("exceptional_items", "Exceptional / One-Off Expense"),
                ],
            ),
            (
                "3. Regulatory Tax Layer (IT Act & Ind AS 12)",
                [
                    ("statutory_tax_rate_pct", "Statutory Corporate Tax Rate (%)"),
                    ("tax_depreciation_wdv", "Tax Depreciation (IT Act WDV)"),
                    ("disallowed_expenses_43b", "Disallowed Expenses (Sec 43B)"),
                    ("exempt_income", "Exempt / Special Rate Income"),
                    ("cash_taxes_paid", "Actual Cash Taxes Paid"),
                    ("current_tax_override", "Reported Current Tax (0 = compute)"),
                    ("deferred_tax_override", "Reported Deferred Tax (0 = compute)"),
                ],
            ),
            (
                "4. CapEx & Book Depreciation Rules",
                [
                    ("existing_da", "Base Book D&A"),
                    ("new_capex", "New CapEx / Intangible Additions"),
                    ("capex_salvage", "New CapEx Salvage Value"),
                    ("capex_life", "New CapEx Useful Life (Years)"),
                ],
            ),
            (
                "5. Beginning Balance Sheet (Start t-1)",
                [
                    ("beg_cash", "Beginning Cash & Bank"),
                    ("beg_receivables", "Beginning Trade Receivables"),
                    ("beg_inventory", "Beginning Inventory"),
                    ("beg_net_fixed_assets", "Beginning Net Fixed Assets"),
                    ("beg_investments", "Beginning Investments"),
                    ("beg_other_assets", "Beginning Other Assets (FDs, ROU...)"),
                    ("beg_payables", "Beginning Trade Payables"),
                    ("beg_unearned_rev", "Beginning Unearned Revenue"),
                    ("beg_debt", "Beginning Debt & Leases"),
                    ("beg_deferred_tax_liab", "Beginning Deferred Tax Liab (DTL)"),
                    ("beg_other_liabilities", "Beginning Other Liabilities"),
                    ("beg_share_capital", "Beginning Share Capital"),
                    ("beg_retained_earnings", "Beginning Retained Earnings"),
                    ("beg_other_reserves", "Beginning Reserves & Premium"),
                ],
            ),
            (
                "6. Ending Working Capital & Flows (t)",
                [
                    ("end_receivables", "Ending Trade Receivables"),
                    ("end_inventory", "Ending Inventory"),
                    ("end_payables", "Ending Trade Payables"),
                    ("end_unearned_rev", "Ending Unearned Revenue"),
                    ("investments_bought", "New Investments Purchased"),
                    ("investments_sold", "Investments Sold / FDs Matured"),
                    ("interest_div_received", "Cash Interest / Div Received"),
                    ("new_shares_face_val", "New Equity Issued (Par Value)"),
                    ("new_securities_premium", "New Securities Premium"),
                    ("new_debt_issued", "New Borrowings Raised"),
                    ("debt_lease_repaid", "Debt / Lease Principal Repaid"),
                    ("dividends_paid", "Cash Dividends Paid"),
                    ("oci_items", "Other Comprehensive Income"),
                    ("fx_cash_adj", "FX / Other Cash Adjustments"),
                    ("other_assets_net_increase", "Net Increase in Other Assets (FD maturity = -)"),
                    ("other_noncash_equity", "Non-Cash Equity Credit (ESOP)"),
                ],
            ),
        ]

        row = 0
        for section_title, fields in groups:
            lbl = tk.Label(
                self.input_frame,
                text=section_title,
                bg="#e2e8f0",
                fg="#0f172a",
                font=("Segoe UI", 8, "bold"),
                anchor="w",
                padx=6,
                pady=3,
            )
            lbl.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(6, 2))
            row += 1

            for key, label_text in fields:
                tk.Label(
                    self.input_frame,
                    text=label_text,
                    bg="#ffffff",
                    fg="#334155",
                    font=("Segoe UI", 8),
                    anchor="w",
                    padx=6,
                ).grid(row=row, column=0, sticky="w", pady=1)

                entry = tk.Entry(
                    self.input_frame,
                    width=13,
                    justify="right",
                    relief=tk.SOLID,
                    bd=1,
                    font=("Segoe UI", 8),
                )
                entry.grid(row=row, column=1, sticky="e", padx=6, pady=1)
                self.entries[key] = entry
                row += 1

    def load_preset(self, preset_name: str):
        data = self.presets[preset_name]
        for key, val in data.items():
            if key in self.entries:
                self.entries[key].configure(background="#ffffff")
                self.entries[key].delete(0, tk.END)
                self.entries[key].insert(0, str(val))
        self.calculate()

    def calculate(self):
        try:
            inputs = {k: float(v.get() or 0.0) for k, v in self.entries.items()}
        except ValueError:
            messagebox.showerror("Input Error", "Please ensure all fields contain valid numbers.")
            return

        engine = FinancialStatementEngine(inputs)
        results = engine.compute_all()

        for widget in self.kpi_frame.winfo_children():
            widget.destroy()

        for k, v in results["cfa"].items():
            card = tk.Frame(self.kpi_frame, bg="white", padx=8, pady=3, relief=tk.RIDGE, bd=1)
            card.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)
            tk.Label(card, text=k, bg="white", fg="#64748b", font=("Segoe UI", 8)).pack()
            tk.Label(card, text=v, bg="white", fg="#0f172a", font=("Segoe UI", 9, "bold")).pack()

        bold_keys = {
            "Total Income",
            "Gross Profit",
            "Operating EBITDA",
            "Operating Profit (EBIT)",
            "Profit Before Tax (PBT)",
            "Total Tax Expense",
            "Net Profit (PAT)",
            "TOTAL ASSETS",
            "Total Liabilities",
            "Total Equity",
            "TOTAL LIABILITIES & EQUITY",
            "Cash Flow from Operations (CFO)",
            "Cash Flow from Investing (CFI)",
            "Cash Flow from Financing (CFF)",
            "ENDING CASH BALANCE",
            "Net Taxable Income",
            "Current Tax Liability (Payable)",
            "Ending Deferred Tax Liability (DTL)",
            "Total P&L Tax Expense (Current + Deferred)",
        }

        for tab_key in ["pnl", "bs", "cf", "tax"]:
            tree = self.trees[tab_key]
            for item in tree.get_children():
                tree.delete(item)

            for line_item, val, eq_text, rule_text in results[tab_key]:
                if val is None:
                    tree.insert(
                        "", tk.END, values=(line_item, "", eq_text, rule_text), tags=("header",)
                    )
                else:
                    formatted_val = f"{val:,.2f}"
                    tag = ()
                    if "Checksum" in line_item:
                        tag = ("total",) if abs(val) < 0.01 else ("warn",)
                    elif line_item in bold_keys:
                        tag = ("total",)
                    tree.insert(
                        "",
                        tk.END,
                        values=(line_item, formatted_val, eq_text, rule_text),
                        tags=tag,
                    )


if __name__ == "__main__":
    app = AccountingApp()
    app.mainloop()
