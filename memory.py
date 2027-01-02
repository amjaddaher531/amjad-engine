"""Learning memory: what the engine did not understand, and AI answers waiting for a coder.

Off unless AMJAD_MEMORY_DB points to a file. Keep that file private: never commit it.
An AI answer is only a suggestion until a coder approves it.
"""
import hashlib
import json
import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from phrases import fold

CPT = re.compile(r"^\d{4}[0-9A-Z]$")
ICD = re.compile(r"^[A-Z]\d[0-9A-Z](?:\.[0-9A-Z]{1,4})?$")


def enabled() -> bool:
    return bool(os.getenv("AMJAD_MEMORY_DB"))


def _connect():
    db = sqlite3.connect(os.environ["AMJAD_MEMORY_DB"], timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS misses (case_id TEXT PRIMARY KEY, organ TEXT, reason TEXT, "
               "times INTEGER, first_seen TEXT, last_seen TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS answers (case_id TEXT PRIMARY KEY, cpt TEXT, icd10 TEXT, "
               "status TEXT, reviewer TEXT, updated TEXT)")
    return db


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def case_id(texts, codes=(), descriptions=(), organ=None, encounter="initial") -> str:
    """Same input, same id. Only this hash of the report is stored, never the report."""
    parts = [[" ".join(fold(t).split()) for t in texts], sorted(codes),
             [" ".join(fold(d).split()) for d in descriptions], organ, encounter]
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


def redact(text: str) -> str:
    """Removes e-mails and numbers. It cannot recognise names."""
    text = re.sub(r"\S+@\S+", "[email]", text)
    return re.sub(r"\d+", "#", text)[:200]


def apply(result: dict, cid: str, organ: str | None) -> dict:
    if not enabled() or result["status"] != "unknown":
        return result
    with closing(_connect()) as db, db:
        row = db.execute("SELECT cpt, icd10, status, reviewer FROM answers WHERE case_id=?", (cid,)).fetchone()
        if row and row[2] == "approved":
            return {"status": "coded", "source": "coder_approved", "case_id": cid, "reviewer": row[3],
                    "cpt": [{"code": c} for c in json.loads(row[0])],
                    "icd10": [{"code": c} for c in json.loads(row[1])]}
        db.execute("INSERT INTO misses VALUES (?,?,?,1,?,?) ON CONFLICT(case_id) DO UPDATE SET "
                   "times=times+1, last_seen=excluded.last_seen",
                   (cid, organ, redact(result["reason"]), now(), now()))
    out = {**result, "case_id": cid}
    if row:
        out["suggestion"] = {"cpt": json.loads(row[0]), "icd10": json.loads(row[1]), "needs_coder_review": True}
    return out


def save_ai_answer(cid: str, cpt: list[str], icd10: list[str]) -> bool:
    """Stored as pending. Refuses bad code shapes, unknown cases and already approved cases."""
    if not icd10 or not all(CPT.match(c) for c in cpt) or not all(ICD.match(c) for c in icd10):
        return False
    with closing(_connect()) as db, db:
        if not db.execute("SELECT 1 FROM misses WHERE case_id=?", (cid,)).fetchone():
            return False
        row = db.execute("SELECT status FROM answers WHERE case_id=?", (cid,)).fetchone()
        if row and row[0] == "approved":
            return False
        db.execute("INSERT OR REPLACE INTO answers VALUES (?,?,?,'pending',NULL,?)",
                   (cid, json.dumps(cpt), json.dumps(icd10), now()))
    return True


def approve(cid: str, reviewer: str) -> bool:
    with closing(_connect()) as db, db:
        cur = db.execute("UPDATE answers SET status='approved', reviewer=?, updated=? WHERE case_id=?",
                         (reviewer, now(), cid))
        return cur.rowcount == 1


def report() -> list[dict]:
    with closing(_connect()) as db:
        rows = db.execute("SELECT m.case_id, m.organ, m.reason, m.times, a.cpt, a.icd10, a.status FROM misses m "
                          "LEFT JOIN answers a USING (case_id) ORDER BY m.times DESC").fetchall()
    keys = ("case_id", "organ", "reason", "times", "cpt", "icd10", "status")
    return [dict(zip(keys, r)) for r in rows]
