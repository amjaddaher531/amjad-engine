"""Rule-based chest X-ray coding. Never guesses: anything unclear returns 'unknown'."""
import json
from pathlib import Path

DATA = json.loads((Path(__file__).parent / "knowledge" / "chest.json").read_text(encoding="utf-8"))
COUGHS = {"cough", "acute_cough", "chronic_cough", "subacute_cough"}


def unknown(reason: str) -> dict:
    return {"status": "unknown", "reason": reason, "source": "engine"}


def code_chest(views: int, symptoms: list[str], impression: str) -> dict:
    if impression != "normal":
        return unknown("abnormal or unclear impression: needs a coder or AI")
    cpt = DATA["cpt_by_views"].get(str(min(views, 4)))
    if not cpt:
        return unknown("invalid number of views")
    symptoms = list(dict.fromkeys(symptoms))
    if not symptoms:
        return unknown("no indication given")
    missing = [s for s in symptoms if s not in DATA["symptoms"]]
    if missing:
        return unknown("not in the tables: " + ", ".join(missing))
    if len(COUGHS & set(symptoms)) > 1:
        return unknown("more than one type of cough")
    if len(symptoms) > 1 and any(DATA["symptoms"][s].get("alone") for s in symptoms):
        return unknown("screening mixed with symptoms")
    return {
        "status": "coded",
        "source": "engine",
        "cpt": [{"code": cpt, "reason": f"chest X-ray, {views} view(s)"}],
        "icd10": [{"code": DATA["symptoms"][s]["code"], "reason": s} for s in symptoms],
    }
