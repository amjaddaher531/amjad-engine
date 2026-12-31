# Amjad Engine
Rule-based chest X-ray coding. Draft tables: review before any real use.

The knowledge base is in `knowledge/`.

Run: `pip install -r requirements.txt` then `ENGINE_KEY=... uvicorn main:app`
Test: `pytest`
Render: build `pip install -r requirements.txt`, start `uvicorn main:app --host 0.0.0.0 --port $PORT`, set ENGINE_KEY.

Not handled yet: abnormal findings, modifiers, other exams.
CPT codes are owned by the AMA: a commercial product needs a licence.
