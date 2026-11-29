"""Price/technical indicators for one NSE symbol via yfinance."""
import math
import warnings

import pandas as pd
import yfinance as yf

warnings.filterwarnings("ignore")


def _rsi(close, n=14):
    d = close.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def history(symbol, suffix=".NS", period="2y"):
    return yf.Ticker(symbol + suffix).history(period=period, auto_adjust=False)


def compute(symbol, suffix=".NS"):
    h = history(symbol, suffix)
    if len(h) < 220:
        raise ValueError(f"{symbol}: only {len(h)} daily bars")
    c, hi, lo, vol = h["Close"], h["High"], h["Low"], h["Volume"]
    last = float(c.iloc[-1])
    logret = (c / c.shift(1)).apply(lambda x: math.log(x) if x == x and x > 0 else float("nan"))
    tr = pd.concat([hi - lo, (hi - c.shift()).abs(), (lo - c.shift()).abs()], axis=1).max(axis=1)
    atr = float(tr.rolling(14).mean().iloc[-1])
    ema12, ema26 = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    sig = macd.ewm(span=9, adjust=False).mean()
    sma20, sma50, sma200 = (float(c.tail(n).mean()) for n in (20, 50, 200))
    bb_w = float(4 * c.tail(20).std() / sma20 * 100)
    y = c.tail(252)
    if last > sma50 > sma200:
        trend = "up"
    elif last < sma50 < sma200:
        trend = "down"
    else:
        trend = "mixed/sideways"
    r = lambda x, n=2: round(float(x), n)
    return {
        "symbol": symbol, "asof": str(h.index[-1].date()), "last": r(last),
        "sma20": r(sma20), "sma50": r(sma50), "sma200": r(sma200), "trend": trend,
        "rsi14": r(_rsi(c).iloc[-1]),
        "macd": r(macd.iloc[-1], 3), "macd_signal": r(sig.iloc[-1], 3),
        "macd_hist": r(macd.iloc[-1] - sig.iloc[-1], 3),
        "bollinger_width_pct": r(bb_w),
        "atr14": r(atr), "atr14_pct": r(atr / last * 100),
        "vol_20d_ann_pct": r(logret.tail(20).std() * math.sqrt(252) * 100),
        "vol_1y_ann_pct": r(logret.tail(252).std() * math.sqrt(252) * 100),
        "hi_52w": r(y.max()), "lo_52w": r(y.min()),
        "pos_in_52w_range_pct": r((last - y.min()) / (y.max() - y.min()) * 100),
        "volume_vs_20d_avg": r(vol.iloc[-1] / vol.tail(20).mean()),
        "support_20d": r(lo.tail(20).min()), "support_60d": r(lo.tail(60).min()),
        "resistance_20d": r(hi.tail(20).max()), "resistance_60d": r(hi.tail(60).max()),
        "avg_traded_value_cr_20d": r((c * vol).tail(20).mean() / 1e7, 1),
    }
