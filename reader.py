"""Reads short report sentences using a section knowledge file. A sentence it does not know means 'unknown'."""
import json
import re
from pathlib import Path
from engine import COUGHS, DATA, detect_section, evaluate_billing, get_section, unknown
from phrases import fold, fold_section, rewrite

UNSURE = r"(?:possible|possibly|probable|probably|suspected|suspicious for|likely|rule out|r/o|cannot exclude|suggestive of|\?)"
MODIFIER = (r"(?:(?:a|an|the|mild|moderate|severe|small|large|minimal|right|left|bilateral|basal|basilar|bibasilar|upper|middle|lower|"
            r"lobe|zone|sided) )*")
PLACE = r"(?: (?:in|of|at) the (?:right|left|both)(?: (?:upper|middle|lower))?(?: (?:lobe|lung|lungs|zone|base))?)?"
IGNORE = re.compile(r"^(?:patient|name|age|sex|gender|dob|mrn|file no|date) ?:")


LATERALITY = json.loads((Path(__file__).parent / "knowledge" / "shared" / "laterality.json").read_text(encoding="utf-8"))
SIDES = {
    "right": re.compile(fold(r"(?<!\w)(?:right|rt|اليمنى|اليمين|الأيمن)(?!\w)")),
    "left": re.compile(fold(r"(?<!\w)(?:left|lt|اليسرى|اليسار|الأيسر)(?!\w)")),
    "bilateral": re.compile(fold(r"(?<!\w)(?:bilateral|both|الجهتين|الطرفين)(?!\w)")),
}
SIDE_WORDS = re.compile(fold(r"(?<!\w)(?:right|left|rt|lt|bilateral|both|اليمنى|اليسرى|اليمين|اليسار|الأيمن|الأيسر) ?"))
# pairs that ICD-10-CM codes with one combination code or that exclude each other: a coder decides
NEEDS_CODER = [{"K80", "K81"}, {"N20", "N13"}, {"I10", "I50"}, {"M47", "M51"}]
CAUSES = [
    (re.compile(fold(r"^(?:history of )?(?:a )?(?:fall(?: down)?(?: on (?:an )?outstretched hand)?|fell down|foosh|سقوط|وقعة)$")), "W19.XXXA"),
    (re.compile(fold(r"^(?:history of )?(?:a )?twisting injury(?: (?:of|to) .+)?$|^التواء$")), "X50.1XXA"),
    (re.compile(fold(r"^(?:history of )?(?:trauma|injury|إصابة|رض)$")), None),
]
NEGATIVE_RESULTS = {fold(w) for w in ("fracture", "acute fracture", "dislocation", "calculus", "stone", "كسر")}
PAYERS = json.loads((Path(__file__).parent / "knowledge" / "shared" / "payer_rules.json").read_text(encoding="utf-8"))["payers"]


def check_payer(payer: str | None, cpt: str, icd: list[str]) -> str | None:
    """A flag, never a code change. Rules come only from the payer's own policy."""
    if not payer:
        return None
    allowed = PAYERS.get(payer, {}).get(cpt)
    if allowed is None:
        return "no_payer_rule"
    return None if any(c.startswith(tuple(allowed)) for c in icd) else "diagnosis_does_not_support_procedure"


QUERIES = [(re.compile(fold(p)), q) for p, q in json.loads(
    (Path(__file__).parent / "knowledge" / "shared" / "provider_queries.json").read_text(encoding="utf-8"))["queries"]]


def queries_for(sentence: str) -> list[str]:
    if re.match(r"^(?:no|without|denies) ", sentence):
        return []
    return [q for pattern, q in QUERIES if pattern.search(sentence)]


LIMBS = {"hand_wrist", "foot_ankle", "knee_pelvis", "elbow", "shoulder", "hip", "forearm", "humerus", "tib_fib", "femur"}


def sides_in(text: str) -> set:
    return {side for side, pattern in SIDES.items() if pattern.search(text)}


def alt(words):
    return "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))


