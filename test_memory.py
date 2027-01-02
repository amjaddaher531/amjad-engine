from fastapi.testclient import TestClient

import main

BODY = {"texts": ["Zzz finding 12345. Impression: normal."], "procedure_descriptions": ["chest x-ray 2 views"]}


def test_memory_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("AMJAD_MEMORY_DB", str(tmp_path / "m.db"))
    monkeypatch.setenv("ENGINE_KEY", "engine")
    monkeypatch.setenv("REVIEWER_KEY", "coder")
    client = TestClient(main.app)
    ai, coder = {"x-api-key": "engine"}, {"x-reviewer-key": "coder"}
    read = lambda: client.post("/read", json=BODY, headers=ai).json()

    first = read()
    assert first["status"] == "unknown" and "suggestion" not in first
    assert client.post("/memory/answer", json={"case_id": first["case_id"], "icd10": ["R05.9"]}, headers=ai).status_code == 200
    second = read()
    assert second["status"] == "unknown" and second["suggestion"]["needs_coder_review"]
    approval = {"case_id": first["case_id"], "reviewer": "QA coder"}
    assert client.post("/memory/approve", json=approval, headers={"x-reviewer-key": "engine"}).status_code == 401
    assert client.post("/memory/approve", json=approval, headers=coder).status_code == 200
    third = read()
    assert third["status"] == "coded" and third["source"] == "coder_approved"
    row = client.get("/memory", headers=coder).json()[0]
    assert "12345" not in row["reason"] and row["times"] == 2


def test_memory_off_by_default(monkeypatch):
    monkeypatch.delenv("AMJAD_MEMORY_DB", raising=False)
    monkeypatch.setenv("ENGINE_KEY", "engine")
    r = TestClient(main.app).post("/read", json=BODY, headers={"x-api-key": "engine"}).json()
    assert r["status"] == "unknown" and "case_id" not in r
