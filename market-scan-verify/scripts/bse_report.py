"""BSE helpers: scrip-code lookup, annual-report listing and PDF download."""
import re

import requests

H = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.bseindia.com/", "Origin": "https://www.bseindia.com"}
API = "https://api.bseindia.com/BseIndiaAPI/api"


def lookup(name):
    """Return [(scrip_code, name)] matching a company name or symbol (best effort)."""
    r = requests.get("https://api.bseindia.com/Msource/1D/getQouteSearch.aspx",
                     params={"Type": "EQ", "text": name, "flag": "site"}, headers=H, timeout=30)
    out = []
    for item in re.findall(r"<li.*?</li>", r.text, flags=re.S):
        name = re.search(r"<strong>(.*?)</strong>([^<]*)", item)
        meta = re.search(r"<span>([^<]*)</span>", item)
        if not (name and meta):
            continue
        parts = meta.group(1).replace("&nbsp;", " ").split()
        if parts and parts[-1].isdigit():
            out.append((parts[-1], f"{name.group(1)}{name.group(2)} ({parts[0]})".strip()))
    return out


def reports(code):
    r = requests.get(f"{API}/AnnualReport_New/w", params={"scripcode": code}, headers=H, timeout=30)
    r.raise_for_status()
    rows = r.json().get("Table", [])
    return [{"year": x["Year"], "url": x["PDFDownload"], "filed": x["Fld_AuthoriseDate"], "name": x["scrip_name"]}
            for x in rows]


def download(url, path):
    r = requests.get(url, headers=H, timeout=300)
    r.raise_for_status()
    open(path, "wb").write(r.content)
    return len(r.content)