def _build_section_context(sec: dict) -> dict:
    sec = fold_section(sec)
    terms = {t: name for name, f in sec["findings"].items() for t in f["terms"]}
    negatable = set(terms) | set(sec["synonyms"]) | set(sec["negatable"])
    views_map = {k.lower(): v for k, v in sec["views"].items()}
    proc_desc_map = {re.sub(r"[\s,]+", " ", k.lower()).strip(): v for k, v in sec.get("procedure_descriptions", {}).items()}
    exam_re = re.compile(
        rf"^(?:(?P<a>{alt(views_map)})[, ]*)?(?:{sec['exam']})[, ]*\(?(?P<b>{alt(views_map)})?\)?(?: view)?$"
    )
    finding_re = re.compile(
        rf"^(?P<pre>{UNSURE} )?{MODIFIER}(?P<term>{alt(terms)}){PLACE}(?P<post> (?:is )?(?:suspected|cannot be excluded))?$"
    )
    lead_in_re = re.compile(rf"^(?:{alt(sec['lead_ins'])})(?: of)?(?![\w]) ?:? ?")
    title_re = re.compile(
        rf"^((?:(?:{alt(views_map)})[, ]*)?(?:{sec['exam']})[, ]*\(?(?:{alt(views_map)})\)?)[, :-]+(?!view\b|and\b|&)(?=\S)"
    )
    heading_re = re.compile(r" (?=(?:impression|conclusion|findings|indication|clinical history) ?:)")
    return {
        "sec": sec,
        "terms": terms,
        "negatable": negatable,
        "views_map": views_map,
        "proc_desc_map": proc_desc_map,
        "exam_re": exam_re,
        "finding_re": finding_re,
        "lead_in_re": lead_in_re,
        "title_re": title_re,
        "heading_re": heading_re,
    }


def _match_procedure_description(desc: str, ctx: dict) -> int | None:
    norm = re.sub(r"[\s,]+", " ", desc.lower()).strip(" .")
    if not norm:
        return None
    if norm in ctx["proc_desc_map"]:
        return ctx["proc_desc_map"][norm]
    m = ctx["exam_re"].match(norm)
    if m:
        v = m.group("a") or m.group("b")
        return ctx["views_map"].get(v) if v else None
    # Fallback: known exam + view count, and nothing else (so "chest ultrasound 2 views" is refused)
    rest, found = norm, set()
    for token, views in sorted(ctx["views_map"].items(), key=lambda x: len(x[0]), reverse=True):
        pattern = rf"(?<!\w){re.escape(token)}(?!\w)"
        if re.search(pattern, rest):
            found.add(views)
            rest = re.sub(pattern, " ", rest)
    known = [a.lower() for a in ctx["sec"].get("aliases", [])]
    matched = bool(re.search(ctx["sec"]["exam"], norm)) or any(a in norm for a in known)
    rest = re.sub(ctx["sec"]["exam"], " ", rest)
    for alias in sorted(known, key=len, reverse=True):
        rest = re.sub(rf"(?<!\w){re.escape(alias)}(?!\w)", " ", rest)
    rest = re.sub(r"(?<!\w)(?:x-?ray|xr|radiograph|views?|left|right|lt|rt|of|the)(?!\w)|[^\w]", "", rest)
    return found.pop() if matched and len(found) == 1 and not rest else None


