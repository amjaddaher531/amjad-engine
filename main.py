import os, secrets
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from engine import DATA, code_chest

app = FastAPI(title="Amjad Engine")


class ChestRequest(BaseModel):
    views: int = Field(ge=1, le=10)
    symptoms: list[str] = Field(max_length=10)
    impression: str  # "normal" or "abnormal"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/symptoms")
def symptoms():
    return DATA["symptoms"]


@app.post("/code/chest")
def chest(req: ChestRequest, x_api_key: str = Header("")):
    key = os.getenv("ENGINE_KEY", "")
    if not key or not secrets.compare_digest(x_api_key.encode(), key.encode()):
        raise HTTPException(401, "bad or missing key")
    return code_chest(req.views, req.symptoms, req.impression)
