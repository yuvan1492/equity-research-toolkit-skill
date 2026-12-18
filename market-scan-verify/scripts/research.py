"""Equity research pipeline CLI. Run with any working directory:

  python scripts/research.py check
  python scripts/research.py scan [--universe FILE] [--sectors A B] [--days 20] [--top 3] [--out FILE]
  python scripts/research.py lookup "company name"
  python scripts/research.py fetch --symbol SYM --code BSE_SCRIP_CODE [--year 2026] [--consolidated]
  python scripts/research.py verify PATH/payload.json

Outputs go to ./research_runs (current directory) unless --runs-dir or RESEARCH_RUNS_DIR is set.
Paths inside the skill (data/, sibling scripts) are resolved relative to this file.
"""
import argparse
import importlib
import json
import os
import re
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(HERE)
sys.path.insert(0, HERE)
RUNS = os.path.abspath(os.environ.get("RESEARCH_RUNS_DIR") or os.path.join(os.getcwd(), "research_runs"))


def mod(name):
    if __package__:
        return importlib.import_module(f".{name}", package=__package__)
    return importlib.import_module(name)


def save(obj, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    json.dump(obj, open(path, "w", encoding="utf-8"), indent=2)
    return path


def cmd_check(a):
    report = {"python": sys.version.split()[0], "skill_dir": SKILL_DIR, "runs_dir": RUNS, "packages": {}, "network": {}}
    for p in ("yfinance", "pandas", "requests", "pypdf"):
        try:
            importlib.import_module(p)
            report["packages"][p] = "ok"
        except ImportError:
            report["packages"][p] = "MISSING (pip install -r requirements.txt)"
    if report["packages"]["requests"] == "ok":
        import requests
        for name, url in (("yahoo", "https://query1.finance.yahoo.com"), ("bse", "https://api.bseindia.com")):
            try:
                status = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"}).status_code
                report["network"][name] = "host reachable (root path returns 404)" if status == 404 else f"HTTP {status}"
            except Exception as e:
                report["network"][name] = f"UNREACHABLE ({type(e).__name__})"
    print(json.dumps(report, indent=2))


def cmd_scan(a):
    market_scan = mod("market_scan")
    uni = market_scan.load_universe(a.universe)
    out = {"date": str(date.today()), **market_scan.market_context(),
           "sector_strength_vs_nifty_20d_pct": market_scan.sector_strength(uni, a.days)}
    if a.sectors:
        uni = {k: v for k, v in uni.items() if k in a.sectors}
    out.update(market_scan.scan(uni, a.days, a.top))
    path = save(out, a.out or os.path.join(RUNS, f"scan_{date.today()}.json"))
    print(json.dumps({k: out[k] for k in ("india_vix", "nifty", "sector_strength_vs_nifty_20d_pct", "picks", "skipped")}, indent=1))
    print("full ranking ->", path)


def cmd_lookup(a):
    for code, name in mod("bse_report").lookup(a.name):
        print(code, name)


def cmd_fetch(a):
    bse_report, pdf_extract, technicals, fs_engine = (mod(n) for n in ("bse_report", "pdf_extract", "technicals", "fs_engine"))
    sym = a.symbol.upper()
    d = os.path.join(RUNS, re.sub(r"[^A-Za-z0-9_.-]", "_", sym))
    os.makedirs(d, exist_ok=True)
    rows = bse_report.reports(a.code)
    row = next((r for r in rows if str(r["year"]) == str(a.year)), rows[0]) if rows else None
    if not row:
        sys.exit("no annual reports listed for that scrip code")
    pdf = os.path.join(d, "annual_report.pdf")
    size = bse_report.download(row["url"], pdf)
    pages = pdf_extract.extract(pdf, os.path.join(d, "statements.txt"), a.consolidated)
    try:
        save(technicals.compute(sym), os.path.join(d, "technicals.json"))
    except Exception as e:
        print(f"technicals skipped: {e} (symbol must be the NSE ticker)")
    template = {
        "_meta": {"symbol": sym, "bse_code": a.code, "report_year": row["year"], "report_url": row["url"],
                  "basis": "consolidated" if a.consolidated else "standalone",
                  "unit": "FILL (e.g. INR lakh / crore)", "statement_pages": pages},
        "inputs": {k: 0.0 for k in fs_engine.DEFAULTS},
        "reported": {k: 0.0 for k in ("revenue_ops", "pbt", "total_tax", "pat", "cfo", "cfi", "cff",
                                      "total_assets", "total_equity")},
    }
    template["inputs"]["statutory_tax_rate_pct"] = 25.17
    save(template, os.path.join(d, "payload.json"))
    print(json.dumps({"report": row, "bytes": size, "statement_pages": pages, "folder": d}, indent=1))
    print("Next: read statements.txt, fill payload.json (inputs + reported), then run verify.")


def cmd_verify(a):
    fs_engine = mod("fs_engine")
    payload = json.load(open(a.payload, encoding="utf-8"))
    res = fs_engine.run_payload(payload)
    out = os.path.join(os.path.dirname(os.path.abspath(a.payload)), "verification.json")
    save(res, out)
    print("internal checks:", *[f"{c['check']}={c['status']}({c['diff']})" for c in res["internal_checks"]], sep="\n  ")
    print("reported vs engine:")
    for r in res["reported_vs_engine"]:
        print(f"  {r['metric']:<14} reported={r.get('reported')} engine={r.get('engine')} diff={r.get('diff')} {r['status']}")
    print("ratios:", json.dumps(res["ratios"]))
    print("full output ->", out)


def main():
    global RUNS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs-dir", help="output folder (default ./research_runs or $RESEARCH_RUNS_DIR)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("check")
    s.set_defaults(fn=cmd_check)
    s = sub.add_parser("scan")
    s.add_argument("--universe")
    s.add_argument("--sectors", nargs="*")
    s.add_argument("--days", type=int, default=20)
    s.add_argument("--top", type=int, default=3)
    s.add_argument("--out")
    s.set_defaults(fn=cmd_scan)
    s = sub.add_parser("lookup")
    s.add_argument("name")
    s.set_defaults(fn=cmd_lookup)
    s = sub.add_parser("fetch")
    s.add_argument("--symbol", required=True)
    s.add_argument("--code", required=True)
    s.add_argument("--year")
    s.add_argument("--consolidated", action="store_true")
    s.set_defaults(fn=cmd_fetch)
    s = sub.add_parser("verify")
    s.add_argument("payload")
    s.set_defaults(fn=cmd_verify)
    a = ap.parse_args()
    if a.runs_dir:
        RUNS = os.path.abspath(a.runs_dir)
    a.fn(a)


if __name__ == "__main__":
    main()
