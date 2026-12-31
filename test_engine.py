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
