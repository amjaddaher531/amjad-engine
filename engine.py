"""Rule-based multi-section coding engine. Never guesses: anything unclear returns 'unknown'."""
import json
from pathlib import Path

from phrases import fold

KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"
COUGHS = {"cough", "acute_cough", "chronic_cough", "subacute_cough"}


def _load_sections() -> dict[str, dict]:
    """Every department folder in knowledge/ lists its own sections in its sections.json."""
    sections: dict[str, dict] = {}
    for registry_path in sorted(KNOWLEDGE_DIR.glob("*/sections.json")):
        department = registry_path.parent.name
        registry = json.loads(registry_path.read_text(encoding="utf-8"))
        for organ, meta in registry.get("sections", {}).items():
            if not meta.get("enabled", True):
                continue
            if organ in sections:
                raise ValueError(f"section {organ} is registered twice")
            data = json.loads((registry_path.parent / meta["file"]).read_text(encoding="utf-8"))
            data.setdefault("organ", organ)
            data["_meta"] = {**meta, "department": department}
            sections[organ] = data
    return sections


SECTIONS: dict[str, dict] = _load_sections()
DATA: dict = SECTIONS.get("chest") or next(iter(SECTIONS.values()))


def get_section(organ: str | None = None) -> dict | None:
    if organ is None:
        return DATA
    key = organ.strip().lower()
    if key in SECTIONS:
        return SECTIONS[key]
    for sec in SECTIONS.values():
        aliases = [a.lower() for a in sec.get("aliases", [])]
        if key == sec.get("organ", "").lower() or key in aliases:
            return sec
    return None


def list_sections() -> list[dict]:
    return [
        {
            "organ": organ,
            "department": sec.get("_meta", {}).get("department"),
            "modality": sec.get("_meta", {}).get("modality"),
            "label_en": sec.get("_meta", {}).get("label_en"),
            "label_ar": sec.get("_meta", {}).get("label_ar"),
        }
        for organ, sec in SECTIONS.items()
    ]


def detect_section(texts: list[str], descriptions: list[str] | tuple[str, ...] = ()) -> str | None:
    import re
    desc_hay = " ".join(fold(" ".join(descriptions or ())).replace(",", " ").split())
    text_hay = fold(" ".join(texts or ()))
    scored: list[tuple[int, str]] = []
    for organ, sec in SECTIONS.items():
        aliases = [fold(a) for a in sec.get("aliases", [])]
        exam_pat = fold(sec["exam"]) if sec.get("exam") else None
        best = 0
        for alias in aliases:
            if alias in desc_hay:
                best = max(best, 100 + len(alias))
            elif alias in text_hay:
                best = max(best, 10 + len(alias))
        if exam_pat:
            if re.search(exam_pat, desc_hay):
                best = max(best, 120)
            elif re.search(exam_pat, text_hay):
                best = max(best, 20)
        if best:
            scored.append((best, organ))
    if not scored:
        return "chest" if "chest" in SECTIONS else None
    scored.sort(reverse=True)
    top_score = scored[0][0]
    top_organs = [o for s, o in scored if s == top_score]
    return top_organs[0] if len(top_organs) == 1 else None



BILLING_RULES: dict = json.loads((KNOWLEDGE_DIR / "shared" / "billing_rules.json").read_text(encoding="utf-8")) if (KNOWLEDGE_DIR / "shared" / "billing_rules.json").exists() else {}


def evaluate_billing(sec: dict, views: int, normal: bool, uncertain: list[str], finding: str | None) -> dict:
    organ = sec.get("organ", "")
    modality = sec.get("_meta", {}).get("modality", "")
    prior_auth_advisory = (
        organ in BILLING_RULES.get("prior_auth_organs", [])
        or modality in BILLING_RULES.get("prior_auth_modalities", [])
    )
    denial_flags = []
    if uncertain:
        denial_flags.append("uncertain_impression_review")
    return {
        "billing_mode": "global_default",
        "suggested_modifiers": [],
        "prior_auth_advisory": prior_auth_advisory,
        "payer_plan_required": True,
        "denial_flags": denial_flags,
    }


def unknown(reason: str) -> dict:
    return {"status": "unknown", "reason": reason, "source": "engine"}


def code_chest(views: int, symptoms: list[str], impression: str) -> dict:
    sec = get_section("chest") or DATA
    if impression != "normal":
        return unknown("abnormal or unclear impression: needs a coder or AI")
    cpt = sec["cpt_by_views"].get(str(min(views, 4)))
    if not cpt:
        return unknown("invalid number of views")
    symptoms = list(dict.fromkeys(symptoms))
    if not symptoms:
        return unknown("no indication given")
    missing = [s for s in symptoms if s not in sec["symptoms"]]
    if missing:
        return unknown("not in the tables: " + ", ".join(missing))
    if len(COUGHS & set(symptoms)) > 1:
        return unknown("more than one type of cough")
    if len(symptoms) > 1 and any(sec["symptoms"][s].get("alone") for s in symptoms):
        return unknown("screening mixed with symptoms")
    return {
        "status": "coded",
        "source": "engine",
        "organ": sec.get("organ", "chest"),
        "cpt": [{"code": cpt, "reason": f"chest X-ray, {views} view(s)"}],
        "icd10": [{"code": sec["symptoms"][s]["code"], "reason": s} for s in symptoms],
    }
