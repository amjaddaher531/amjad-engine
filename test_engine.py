from engine import code_chest


def codes(r):
    return [c["code"] for c in r.get("cpt", []) + r.get("icd10", [])]


def test_known():
    assert codes(code_chest(2, ["cough", "fever"], "normal")) == ["71046", "R05.9", "R50.9"]
    assert codes(code_chest(1, ["chest_pain"], "normal")) == ["71045", "R07.9"]
    assert codes(code_chest(3, ["shortness_of_breath"], "normal")) == ["71047", "R06.02"]
    assert codes(code_chest(5, ["tb_screening"], "normal")) == ["71048", "Z11.1"]


def test_never_guesses():
    for args in [(2, ["cough"], "abnormal"), (2, [], "normal"), (2, ["headache"], "normal"),
                 (2, ["cough", "acute_cough"], "normal"), (2, ["tb_screening", "fever"], "normal")]:
        assert code_chest(*args)["status"] == "unknown"


def test_reader():
    from reader import read
    def icd(t, **k):
        r = read([t], **k)
        return [c["code"] for c in r["icd10"]] if r["status"] == "coded" else None
    assert icd("CXR PA view. SOB x 2 days. Impression: unremarkable.") == ["R06.02"]
    assert icd("Chest X-ray 2 views. Cough and fever. Impression: right lower lobe pneumonia.") == ["J18.9"]
    assert icd("Chest X-ray 2 views. Cough, chest pain. Impression: pneumonia.") == ["J18.9", "R07.9"]
    assert icd("CXR PA and lateral. Cough and fever. Impression: possible pneumonia.") == ["R05.9", "R50.9"]
    assert icd("Chest X-ray 2 views. Cough. No pleural effusion or pneumothorax. Lungs are clear.") == ["R05.9"]
    assert icd("CXR 1 view. Chest pain. Impression: small left pneumothorax.") == ["J93.9"]
    for t in ["Chest X-ray 2 views. No fever. Fever. Impression: normal.", "Chest X-ray. Cough. Impression: normal.",
              "Chest X-ray 2 views. Cough. Impression: pneumonia and effusion.", "Chest X-ray 2 views. Cough.",
              "Chest X-ray 2 views. Trauma. Impression: rib fracture.", "Chest X-ray 2 views. Cough. Impression: no evidence of normal."]:
        assert icd(t) is None, t
    assert icd("Chest X-ray 2 views. Cough. Impression: normal.", codes=["71045"]) is None


def test_knowledge_additions():
    from reader import read

    def icd(t):
        r = read([t])
        return [c["code"] for c in r["icd10"]] if r["status"] == "coded" else None

    for text, expected in [
        ("Chest X-ray, 1 view Solitary pulmonary nodule", ["R91.1"]),
        ("CXR PA. Patient complains of cough for 3 days. Impression: normal.", ["R05.9"]),
        ("Chest X-ray 2 views. Cough. Lungs are clear. Heart size is normal.", ["R05.9"]),
        ("Chest X-ray 2 views. Cough. Impression: no active lung disease.", ["R05.9"]),
        ("Chest X-ray 2 views. Pre-employment. Impression: normal.", ["Z02.1"]),
        ("Chest X-ray 2 views. Shortness of breath. Impression: pulmonary fibrosis.", ["J84.10"]),
        ("Chest X-ray 2 views. Cough. Impression: lobar pneumonia.", ["J18.1"]),
        ("Chest X-ray 2 views. Cough. Impression: right lower lobe pneumonia.", ["J18.9"]),
        ("Chest X-ray 2 views. History of fever for 2 days. Impression: normal.", ["R50.9"]),
        ("صورة صدر وضعيتين. سعال وحمى. الصورة طبيعية", ["R05.9", "R50.9"]),
    ]:
        assert icd(text) == expected, text
    for text in [
        "Chest X-ray 2 views. Cough. Heart size is normal.",
        "Chest X-ray 2 views. Cough. Heart size is normal. Impression: cardiomegaly.",
        "Chest X-ray 2 views. Pre-employment. Impression: pneumonia.",
        "Chest X-ray 2 views. History of tuberculosis. Impression: normal.",
        "Chest X-ray 2 views. History of chest pain. Impression: normal.",
        "Chest X-ray 2 views. Cough. Impression: normal except a rib fracture.",
    ]:
        assert icd(text) is None, text


