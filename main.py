import os, secrets
from typing import Annotated, Literal
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
from engine import DATA, code_chest, list_sections
from reader import read

app = FastAPI(title="Amjad Engine")


class ChestRequest(BaseModel):
    views: int = Field(ge=1, le=10)
    symptoms: list[str] = Field(max_length=10)
    impression: str  # "normal" or "abnormal"


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/sections")
def sections():
    return {"sections": list_sections()}


@app.get("/symptoms")
def symptoms():
    return DATA["symptoms"]


class ReadRequest(BaseModel):
    texts: list[Annotated[str, Field(max_length=5000)]] = Field(max_length=20)
    procedure_codes: list[str] = Field(default_factory=list, max_length=20)
    procedure_descriptions: list[str] = Field(default_factory=list, max_length=20)
    organ: str | None = None
    encounter: Literal["initial", "subsequent"] = "initial"


def check(x_api_key: str):
    key = os.getenv("ENGINE_KEY", "")
    if not key or not secrets.compare_digest(x_api_key.encode(), key.encode()):
        raise HTTPException(401, "bad or missing key")


@app.post("/read")
def read_text(req: ReadRequest, x_api_key: str = Header("")):
    check(x_api_key)
    return read(
        req.texts,
        req.procedure_codes,
        req.procedure_descriptions,
        organ=req.organ,
        encounter=req.encounter,
    )


@app.post("/code/chest")
def chest(req: ChestRequest, x_api_key: str = Header("")):
    check(x_api_key)
    return code_chest(req.views, req.symptoms, req.impression)
