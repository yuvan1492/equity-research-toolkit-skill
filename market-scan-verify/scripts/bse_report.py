"""BSE helpers: scrip-code lookup, annual-report listing and PDF download."""
import os
import re
import tempfile
from urllib.parse import urlparse

import requests

H = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.bseindia.com/", "Origin": "https://www.bseindia.com"}
API = "https://api.bseindia.com/BseIndiaAPI/api"
MAX_REPORT_BYTES = 100 * 1024 * 1024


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
    parsed = urlparse(url)
    if (parsed.scheme != "https" or parsed.hostname != "www.bseindia.com"
            or not parsed.path.startswith("/xml-data/corpfiling/AttachHis/")):
        raise ValueError("annual report URL is not an allowed BSE filing URL")

    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    temp_path = None
    written = 0
    try:
        with requests.get(url, headers=H, timeout=(15, 90), stream=True, allow_redirects=False) as response:
            if response.status_code != 200:
                raise ValueError(f"BSE report download returned HTTP {response.status_code}")
            length = response.headers.get("Content-Length")
            if length and int(length) > MAX_REPORT_BYTES:
                raise ValueError("annual report exceeds the 100 MiB download limit")
            with tempfile.NamedTemporaryFile(dir=parent, delete=False) as output:
                temp_path = output.name
                for chunk in response.iter_content(chunk_size=64 * 1024):
                    if not chunk:
                        continue
                    written += len(chunk)
                    if written > MAX_REPORT_BYTES:
                        raise ValueError("annual report exceeds the 100 MiB download limit")
                    output.write(chunk)
        with open(temp_path, "rb") as downloaded:
            if downloaded.read(5) != b"%PDF-":
                raise ValueError("BSE response is not a PDF file")
        os.replace(temp_path, path)
        return written
    finally:
        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)