def test_day1_multi_section_and_descriptions():
    from engine import list_sections
    from reader import read

    assert any(s["organ"] == "chest" for s in list_sections())

    r1 = read(["Cough. Impression: normal."], descriptions=["CXR 2V"])
    assert r1["status"] == "coded"
    assert r1["organ"] == "chest"
    assert r1["cpt"][0]["code"] == "71046"

    r2 = read(["Cough. Impression: normal."], descriptions=["أشعة صدر وضعيتين"], organ="chest")
    assert r2["status"] == "coded"
    assert r2["cpt"][0]["code"] == "71046"

    r3 = read(["Cough. Impression: normal."], organ="unknown_organ")
    assert r3["status"] == "unknown"


def test_day2_6_xray_sections():
    from reader import read

    r_hand = read(["Wrist pain. Impression: normal."], descriptions=["wrist x-ray 3 views"])
    assert r_hand["status"] == "coded"
    assert r_hand["organ"] == "hand_wrist"
    assert r_hand["cpt"][0]["code"] == "73110"
    assert [c["code"] for c in r_hand["icd10"]] == ["M25.539"]

    r_foot = read(["Ankle pain. Impression: ankle fracture."], descriptions=["ankle x-ray 3 views"])
    assert r_foot["status"] == "coded"
    assert r_foot["organ"] == "foot_ankle"
    assert [c["code"] for c in r_foot["icd10"]] == ["S82.899A"]

    r_knee = read(["Knee pain. Impression: knee osteoarthritis."], descriptions=["knee x-ray 3 views"])
    assert r_knee["status"] == "coded"
    assert r_knee["organ"] == "knee_pelvis"
    assert [c["code"] for c in r_knee["icd10"]] == ["M17.9"]

    r_spine = read(["Low back pain. Impression: normal."], descriptions=["أشعة فقرات قطنية وضعيتين"])
    assert r_spine["status"] == "coded"
    assert r_spine["organ"] == "spine"
    assert [c["code"] for c in r_spine["icd10"]] == ["M54.50"]

    r_abd = read(["Abdominal pain. Impression: bowel obstruction."], descriptions=["abdomen x-ray 2 views"])
    assert r_abd["status"] == "coded"
    assert r_abd["organ"] == "abdomen"
    assert [c["code"] for c in r_abd["icd10"]] == ["K56.609"]


def test_day7_10_ultrasound_sections():
    from reader import read

    r1 = read(["Abdominal pain. Impression: gallstones."], descriptions=["abdominal ultrasound complete"])
    assert r1["status"] == "coded" and r1["organ"] == "us_abdomen"
    assert [c["code"] for c in r1["icd10"]] == ["K80.20"]

    r2 = read(["Pelvic pain. Impression: normal."], descriptions=["pelvic ultrasound complete"])
    assert r2["status"] == "coded" and r2["organ"] == "us_pelvis"
    assert [c["code"] for c in r2["icd10"]] == ["R10.20"]

    r3 = read(["Neck swelling. Impression: thyroid nodule."], descriptions=["thyroid ultrasound"])
    assert r3["status"] == "coded" and r3["organ"] == "us_thyroid"
    assert [c["code"] for c in r3["icd10"]] == ["E04.1"]

    r4 = read(["Breast lump. Impression: breast cyst."], descriptions=["breast ultrasound complete"])
    assert r4["status"] == "coded" and r4["organ"] == "us_breast"
    assert [c["code"] for c in r4["icd10"]] == ["N60.09"]

    r5 = read(["Leg swelling. Impression: dvt."], descriptions=["venous doppler bilateral"])
    assert r5["status"] == "coded" and r5["organ"] == "us_doppler"
    assert [c["code"] for c in r5["icd10"]] == ["I82.409"]


