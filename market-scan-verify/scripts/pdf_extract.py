"""Locate and dump the primary financial statement pages of an annual-report PDF."""
from pypdf import PdfReader

def classify(low):
    """Classify by content (titles are often images); a page may hold several statements."""
    if "particulars" not in low and "note no" not in low:
        return []
    kinds = []
    if "total assets" in low and ("equity and liabilities" in low or "total equity" in low):
        kinds.append("balance_sheet")
    if "total income" in low and "total expenses" in low and "profit before" in low:
        kinds.append("profit_and_loss")
    if "net cash" in low and "activities" in low and ("operating" in low or "investing" in low or "financing" in low):
        kinds.append("cash_flow")
    return kinds


def extract(pdf_path, out_txt, consolidated=False):
    rd = PdfReader(pdf_path)
    found = {"balance_sheet": [], "profit_and_loss": [], "cash_flow": []}
    out = open(out_txt, "w", encoding="utf-8")
    out.write(f"source={pdf_path} pages={len(rd.pages)} mode={'consolidated' if consolidated else 'standalone'}\n")
    for i, page in enumerate(rd.pages):
        t = (page.extract_text() or "")
        low = t.lower()
        kinds = classify(low)
        if not kinds or ("consolidated" in low[:400]) != consolidated:
            continue
        for k in kinds:
            found[k].append(i + 1)
        out.write(f"\n===== {'+'.join(kinds)} | PDF page {i + 1} =====\n{t}\n")
    out.close()
    return found
