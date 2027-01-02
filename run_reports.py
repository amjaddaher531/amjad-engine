"""Runs the synthetic trial reports and prints every case that differs from the expected codes.

Expected codes are a draft: a certified coder has to confirm them.
"""
import csv
from pathlib import Path

from reader import read


def run() -> list[tuple]:
    rows = []
    with open(Path(__file__).parent / "trial_reports.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out = read([r["report"]], descriptions=[r["exam"]])
            got = " ".join(c["code"] for c in out.get("icd10", [])) if out["status"] == "coded" else "unknown"
            result = "match" if got == r["expected"] else "unknown" if got == "unknown" else "different"
            rows.append((r["section"], r["report"], r["expected"], got, result, out.get("reason", "")))
    return rows


if __name__ == "__main__":
    results = run()
    for row in results:
        if row[4] != "match":
            print(" | ".join(row))
    for kind in ("match", "unknown", "different"):
        print(kind, sum(r[4] == kind for r in results))