def read(texts, codes=(), descriptions=(), organ=None, encounter="initial", payer=None):
    if encounter not in ("initial", "subsequent"):
        return unknown("encounter must be initial or subsequent")
    texts = [fold(t) for t in texts]
    descriptions = [fold(d) for d in descriptions]
    target_organ = organ
    if target_organ is None:
        detected = detect_section(texts, descriptions)
        if detected is None:
            return unknown("conflicting or unrecognized sections")
        target_organ = detected

    sec = get_section(target_organ)
    if sec is None:
        return unknown(f"unknown section: {target_organ}")

    ctx = _build_section_context(sec)
    sec = ctx["sec"]
    terms = ctx["terms"]
    negatable = ctx["negatable"]
    views_map = ctx["views_map"]

    def sentences(text):
        for line in re.split(r"(?<!\d)\.|\.(?!\d)|[;\n؛]+", text):
            line = " ".join(line.split())
            line = ctx["title_re"].sub(lambda m: m.group(1) + "\n", line)
            for piece in ctx["heading_re"].sub("\n", line).split("\n"):
                piece = re.sub(r"^((?:impression|conclusion|findings) ?: ?)?\(?\d{1,2}\) *", r"\1", piece)
                if piece.isdigit():
                    continue
                yield piece, rewrite(piece)

    def symptom_list(part):
        part = ctx["lead_in_re"].sub("", part)
        part = re.sub(r"^history of (?=.* (?:for|x|since) ?\d+ ?(?:days?|weeks?|months?|d|w)$)", "", part)
        part = re.sub(r" (?:for|x|since) ?\d+ ?(?:days?|weeks?|months?|d|w)$", "", part)
        words = [w for w in re.split(fold(r" ?(?:,|،| and |&|\+) ?| و ?(?=(?:حمى|حرارة|سخونة|كحة|سعال|ضيق|ألم|وجع|صفير))"), part) if w]
        words = [w if w in sec["synonyms"] else SIDE_WORDS.sub("", w).strip() for w in words]
        return [sec["synonyms"][w] for w in words] if words and all(w in sec["synonyms"] for w in words) else None

    views, symptoms, denied, sure, unsure, normal = set(), [], set(), [], [], False
    partial = set()
    item_sides, exam_sides = {}, set()
    causes, flags, gestation = [], [], None
    open_queries, not_understood = [], None
    for desc in descriptions:
        exam_sides |= sides_in(desc)

    for desc in descriptions:
        matched_views = _match_procedure_description(desc, ctx)
        if matched_views is None and ctx["exam_re"].match(SIDE_WORDS.sub("", desc).strip()):
            matched_views = sec.get("default_views")
        if matched_views is None:
            res = unknown(f"procedure description not understood: {desc}")
            res["category"] = "unsupported_procedure"
            return res
        views.add(matched_views)

    for text in texts:
        for raw, part in sentences(text):
            side = sides_in(raw)
            if not part or IGNORE.match(part):
                continue
            m = ctx["exam_re"].match(part) or ctx["exam_re"].match(SIDE_WORDS.sub("", part).strip())
            if m:
                exam_sides |= side
                v = m.group("a") or m.group("b")
                if v:
                    views.add(views_map[v])
                elif sec.get("default_views"):
                    views.add(sec["default_views"])
                elif not views_map:  # exams without view counts (CT sinus, CT KUB)
                    views.add(1)
                continue
            body = re.sub(fold(r"^(?:impression|conclusion|findings?|الانطباع|النتيجة|النتائج|الخلاصة|الشكوى|الأعراض)\s*[:：]?\s*"), "", part)
            body = rewrite(body)
            cause = next((c for c in CAUSES if c[0].match(body)), None)
            if cause:
                causes += [cause[1]] if cause[1] else []
                continue
            if sec.get("organ") == "us_obstetric" and (m := re.match(r"^(?:(?:ga|gestational age) ?:? ?)?(\d{1,2}) weeks?(?: gestation| pregnant)?$", body)):
                gestation = int(m.group(1))
                continue
            study = " ".join(descriptions + texts)
            joint = None
            if sec.get("organ") == "knee_pelvis" and "knee" in study and "pelvi" not in study:
                joint = "knee"
            elif sec.get("organ") == "hip":
                joint = "hip"
            if joint:
                body = re.sub(r"^((?:mild|moderate|severe) )?osteoarthritis$", rf"\g<1>{joint} osteoarthritis", body)
            if (m := re.match(r"^(.+?) without (.+)$", body)) and m.group(1) in sec["normal"] and m.group(2) in negatable:
                denied.add(m.group(2))
                body = m.group(1)
            if body in sec["normal"]:
                normal = True
                continue
            if body in sec["partial_normal"]:
                partial.update(sec["partial_normal"][body])
                continue
            if m := re.match(r"^(?:(?:the )?patient )?(?:no|denies|without) (.+)$", body):
                words = [w for w in re.split(r" ?(?:,| or | and |&) ?(?:no )?", m.group(1)) if w]
                if words and all(w in negatable for w in words):
                    denied |= set(words)
                    continue
            if m := ctx["finding_re"].match(body):
                name = terms[m.group("term")]
                (unsure if m.group("pre") or m.group("post") else sure).append(name)
                item_sides.setdefault(name, set()).update(side)
                continue
            found = symptom_list(part) if body == part else None
            if found is None:
                asked = queries_for(body)
                if asked:
                    open_queries += asked
                else:
                    not_understood = not_understood or part
                continue
            if {"right", "left"} <= side and len(found) > 1:
                return unknown("two sides and several complaints in one sentence")
            symptoms += found
            for name in found:
                item_sides.setdefault(name, set()).update(side)

    if open_queries:
        res = unknown("needs provider query")
        res["queries"] = list(dict.fromkeys(open_queries))
        if not_understood:
            res["also_not_understood"] = not_understood
        return res
    if not_understood:
        return unknown(f"sentence not understood: {not_understood}")
    symptoms, sure = list(dict.fromkeys(symptoms)), list(dict.fromkeys(sure))
    if {sec["synonyms"].get(w) for w in denied} & set(symptoms) or {terms.get(w) for w in denied} & set(sure):
        return unknown("the text both reports and denies the same thing")
    if partial & set(sure):
        return unknown("the text both reports and denies the same thing")
    if not (normal or sure or unsure) and symptoms and denied & NEGATIVE_RESULTS:
        normal = True
        flags.append("coded_from_negative_result_review")
    if len(views) != 1:
        return unknown("number of views missing or conflicting")
    if not (normal or sure or unsure):
        return unknown("no impression")
    if normal and sure:
        return unknown("normal and abnormal together")
    if len({sec["findings"][n]["code"][:3] for n in sure}) != len(sure):
        return unknown("two findings in the same code category")
    categories = {sec["findings"][n]["code"][:3] for n in sure}
    if any(pair <= categories for pair in NEEDS_CODER):
        return unknown("these findings need a combination code: needs a coder")
    if sec.get("organ") == "chest" and len(COUGHS & set(symptoms)) > 1:
        return unknown("more than one type of cough")
    alone = [s for s in symptoms if sec["symptoms"][s].get("alone")]
    if alone and (len(symptoms) > 1 or sure or unsure):
        return unknown("screening mixed with symptoms or findings")
    v = views.pop()
    by_part = sec.get("cpt_by_part")
    if by_part:
        haystack = " ".join(descriptions or texts)
        parts = [p for p, cfg in by_part.items() if re.search(cfg["match"], haystack)]
        cpt = by_part[parts[0]]["views"].get(str(v)) if len(parts) == 1 else None
    else:
        cpt = sec["cpt_by_views"].get(str(v))
    if not cpt:
        return unknown("no procedure code for this body part and number of views")
    if len(codes) > 1 or any(c != cpt for c in codes):
        return unknown("procedure code does not match the number of views")
    items = [(n, sec["findings"][n]["code"]) for n in sure]
    integral = {s for n in sure for s in sec["findings"][n]["integral"]}
    items += [(s, sec["symptoms"][s]["code"]) for s in symptoms if s not in integral]
    # ICD-10-CM has one combination code for lumbar disc displacement with radiculopathy
    if "disc_herniation" in sure and "radiculopathy" in symptoms:
        if "lumbar" not in " ".join(descriptions or texts):
            return unknown("disc disorder with radiculopathy outside the lumbar region: needs a coder")
        items = [(n, "M51.16" if n == "disc_herniation" else c) for n, c in items]
    icd = []
    for name, code in items:
        table = LATERALITY.get(code)
        codes_for_item = [code]
        if table:
            own = item_sides.get(name, set())
            if own and exam_sides and "bilateral" not in exam_sides and not own <= exam_sides:
                return unknown("side in the text differs from the side of the exam")
            side = own or exam_sides
            if not side and name in sure:
                history = set().union(*(item_sides.get(s, set()) for s in symptoms))
                if history in ({"right"}, {"left"}):
                    side = set(history)
                    flags.append("side_taken_from_history_review")
            if "bilateral" in side or {"right", "left"} <= side:
                codes_for_item = [table["bilateral"]] if "bilateral" in table else [table["right"], table["left"]]
            elif side:
                codes_for_item = [table[side.pop() if len(side) > 1 else next(iter(side))]]
        for c in codes_for_item:
            if encounter == "subsequent" and c.startswith("S") and c.endswith("A"):
                c = c[:-1] + "D"
            icd.append({"code": c, "reason": name})
    if icd and causes:
        if any(i["code"].startswith("S") for i in icd):
            for c in dict.fromkeys(causes):
                icd.append({"code": c[:-1] + "D" if encounter == "subsequent" else c, "reason": "external cause"})
        else:
            flags.append("external_cause_not_coded_without_injury")
    if icd and gestation is not None:
        if not 8 <= gestation <= 42:
            return unknown("gestational age outside 8 to 42 weeks: needs a coder")
        icd.append({"code": f"Z3A.{gestation:02d}", "reason": "weeks of gestation"})
    elif sec.get("organ") == "us_obstetric":
        flags.append("add_weeks_of_gestation_code")
    if not icd:
        return unknown("nothing to code")
    billing = evaluate_billing(sec, v, normal and not unsure, unsure, sure[0] if sure else None)
    flag = check_payer(payer, cpt, [i["code"] for i in icd])
    billing["denial_flags"] += list(dict.fromkeys(flags)) + ([flag] if flag else [])
    if len(sure) > 1:
        billing["denial_flags"].append("multiple_findings_review")
    if sec.get("organ") in LIMBS and len(exam_sides) == 1 and exam_sides <= {"right", "left"}:
        billing["suggested_modifiers"] = ["RT" if "right" in exam_sides else "LT"]
    return {
        "status": "coded",
        "source": "engine",
        "organ": sec.get("organ", "chest"),
        "views": v,
        "findings": sure,
        "normal": normal and not unsure,
        "uncertain": unsure,
        "finding": sure[0] if sure else None,
        "cpt": [{"code": cpt, "reason": f"{sec.get('_meta', {}).get('label_en', sec.get('organ', 'exam'))}, {v} view(s)"}],
        "billing": billing,
        "icd10": icd,
    }


# Keep module-level defaults for backward compatibility
TERMS = {t: name for name, f in DATA["findings"].items() for t in f["terms"]}
NEGATABLE = set(TERMS) | set(DATA["synonyms"]) | set(DATA["negatable"])
EXAM = _build_section_context(DATA)["exam_re"]
