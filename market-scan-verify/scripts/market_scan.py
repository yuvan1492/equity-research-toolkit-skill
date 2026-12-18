"""Market context + volatility ranking over a universe of NSE symbols."""
import json
import logging
import math
import os

import yfinance as yf

if __package__:
    from . import technicals
else:
    import technicals

logging.getLogger("yfinance").setLevel(logging.CRITICAL)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_universe(path=None):
    path = path or os.path.join(ROOT, "data", "universe.json")
    return json.load(open(path, encoding="utf-8"))


def market_context():
    vix = yf.Ticker("^INDIAVIX").history(period="1mo")["Close"]
    nifty = yf.Ticker("^NSEI").history(period="1y")["Close"]
    return {
        "india_vix": {"last": round(float(vix.iloc[-1]), 2), "change_5d": round(float(vix.iloc[-1] - vix.iloc[-6]), 2)},
        "nifty": {"last": round(float(nifty.iloc[-1]), 2), "sma200": round(float(nifty.tail(200).mean()), 2),
                  "above_200dma": bool(nifty.iloc[-1] > nifty.tail(200).mean())},
    }


def sector_strength(universe, days=20):
    """Median 20d return per sector vs Nifty 50, from the universe constituents."""
    nifty = yf.Ticker("^NSEI").history(period="3mo")["Close"]
    base = float(nifty.iloc[-1] / nifty.iloc[-days - 1] - 1) * 100
    out = {}
    for sector, syms in universe.items():
        rets = []
        for s in syms:
            try:
                c = technicals.history(s, period="3mo")["Close"]
                rets.append(float(c.iloc[-1] / c.iloc[-days - 1] - 1) * 100)
            except Exception:
                pass
        if rets:
            rets.sort()
            out[sector] = round(rets[len(rets) // 2] - base, 2)
    return dict(sorted(out.items(), key=lambda kv: kv[1], reverse=True))


def scan(universe, days=20, top=3, min_value_cr=10.0, max_per_sector=2):
    rows, errors = [], []
    for sector, syms in universe.items():
        for s in syms:
            try:
                t = technicals.compute(s)
            except Exception as e:
                errors.append(f"{s}: {e}")
                continue
            t["sector"] = sector
            rows.append(t)
    liquid = sorted((r for r in rows if r["avg_traded_value_cr_20d"] >= min_value_cr),
                    key=lambda r: r["vol_20d_ann_pct"], reverse=True)
    picks, per = [], {}
    for r in liquid:
        if per.get(r["sector"], 0) >= max_per_sector:
            continue
        picks.append(r["symbol"])
        per[r["sector"]] = per.get(r["sector"], 0) + 1
        if len(picks) == top:
            break
    return {"ranked": [{k: r[k] for k in ("symbol", "sector", "last", "vol_20d_ann_pct", "vol_1y_ann_pct",
                                          "atr14_pct", "avg_traded_value_cr_20d", "trend")} for r in liquid],
            "picks": picks, "skipped": errors}
