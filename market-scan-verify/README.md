# Market Scan Verify

A Python package and agent skill for an explainable NSE/BSE equity-research workflow: scan market conditions, rank volatile liquid stocks, retrieve exchange-filed annual reports, compare reported statement totals with a transparent calculation engine, and produce fundamental and technical analysis.

This is a research and learning tool, not investment, tax, or legal advice. It does not submit trades or make autonomous investment decisions.

## Install

```bash
python -m pip install market-scan-verify
```

Python 3.10+ is required. The package installs the CLI and its yfinance, pandas, requests, and pypdf dependencies.

If your system uses `python3` instead of `python`, run `python3 -m pip install market-scan-verify`. Upgrade an existing install with `python -m pip install --upgrade market-scan-verify`.

## CLI use

```bash
market-scan-verify check
market-scan-verify scan --top 3
market-scan-verify scan --sectors Bank FMCG Auto --days 20 --top 3
market-scan-verify lookup "company name"
market-scan-verify fetch --symbol SYM --code BSE_CODE --year 2026
market-scan-verify verify ./research_runs/SYM/filled.json
```

Outputs are written under `./research_runs/` in the current directory. Override the location with `--runs-dir DIR` before the command, or set `RESEARCH_RUNS_DIR`.

The `fetch` command retrieves the exchange filing and extracts statement-page text. It creates a `payload.json` template; a user or assistant maps the extracted statements to the documented inputs, then runs `verify`. Mapping is deliberately not automatic: financial statement layouts and accounting policies differ among issuers.

## Use the calculation engine in Python

```python
from market_scan_verify import FinancialStatementEngine, run_payload

engine = FinancialStatementEngine({"goods_sold": 1000, "raw_materials": 600})
statements = engine.compute_all()
print(statements["pnl"])
print(engine.m["balance_diff"])

result = run_payload({"inputs": {"goods_sold": 1000}, "reported": {"revenue_ops": 1000}})
```

The engine itself uses only the Python standard library. See `references/engine_reference.md` for its model assumptions and input schema.

## Import the agent skill

The installed distribution includes `market_scan_verify/SKILL.md`, `data/universe.json`, and the engine reference. To use it as an agent skill, find the installed package location with:

```bash
python -c "import market_scan_verify, pathlib; print(pathlib.Path(market_scan_verify.__file__).parent)"
```

Copy that package directory into the AI client's skill directory and name the installed folder `market-scan-verify`, or provide its `SKILL.md` as the agent instructions and make the package CLI available in the agent environment. Skill discovery conventions vary between clients; Python package installation alone does not activate an agent skill.

## Data, sources, and limitations

- Market prices and indicators are fetched from Yahoo Finance; exchange annual-report metadata and PDFs are fetched from BSE. Network availability, provider throttling, ticker changes, and data corrections can affect results.
- The default universe is a sample sector list in `data/universe.json`, not a complete exchange index constituent file. Review/update it before relying on scan coverage.
- Statement extraction uses PDF text and heuristics. It may miss scanned pages or include nearby summary pages; verify all extracted pages against the source PDF.
- The engine is an aggregate model, not bookkeeping software. It does not model every accounting standard or cash flow line. Read mismatch explanations; never plug unexplained differences merely to force a balance.
- The package does not provide legal, tax, or investment recommendations.

## License

This package is distributed under the MIT License. See `LICENSE` for the terms.
