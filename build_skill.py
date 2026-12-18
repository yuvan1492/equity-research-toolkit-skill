"""Package the skill folder as dist/market-scan-verify.zip (folder at the zip root)."""
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.join(HERE, "market-scan-verify")
OUT = os.path.join(HERE, "dist", "market-scan-verify.zip")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(SKILL):
        dirs[:] = [d for d in dirs if d not in {"__pycache__", "build", "dist", ".git", ".venv"}
                   and not d.endswith(".egg-info")]
        for f in files:
            if f.endswith(".pyc"):
                continue
            full = os.path.join(root, f)
            z.write(full, os.path.join("market-scan-verify", os.path.relpath(full, SKILL)))
print("built", OUT)