def test_day11_15_ct_mri_sections():
    from reader import read

    r1 = read(["Headache. Impression: infarct."], descriptions=["mri brain without contrast"])
    assert r1["status"] == "coded" and r1["organ"] == "ct_mri_head"
    assert [c["code"] for c in r1["icd10"]] == ["I63.9"]

    r2 = read(["Chest pain. Impression: normal."], descriptions=["ct chest with contrast"])
    assert r2["status"] == "coded" and r2["organ"] == "ct_mri_chest"
    assert [c["code"] for c in r2["icd10"]] == ["R07.9"]

    r3 = read(["Abdominal pain. Impression: appendicitis."], descriptions=["mri abdomen"], organ="ct_mri_abdomen")
    assert r3["status"] == "coded" and r3["organ"] == "ct_mri_abdomen"
    assert [c["code"] for c in r3["icd10"]] == ["K37"]

    r4 = read(["Back pain. Impression: disc herniation."], descriptions=["mri lumbar"])
    assert r4["status"] == "coded" and r4["organ"] == "ct_mri_spine"
    assert [c["code"] for c in r4["icd10"]] == ["M51.26"]

    r5 = read(["Knee pain. Impression: meniscal tear."], descriptions=["mri knee"])
    assert r5["status"] == "coded" and r5["organ"] == "ct_mri_joints"
    assert [c["code"] for c in r5["icd10"]] == ["S83.209A"]


def test_day16_17_mammo_dexa_sections():
    from reader import read

    r_mammo_scr = read(["Screening. Impression: normal."], descriptions=["screening mammogram"])
    assert r_mammo_scr["status"] == "coded" and r_mammo_scr["organ"] == "mammogram"
    assert r_mammo_scr["cpt"][0]["code"] == "77067"
    assert [c["code"] for c in r_mammo_scr["icd10"]] == ["Z12.31"]

    r_mammo_dx = read(["Breast lump. Impression: breast mass."], descriptions=["screening mammogram"], organ="mammogram")
    assert r_mammo_dx["status"] == "coded" and [c["code"] for c in r_mammo_dx["icd10"]] == ["N63.0"]

    r_dexa = read(["Bone pain. Impression: osteopenia."], descriptions=["dexa scan"])
    assert r_dexa["status"] == "coded" and r_dexa["organ"] == "dexa"
    assert r_dexa["cpt"][0]["code"] == "77080"
    assert [c["code"] for c in r_dexa["icd10"]] == ["M85.80"]


def test_day18_21_cardiology_sections():
    from reader import read

    r_ecg = read(["Palpitations. Impression: atrial fibrillation."], descriptions=["ecg"])
    assert r_ecg["status"] == "coded" and r_ecg["organ"] == "cardiology"
    assert r_ecg["cpt"][0]["code"] == "93000"
    assert [c["code"] for c in r_ecg["icd10"]] == ["I48.91"]

    r_echo = read(["Shortness of breath. Impression: normal echo."], descriptions=["echo"])
    assert r_echo["status"] == "coded" and r_echo["cpt"][0]["code"] == "93306"

    r_stress = read(["Chest pain. Impression: ischemia."], descriptions=["stress test"])
    assert r_stress["status"] == "coded" and r_stress["cpt"][0]["code"] == "93015"

    r_holter = read(["Palpitations. Impression: normal sinus rhythm."], descriptions=["holter"])
    assert r_holter["status"] == "coded" and r_holter["cpt"][0]["code"] == "93224"


def test_day22_26_clinic_general():
    from reader import read

    r_visit = read(["Sore throat. Impression: upper respiratory infection."], descriptions=["cbc lab"], organ="clinic_general")
    assert r_visit["status"] == "coded" and r_visit["organ"] == "clinic_general"
    assert [c["code"] for c in r_visit["icd10"]] == ["J06.9"]

    r_lab = read(["Fatigue. Impression: normal."], descriptions=["cbc lab"])
    assert r_lab["status"] == "coded" and r_lab["cpt"][0]["code"] == "85025"

    r_inj = read(["Fever. Impression: stable."], descriptions=["im injection"])
    assert r_inj["status"] == "coded" and r_inj["cpt"][0]["code"] == "96372"


