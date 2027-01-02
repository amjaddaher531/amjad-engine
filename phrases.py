"""Deterministic wording rules: many ways of writing one thing become one form. No guessing, no fuzzy matching."""
import json
import re
from pathlib import Path

RULES = json.loads((Path(__file__).parent / "knowledge" / "shared" / "phrases.json").read_text(encoding="utf-8"))


def fold(text: str) -> str:
    """Lower-case and unify Arabic spelling (hamza, ta marbuta, alef maqsura, diacritics)."""
    text = re.sub(r"[\u064B-\u0652\u0640]", "", text.lower())
    return text.translate(str.maketrans("أإآةى", "اااهي"))


def fold_section(sec: dict) -> dict:
    """Fold wording only. Codes, finding names and section ids stay exactly as written."""
    out = dict(sec)
    for key in ("normal", "negatable", "lead_ins", "aliases"):
        out[key] = [fold(x) for x in sec.get(key, [])]
    for key in ("synonyms", "views", "procedure_descriptions", "partial_normal"):
        out[key] = {fold(k): v for k, v in sec.get(key, {}).items()}
    out["findings"] = {n: {**f, "terms": [fold(t) for t in f["terms"]]} for n, f in sec["findings"].items()}
    out["exam"] = fold(sec["exam"])
    return out


_REWRITES = [(re.compile(fold(p)), fold(r)) for p, r in RULES["rewrites"]]


def rewrite(sentence: str) -> str:
    for pattern, replacement in _REWRITES:
        sentence = pattern.sub(replacement, sentence).strip(" ,")
    return sentence
