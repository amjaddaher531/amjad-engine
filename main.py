import os, secrets
from typing import Annotated, Literal
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
import memory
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
    payer: str | None = Field(default=None, max_length=100)


def check(x_api_key: str):
    key = os.getenv("ENGINE_KEY", "")
    if not key or not secrets.compare_digest(x_api_key.encode(), key.encode()):
        raise HTTPException(401, "bad or missing key")


@app.post("/read")
def read_text(req: ReadRequest, x_api_key: str = Header("")):
    check(x_api_key)
    result = read(req.texts, req.procedure_codes, req.procedure_descriptions,
                  organ=req.organ, encounter=req.encounter, payer=req.payer)
    cid = memory.case_id(req.texts, req.procedure_codes, req.procedure_descriptions, req.organ, req.encounter)
    return memory.apply(result, cid, req.organ)


class AnswerRequest(BaseModel):
    case_id: str = Field(max_length=64)
    cpt: list[str] = Field(default_factory=list, max_length=20)
    icd10: list[str] = Field(max_length=20)


class ApproveRequest(BaseModel):
    case_id: str = Field(max_length=64)
    reviewer: str = Field(min_length=2, max_length=100)


def need_memory():
    if not memory.enabled():
        raise HTTPException(503, "memory is off: set AMJAD_MEMORY_DB")


def check_reviewer(x_reviewer_key: str):
    """A separate key, so the program that sends AI answers cannot approve them."""
    key = os.getenv("REVIEWER_KEY", "")
    if not key or key == os.getenv("ENGINE_KEY", "") or not secrets.compare_digest(x_reviewer_key.encode(), key.encode()):
        raise HTTPException(401, "bad or missing reviewer key")


@app.post("/memory/answer")
def ai_answer(req: AnswerRequest, x_api_key: str = Header("")):
    check(x_api_key)
    need_memory()
    if not memory.save_ai_answer(req.case_id, req.cpt, req.icd10):
        raise HTTPException(400, "unknown case, bad code format, or already approved")
    return {"status": "pending_coder_review"}


@app.post("/memory/approve")
def approve(req: ApproveRequest, x_reviewer_key: str = Header("")):
    check_reviewer(x_reviewer_key)
    need_memory()
    if not memory.approve(req.case_id, req.reviewer):
        raise HTTPException(404, "no answer stored for this case")
    return {"status": "approved"}


@app.get("/memory")
def memory_report(x_reviewer_key: str = Header("")):
    check_reviewer(x_reviewer_key)
    need_memory()
    return memory.report()


@app.post("/code/chest")
def chest(req: ChestRequest, x_api_key: str = Header("")):
    check(x_api_key)
    return code_chest(req.views, req.symptoms, req.impression)