def test_day27_28_billing_rules():
    from reader import read

    r_ct = read(["Headache. Impression: infarct."], descriptions=["mri brain without contrast"])
    assert r_ct["billing"]["prior_auth_advisory"] is True
    assert r_ct["billing"]["suggested_modifiers"] == []

    r_cxr = read(["Cough. Impression: normal."], descriptions=["CXR 2V"])
    assert r_cxr["billing"]["prior_auth_advisory"] is False
    assert r_cxr["billing"]["suggested_modifiers"] == []


def test_day29_30_full_audit():
    import json
    from pathlib import Path
    from engine import SECTIONS, list_sections
    from reader import read

    registries = sorted((Path(__file__).parent / "knowledge").glob("*/sections.json"))
    enabled = [k for p in registries for k, v in json.loads(p.read_text(encoding="utf-8"))["sections"].items()
               if v.get("enabled", True)]
    assert len(enabled) >= 18

    loaded = {s["organ"] for s in list_sections()}
    assert set(enabled).issubset(loaded)

    required_keys = {"organ", "cpt_by_views", "symptoms", "findings", "views", "aliases", "procedure_descriptions"}
    for organ in enabled:
        sec = SECTIONS[organ]
        missing = required_keys - set(sec.keys())
        assert not missing, f"{organ} missing keys: {missing}"
        assert sec["cpt_by_views"] and sec["symptoms"]
        # obstetric findings need trimester-specific O codes: left to a coder
        assert sec["findings"] or organ == "us_obstetric"

    # Negative / unknown safety checks across sections
    assert read(["Unknown complaint. Impression: normal."], organ="clinic_general")["status"] == "unknown"
    assert read(["Cough. Impression: normal."], organ="nonexistent_section")["status"] == "unknown"


def test_day30_review_fixes_and_anti_guessing():
    from reader import read

    # Exam regex with non-parenthesized patterns
    r_knee = read(["Knee pain. Impression: normal."], descriptions=["knee x-ray 2 views"])
    assert r_knee["status"] == "coded" and r_knee["cpt"][0]["code"] == "73560"

    # Anti-guessing: vague visit/lab/EF should return unknown
    assert read(["Impression: normal."], descriptions=["office visit"])["status"] == "unknown"
    assert read(["Impression: normal."], descriptions=["labs"])["status"] == "unknown"
    assert read(["Dyspnea. Impression: reduced ejection fraction."], descriptions=["echo"])["status"] == "unknown"

    # Updated ICD-10 / CPT checks
    r_rad = read(["Wrist pain. Impression: distal radius fracture."], descriptions=["wrist x-ray 3 views"])
    assert [c["code"] for c in r_rad["icd10"]] == ["S52.509A"]


def test_day31_clinical_coding_validation():
    import json
    from pathlib import Path
    from reader import read

    kdir = Path(__file__).parent / "knowledge"
    assert (kdir / "shared" / "coding_metadata.json").exists()
    assert (kdir / "review" / "coder_validation_guide.csv").exists()

    # Unsupported procedure returns unknown with explicit category (never guesses)
    r_unsup = read(["Impression: normal."], descriptions=["ct abdomen with contrast"], organ="ct_mri_abdomen")
    assert r_unsup["status"] == "unknown"
    assert r_unsup.get("category") == "unsupported_procedure"

    # Knee X-ray views check
    for views_txt, expected_cpt in [("1 view", "73560"), ("2 views", "73560"), ("3 views", "73562"), ("4 views", "73564")]:
        r = read(["Knee pain. Impression: normal."], descriptions=[f"knee x-ray {views_txt}"], organ="knee_pelvis")
        assert r["status"] == "coded" and r["cpt"][0]["code"] == expected_cpt

    # Billing payer_plan_required flag present
    r_cxr = read(["Cough. Impression: normal."], descriptions=["CXR 2V"])
    assert r_cxr["billing"]["payer_plan_required"] is True


