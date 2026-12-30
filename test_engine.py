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
