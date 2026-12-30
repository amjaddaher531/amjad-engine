"""Reads short report sentences using one organ file. A sentence it does not know means 'unknown'."""
import re
from engine import DATA, unknown

UNSURE = r"(?:possible|possibly|probable|probably|suspected|suspicious for|likely|rule out|r/o|cannot exclude|suggestive of|\?)"
MODIFIER = (r"(?:(?:a|an|the|mild|moderate|severe|small|large|minimal|right|left|bilateral|basal|basilar|bibasilar|upper|middle|lower|"
            r"lobe|lobar|zone|sided) )*")
PLACE = r"(?: (?:in|of|at) the (?:right|left|both)(?: (?:upper|middle|lower))?(?: (?:lobe|lung|lungs|zone|base))?)?"
NORMAL = (r"(?:normal(?: chest(?: x-?ray| radiograph)?)?|unremarkable(?: chest)?|clear lungs|lungs are clear|"
          r"no acute(?: cardiopulmonary| intrathoracic)? (?:abnormality|findings?|disease|process))")
IGNORE = re.compile(r"^(?:patient|name|age|sex|gender|dob|mrn|file no|date) ?:")
TERMS = {t: name for name, f in DATA["findings"].items() for t in f["terms"]}
NEGATABLE = set(TERMS) | set(DATA["synonyms"]) | {"consolidation", "fracture", "mass"}


def alt(words):
    return "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


EXAM = re.compile(rf"^(?:(?P<a>{alt(DATA['views'])})[, ]*)?{DATA['exam']}[, ]*\(?(?P<b>{alt(DATA['views'])})?\)?(?: view)?$")
FINDING = re.compile(rf"^(?P<pre>{UNSURE} )?{MODIFIER}(?P<term>{alt(TERMS)}){PLACE}(?P<post> (?:is )?(?:suspected|cannot be excluded))?$")


def symptom_list(part):
    part = re.sub(r"^(?:clinical )?(?:indication|symptoms|complaint|c/o) ?:? ?", "", part)
    part = re.sub(r" (?:for|x) ?\d+ ?(?:days?|weeks?|months?|d|w)$", "", part)
    words = [w for w in re.split(r" ?(?:,| and |&|\+) ?", part) if w]
    return [DATA["synonyms"][w] for w in words] if words and all(w in DATA["synonyms"] for w in words) else None


def read(texts, codes=(), descriptions=()):
    views, symptoms, denied, sure, unsure, normal = set(), [], set(), [], [], False
    for desc in descriptions:
        m = EXAM.match(desc.lower().strip(" ."))
        if not m:
            return unknown(f"procedure description not understood: {desc}")
    for text in texts:
        for part in re.split(r"[.;\n]+", text.lower()):
            part = " ".join(part.split())
            if not part or IGNORE.match(part):
                continue
            if m := EXAM.match(part):
                v = m.group("a") or m.group("b")
                if v:
                    views.add(DATA["views"][v])
                continue
            body = re.sub(r"^(?:impression|conclusion|findings?) ?: ?", "", part)
            if re.match(rf"^{NORMAL}$", body):
                normal = True
                continue
            if m := re.match(r"^(?:no|denies|without) (.+)$", body):
                words = [w for w in re.split(r" ?(?:,| or | and |&) ?(?:no )?", m.group(1)) if w]
                if words and all(w in NEGATABLE for w in words):
                    denied |= set(words)
                    continue
            if m := FINDING.match(body):
                name = TERMS[m.group("term")]
                (unsure if m.group("pre") or m.group("post") else sure).append(name)
                continue
            found = symptom_list(part) if body == part else None
            if found is None:
                return unknown(f"sentence not understood: {part}")
            symptoms += found
    symptoms, sure = list(dict.fromkeys(symptoms)), list(dict.fromkeys(sure))
    if {DATA["synonyms"].get(w) for w in denied} & set(symptoms) or {TERMS.get(w) for w in denied} & set(sure):
        return unknown("the text both reports and denies the same thing")
    if len(views) != 1:
        return unknown("number of views missing or conflicting")
    if not (normal or sure or unsure):
        return unknown("no impression")
    if len(sure) > 1 or (normal and sure):
        return unknown("more than one finding, or normal and abnormal together")
    if len({"cough", "acute_cough", "chronic_cough"} & set(symptoms)) > 1:
        return unknown("more than one type of cough")
    if "tb_screening" in symptoms and (len(symptoms) > 1 or sure or unsure):
        return unknown("screening mixed with symptoms or findings")
    v = views.pop()
    cpt = DATA["cpt_by_views"][str(v)]
    if len(codes) > 1 or any(c != cpt for c in codes):
        return unknown("procedure code does not match the number of views")
    icd, keep = [], symptoms
    if sure:
        f = DATA["findings"][sure[0]]
        icd.append({"code": f["code"], "reason": sure[0]})
        keep = [s for s in symptoms if s not in f["integral"]]
    icd += [{"code": DATA["symptoms"][s]["code"], "reason": s} for s in keep]
    if not icd:
        return unknown("nothing to code")
    return {"status": "coded", "source": "engine", "views": v, "normal": normal and not unsure,
            "uncertain": unsure, "finding": sure[0] if sure else None,
            "cpt": [{"code": cpt, "reason": f"chest X-ray, {v} view(s)"}], "icd10": icd}