def test_non_section_files_excluded():
    from engine import list_sections
    from reader import read

    organs = {s["organ"] for s in list_sections()}
    assert "billing_rules" not in organs
    assert "coding_metadata" not in organs

    assert read(["Impression: normal."], organ="billing_rules")["status"] == "unknown"
    assert read(["Impression: normal."], organ="coding_metadata")["status"] == "unknown"


def test_day32_flexible_arabic_headings():
    from reader import read

    r = read(
        ["Knee pain. الانطباع: خشونة ركبة."],
        descriptions=["knee x-ray 3 views"],
        organ="knee_pelvis",
    )
    assert r["status"] == "coded"
    assert r["cpt"][0]["code"] == "73562"
    assert [c["code"] for c in r["icd10"]] == ["M17.9"]


def test_day33_arabic_knee_variants():
    from reader import read

    for txt in [
        "Knee x-ray 3 views. Knee pain. الانطباع: خشونة ركبة.",
        "Knee x-ray 3 views. ألم الركبة. النتيجة: خشونة الركبة.",
    ]:
        r = read([txt], descriptions=["knee x-ray 3 views"], organ="knee_pelvis")
        assert r["status"] == "coded", txt
        assert r["cpt"][0]["code"] == "73562"
        assert [c["code"] for c in r["icd10"]] == ["M17.9"]


def test_wording_variants_and_safety():
    from reader import read

    def codes(text, **k):
        r = read([text], **k)
        return [c["code"] for c in r["icd10"]] if r["status"] == "coded" else None

    base = "Chest X-ray 2 views. "
    for text, expected in [
        ("c/o cough and fever x 3/7. Impression: normal.", ["R05.9", "R50.9"]),
        ("Cough. Lungs are clear without consolidation.", ["R05.9"]),
        ("Cough. Both lung fields are clear. No active lung lesion is seen.", ["R05.9"]),
        ("Cough. Impression: features consistent with pneumonia.", ["R05.9"]),
        ("Cough. Impression: there is a small left pleural effusion noted.", ["J90", "R05.9"]),
        ("عنده كحة من يومين. الانطباع: التهاب رئوي", ["J18.9"]),
        ("سعال وسخونة. الانطباع: احتمال التهاب رئوي", ["R05.9", "R50.9"]),
    ]:
        assert codes(base + text) == expected, text
    for text in ["Cough. Impression: no evidence of pneumonia.", "Cough. Impression: pneumonia resolved."]:
        assert codes(base + text) is None, text
    for d in ["chest ultrasound 2 views", "ct chest 2 views", "CXR 2 views and left ribs"]:
        assert codes("Cough. Impression: normal.", descriptions=[d]) is None, d
    for d, s, cpt in [("wrist x-ray 2 views", "Wrist pain", "73100"), ("ankle x-ray 3 views", "Ankle pain", "73610"),
                      ("lumbar spine 3 views", "Low back pain", "72100"), ("pelvis x-ray 2 views", "Pelvic pain", "72170")]:
        r = read([s + ". Impression: normal."], descriptions=[d])
        assert r["status"] == "coded" and r["cpt"][0]["code"] == cpt, (d, r)


def test_arabic_knee_osteoarthritis_wording():
    from reader import read

    for term in ["التهاب مفصل الركبة التنكسي", "التهاب المفصل التنكسي في الركبة", "تنكس مفصل الركبة"]:
        r = read(["ألم الركبة. الانطباع: " + term], descriptions=["knee x-ray 3 views"])
        assert r["status"] == "coded", term
        assert [c["code"] for c in r["icd10"]] == ["M17.9"]


def test_common_indications_wording():
    from reader import read

    for desc, text, expected in [
        ("knee x-ray 3 views", "Pain in the right knee. Impression: normal.", "M25.561"),
        ("knee x-ray 3 views", "وجع الركبة اليمنى. الانطباع: طبيعي", "M25.561"),
        ("lumbar spine 3 views", "Referred for LBP. Impression: normal.", "M54.50"),
        ("abdominal ultrasound complete", "RUQ pain. Impression: gallstones.", "K80.20"),
        ("abdominal ultrasound complete", "RUQ pain. Impression: normal.", "R10.11"),
        ("pelvic ultrasound complete", "Heavy menstrual bleeding. Impression: normal.", "N92.0"),
        ("mri brain without contrast", "Vertigo. Impression: normal.", "R42"),
    ]:
        r = read([text], descriptions=[desc])
        assert r["status"] == "coded", (text, r)
        assert [c["code"] for c in r["icd10"]] == [expected], (text, r)


