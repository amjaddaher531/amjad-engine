"""Codes every fictional report in samples/ from its indication and impression. Findings are not coded."""
import json
from pathlib import Path

from reader import read


def run() -> list[tuple]:
    rows = []
    for path in sorted((Path(__file__).parent / "samples").rglob("*.json")):
        s = json.loads(path.read_text(encoding="utf-8"))
        out = read([s["clinical_indication"], "Impression: " + s["impression"]], descriptions=[s["exam"]])
        if out["status"] == "coded":
            got = " ".join(c["code"] for c in out["icd10"])
        else:
            got = "query" if "queries" in out else "unknown"
        rows.append((s["id"], s["expected"], got, "match" if got == s["expected"] else "DIFF", out.get("reason", "")))
    return rows


if __name__ == "__main__":
    results = run()
    for row in results:
        print(" | ".join(row))
    print(sum(r[3] == "match" for r in results), "of", len(results), "match")
