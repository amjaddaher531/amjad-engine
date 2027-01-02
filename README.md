# Amjad Engine
Rule-based multi-section medical coding engine. Draft tables: review before any real use.

The knowledge base is in `knowledge/` (multi-section JSON files + `sections.json` + `billing_rules.json`).

Run: `pip install -r requirements.txt` then `ENGINE_KEY=... uvicorn main:app`
Test: `pytest`
CPT codes are owned by the AMA; ICD-10-CM codes must be verified against the active DHA/payer edition.

## Learning memory (optional)
Set `AMJAD_MEMORY_DB=/persistent/path/memory.db` and `REVIEWER_KEY` (different from `ENGINE_KEY`).
- `POST /read`: an unknown case is recorded and returns `case_id`.
- `POST /memory/answer`: stores an AI answer as pending. It comes back only as a `suggestion`.
- `POST /memory/approve`: a coder approves it; the identical input then returns `coded`.
- `GET /memory`: the list of misses, most frequent first.

The report is not stored. The failing sentence is, with numbers and e-mails removed; names are not detected.
Keep the database private and never commit it.

Trial reports: `python run_reports.py`

## Added for coder review (drafts)
- Ribs, nasal bones, skull, sacrum/coccyx, renal, scrotal, obstetric, limb soft tissue ultrasound, CT angiography.
- Flags `coded_from_negative_result_review` and `side_taken_from_history_review` need a coder's eye.
- Payer rules: fill `knowledge/payer_rules.json`, then send `payer` to `/read`. It only flags, never changes codes.

## Fictional sample reports
`samples/radiology/<modality>/*.json`, run with `python run_samples.py`. Expected codes are drafts for coder review.
`knowledge/shared/provider_queries.json`: wording that returns a question for the provider instead of a code.