def test_new_sections():
    from reader import read

    for desc, text, cpt, icd in [
        ("shoulder x-ray 2 views", "Shoulder pain. Impression: normal.", "73030", "M25.519"),
        ("elbow x-ray 3 views", "Elbow pain. Impression: radial head fracture.", "73080", "S52.123A"),
        ("hip x-ray 2 views", "Hip pain. Impression: hip osteoarthritis.", "73502", "M16.9"),
        ("ct sinus", "Nasal congestion. Impression: chronic sinusitis.", "70486", "J32.9"),
        ("ct kub", "Flank pain. Impression: ureteric stone.", "74176", "N20.1"),
        ("أشعة كتف وضعيتين", "ألم الكتف. الانطباع: طبيعي", "73030", "M25.519"),
    ]:
        r = read([text], descriptions=[desc])
        assert r["status"] == "coded", (desc, r)
        assert r["cpt"][0]["code"] == cpt, (desc, r)
        assert [c["code"] for c in r["icd10"]] == [icd], (desc, r)

    for desc in ["elbow x-ray 1 view", "bilateral hip x-ray 2 views", "ct sinus with contrast", "ct kub with contrast"]:
        assert read(["Impression: normal."], descriptions=[desc])["status"] == "unknown", desc


def test_sample_report_wording():
    from reader import read

    for desc, text, icd in [
        ("knee x-ray 2 views", "Knee pain. No obvious fracture. Impression: normal.", ["M25.569"]),
        ("elbow x-ray 2 views", "Elbow pain. No obvious fracture or dislocation. Conclusion: normal.", ["M25.529"]),
        ("ct kub", "Flank pain. Impression: 5 mm distal ureteric calculus.", ["N20.1"]),
    ]:
        r = read([text], descriptions=[desc])
        assert r["status"] == "coded", (text, r)
        assert [c["code"] for c in r["icd10"]] == icd, (text, r)


def test_educational_findings():
    from reader import read

    for desc, symptom, finding, code in [
        ("cxr 2v", "Shortness of breath", "congestive heart failure", "I50.9"),
        ("abdominal ultrasound complete", "Abdominal pain", "cholecystitis", "K81.9"),
        ("mri knee", "Knee pain", "acl tear", "S83.519A"),
        ("wrist x-ray 3 views", "Wrist pain", "scaphoid fracture", "S62.009A"),
    ]:
        r = read([f"{symptom}. Impression: {finding}."], descriptions=[desc])
        assert r["status"] == "coded", (finding, r)
        assert [c["code"] for c in r["icd10"]] == [code], (finding, r)


def test_ct_exam_name_inside_text():
    from reader import read

    r = read(["CT sinus. Headache. Impression: chronic sinusitis."])
    assert r["status"] == "coded" and r["cpt"][0]["code"] == "70486", r
    assert read(["CT sinus with contrast. Headache. Impression: chronic sinusitis."])["status"] == "unknown"


