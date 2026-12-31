# Amjad Engine
Rule-based multi-section medical coding engine. Draft tables: review before any real use.

The knowledge base is in `knowledge/` (multi-section JSON files + `sections.json` + `billing_rules.json`).

Run: `pip install -r requirements.txt` then `ENGINE_KEY=... uvicorn main:app`
Test: `pytest`
CPT codes are owned by the AMA; ICD-10-CM codes must be verified against the active DHA/payer edition.