def test_review_fixes_and_development():
    from reader import read

    def run(text, desc, **k):
        r = read([text], descriptions=[desc], **k)
        return [c["code"] for c in r["icd10"]] if r["status"] == "coded" else None

    for text, desc, expected in [
        ("Right knee pain. Impression: normal.", "mri knee", ["M25.561"]),
        ("Shoulder pain. Impression: normal.", "mri shoulder", ["M25.519"]),
        ("Back pain. Impression: normal.", "lumbar spine 2 views", ["M54.9"]),
        ("Low back pain. Impression: lumbar spondylosis.", "lumbar spine 2 views", ["M47.816"]),
        ("Cervical spine x-ray 3 views. Neck pain. Impression: normal.", "cervical spine 3 views", ["M54.2"]),
        ("Thoracic spine x-ray 2 views. Back pain. Impression: normal.", "thoracic spine x-ray 2 views", ["M54.9"]),
        ("Breast pain. Impression: normal.", "breast ultrasound complete", ["N64.4"]),
        ("Bilateral knee pain. Impression: normal.", "knee x-ray 2 views", ["M25.561", "M25.562"]),
        ("Left forearm pain. Impression: normal.", "forearm x-ray 2 views", ["M79.632"]),
        ("Right thigh pain. Impression: femur fracture.", "femur x-ray 2 views", ["S72.91XA"]),
        ("Thigh pain. Impression: right femur fracture.", "femur x-ray 2 views", ["S72.91XA"]),
    ]:
        assert run(text, desc) == expected, (text, run(text, desc))
    assert run("Wrist pain. Impression: scaphoid fracture.", "wrist x-ray 3 views", encounter="subsequent") == ["S62.009D"]
    # two findings are coded together; the same code category twice is refused
    assert run("Cough. Impression: pneumonia. Cardiomegaly.", "chest x-ray 2 views") is not None
    assert run("Headache. Impression: acute sinusitis. Deviated nasal septum.", "ct sinus") is not None
    # conflicting sides are refused
    assert run("Left knee pain. Impression: normal.", "right knee x-ray 2 views") is None
    r = read(["Wrist pain. Impression: normal."], descriptions=["right wrist x-ray 2 views"])
    assert r["billing"]["suggested_modifiers"] == ["RT"] and r["icd10"][0]["code"] == "M25.531", r


def test_combination_findings_go_to_a_coder():
    from reader import read
    r = read(["Flank pain. Impression: renal stone. Hydronephrosis."], descriptions=["ct kub"])
    assert r["status"] == "unknown", r


def test_sciatica_side():
    from reader import read
    for text, expected in [("Sciatica. Impression: normal.", "M54.30"), ("Left sciatica. Impression: normal.", "M54.32")]:
        r = read([text], descriptions=[next(iter(__import__("engine").SECTIONS["ct_mri_spine"]["procedure_descriptions"]))])
        assert r["status"] == "coded" and [c["code"] for c in r["icd10"]] == [expected], (text, r)


def test_ileus_is_not_obstruction():
    from reader import read
    r = read(["Abdominal pain. Impression: ileus."], descriptions=["abdomen x-ray 2 views"])
    assert r["status"] == "coded" and [c["code"] for c in r["icd10"]] == ["K56.7"], r


def test_new_exams_causes_and_payer_rules():
    import reader
    from run_reports import run
    new = {"xray_ribs", "xray_nasal", "xray_skull", "xray_sacrum", "us_renal", "us_scrotum",
           "us_obstetric", "us_soft_tissue", "cta"}
    bad = [row for row in run() if row[0] in new and row[4] != "match"]
    assert not bad, bad
    assert reader.check_payer("none", "71046", ["R05.9"]) == "no_payer_rule"
    reader.PAYERS["T"] = {"71046": ["J"]}
    try:
        assert reader.check_payer("T", "71046", ["R05.9"]) == "diagnosis_does_not_support_procedure"
        assert reader.check_payer("T", "71046", ["J18.9"]) is None
    finally:
        del reader.PAYERS["T"]
    r = reader.read(["Chest X-ray 2 views. Cough."])
    assert r["status"] == "unknown", r


def test_spine_titles_queries_and_disc_radiculopathy():
    from reader import read
    r = read(["Lower back pain. Impression: normal."], descriptions=["MRI, lumbar spine, without contrast material"])
    assert [c["code"] for c in r["cpt"]] == ["72148"], r
    r = read(["Lower back pain. Impression: normal."], descriptions=["mri lumbar spine with contrast"])
    assert [c["code"] for c in r["cpt"]] == ["72149"], r
    r = read(["Lumbar radiculopathy. Impression: disc herniation."], descriptions=["mri lumbar"])
    assert [c["code"] for c in r["icd10"]] == ["M51.16"], r
    r = read(["Impression: (1) degenerative disc changes. (2) disc protrusion."], descriptions=["mri lumbar"])
    assert r["status"] == "unknown" and len(r["queries"]) == 2, r
