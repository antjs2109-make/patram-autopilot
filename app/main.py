"""FastAPI application for Paperwork Autopilot (Patram Innovision Hackathon — Track 1)."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import __version__
from .engine import llm
from .engine.evaluation import run_evaluation
from .engine.extract import SourceDoc
from .engine.models import HUMAN_OUTCOME
from .engine.pipeline import PipelineError, run_pipeline
from .engine.playbooks import DEFAULT_AS_OF, DOC_KINDS, PLAYBOOKS, doc_kind_label, get_playbook
from .store import CaseStore, now_iso

ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = Path(__file__).resolve().parent / "static"
DATA_DIR = ROOT / "data"
AUDIT_PATH = Path(os.environ.get("PAPERWORK_AUDIT_LOG", str(ROOT / "var" / "audit-log.jsonl")))

app = FastAPI(
    title="Paperwork Autopilot",
    version=__version__,
    description=(
        "Patram Innovision Hackathon — Track 1 (Paperwork on autopilot) prototype. "
        "Keyless deterministic pipeline: Classify → Extract → Validate → Auto-fill → Human review."
    ),
)
store = CaseStore(AUDIT_PATH)


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------

class DocIn(BaseModel):
    name: str = Field(default="Document", max_length=160)
    text: str | None = Field(default=None, max_length=20000)
    type: str | None = Field(default=None, max_length=40)
    fields: dict[str, Any] | None = None


class CaseIn(BaseModel):
    playbook_id: str = Field(default="vendor-compliance", max_length=60)
    title: str | None = Field(default=None, max_length=160)
    as_of: str | None = Field(default=None, max_length=10)
    source: str | None = Field(default=None, max_length=80)
    documents: list[DocIn] = Field(min_length=1, max_length=12)


class RawIn(BaseModel):
    text: str = Field(min_length=1, max_length=80000)
    playbook_id: str = Field(default="vendor-compliance", max_length=60)
    as_of: str | None = Field(default=None, max_length=10)
    title: str | None = Field(default=None, max_length=160)


class ReviewIn(BaseModel):
    action: Literal["approve", "reject", "request_documents"]
    reviewer: str = Field(min_length=1, max_length=80)
    note: str = Field(default="", max_length=2000)
    corrections: dict[str, str] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _playbook_or_422(playbook_id: str):
    try:
        return get_playbook(playbook_id)
    except KeyError as exc:
        raise HTTPException(status_code=422, detail=f"Unknown playbook '{playbook_id}'. Available: {list(PLAYBOOKS)}") from exc


def _sources_from_docs(docs: list[DocIn]) -> list[SourceDoc]:
    sources: list[SourceDoc] = []
    for i, d in enumerate(docs):
        if d.type and d.type not in DOC_KINDS and d.type != "other":
            raise HTTPException(
                status_code=422,
                detail=f"Document '{d.name}': unknown type '{d.type}'. Known types: {list(DOC_KINDS)}",
            )
        if not (d.text and d.text.strip()) and not d.fields:
            raise HTTPException(status_code=422, detail=f"Document '{d.name}' has neither text nor fields.")
        sources.append(SourceDoc(doc_id=f"d{i + 1}", name=d.name, text=d.text or "", fields=d.fields, declared_type=d.type))
    return sources


def _case_summary(case: dict[str, Any]) -> dict[str, Any]:
    final = case["final_result"]
    hr = case.get("human_review")
    return {
        "case_id": case["case_id"],
        "title": case["title"],
        "playbook_id": case["playbook_id"],
        "playbook_name": case["playbook_name"],
        "created_at": case["created_at"],
        "source": case.get("source"),
        "status": case["status"],
        "machine_decision": case["machine_result"]["decision"],
        "decision": hr["final_decision"] if hr else final["decision"],
        "reason_codes": case["machine_result"]["reason_codes"] if not hr else final["reason_codes"],
        "doc_count": len(case["machine_result"]["documents"]),
    }


def _case_detail(case_id: str) -> dict[str, Any]:
    case = store.get_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found")
    out = dict(case)
    out["audit"] = store.audit_for(case_id)
    return out


def _new_case(payload: CaseIn, source: str) -> dict[str, Any]:
    playbook = _playbook_or_422(payload.playbook_id)
    as_of = payload.as_of or DEFAULT_AS_OF
    sources = _sources_from_docs(payload.documents)
    try:
        result = run_pipeline(playbook.id, sources, as_of)
    except PipelineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    case_id = store.new_case_id()
    created = now_iso()
    title = payload.title or f"{playbook.short_name} · {as_of}"
    result_dict = result.to_dict()
    case: dict[str, Any] = {
        "case_id": case_id,
        "title": title,
        "playbook_id": playbook.id,
        "playbook_name": playbook.name,
        "as_of": as_of,
        "created_at": created,
        "source": source,
        "status": "machine_decided",
        "inputs": [
            {"name": d.name, "text": d.text, "type": d.type, "fields": d.fields}
            for d in payload.documents
        ],
        "machine_result": result_dict,
        "final_result": result_dict,
        "applied_corrections": {},
        "human_review": None,
        "decision_labels": {"PASS": "AUTO-CLEARED", "FAIL": "REJECTED — RETURN TO VENDOR", "ABSTAIN": "REFERRED TO HUMAN REVIEW"},
    }
    store.add_case(case)
    store.append_audit(case_id, "CASE_CREATED", source.split(":")[0] if source else "user", {
        "source": source,
        "playbook_id": playbook.id,
        "as_of": as_of,
        "documents": [d.name for d in payload.documents],
    })
    store.append_audit(case_id, "PIPELINE_COMPLETED", "autopilot-engine", {
        "mode": result.mode,
        "decision": result.decision,
        "reason_codes": result.reason_codes,
        "checks_total": len(result.checks),
        "checks_failed": sum(1 for c in result.checks if c.status == "fail"),
        "checks_abstained": sum(1 for c in result.checks if c.status == "abstain"),
        "form_id": result.form["form_id"],
    })
    return _case_detail(case_id)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "name": "Paperwork Autopilot",
        "version": __version__,
        "mode": "llm-assisted" if llm.llm_enabled() else "keyless-deterministic",
        "llm_enabled": llm.llm_enabled(),
        "default_as_of": DEFAULT_AS_OF,
        "playbooks": list(PLAYBOOKS),
        "cases_in_store": len(store.list_cases()),
    }


@app.get("/api/playbooks")
def playbooks() -> dict[str, Any]:
    out = []
    for pb in PLAYBOOKS.values():
        out.append({
            "id": pb.id,
            "name": pb.name,
            "short_name": pb.short_name,
            "description": pb.description,
            "required_docs": [{"kind": k, "label": doc_kind_label(k)} for k in pb.required_docs],
            "form_title": pb.form_title,
            "rules": [{"rule_id": r[0], "name": r[1], "description": r[2]} for r in pb.rules],
        })
    return {"playbooks": out, "doc_kinds": [{"kind": k, "label": doc_kind_label(k)} for k in DOC_KINDS]}


def _load_seeds() -> list[dict[str, Any]]:
    path = DATA_DIR / "seeds.json"
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8")).get("seeds", [])


@app.get("/api/seeds")
def seeds() -> dict[str, Any]:
    return {"seeds": _load_seeds()}


@app.post("/api/seeds/{seed_id}")
def run_seed(seed_id: str) -> dict[str, Any]:
    seed = next((s for s in _load_seeds() if s["id"] == seed_id), None)
    if seed is None:
        raise HTTPException(status_code=404, detail=f"Seed '{seed_id}' not found")
    payload = CaseIn(
        playbook_id=seed.get("playbook_id", "vendor-compliance"),
        title=seed.get("title"),
        as_of=seed.get("as_of"),
        source=f"seed:{seed_id}",
        documents=[DocIn(name=d["name"], text=d.get("text"), type=d.get("type"), fields=d.get("fields")) for d in seed["documents"]],
    )
    return _new_case(payload, source=f"seed:{seed_id}")


@app.post("/api/cases")
def create_case(payload: CaseIn) -> dict[str, Any]:
    return _new_case(payload, source=payload.source or "manual")


@app.post("/api/cases/raw")
def create_case_raw(payload: RawIn) -> dict[str, Any]:
    """Accept pasted plain text (one document) or a JSON pack {"documents": [...]}."""
    text = payload.text.strip()
    case_payload: CaseIn | None = None
    if text.startswith("{") or text.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, dict) and isinstance(parsed.get("documents"), list):
            docs_raw = parsed["documents"]
            if not docs_raw:
                raise HTTPException(status_code=422, detail="JSON pack has an empty 'documents' list")
            docs: list[DocIn] = []
            for i, d in enumerate(docs_raw):
                if not isinstance(d, dict):
                    raise HTTPException(status_code=422, detail=f"documents[{i}] must be an object")
                docs.append(DocIn(
                    name=str(d.get("name") or f"Document {i + 1}"),
                    text=d.get("text"),
                    type=d.get("type"),
                    fields=d.get("fields") if isinstance(d.get("fields"), dict) else None,
                ))
            case_payload = CaseIn(
                playbook_id=str(parsed.get("playbook_id") or payload.playbook_id),
                title=str(parsed.get("title") or payload.title or "JSON upload"),
                as_of=str(parsed.get("as_of") or payload.as_of or DEFAULT_AS_OF),
                source="json-upload",
                documents=docs,
            )
        elif isinstance(parsed, dict) and isinstance(parsed.get("fields"), dict):
            # single JSON document with structured fields
            doc = DocIn(
                name=str(parsed.get("name") or payload.title or "JSON document"),
                text=parsed.get("text"),
                type=parsed.get("type"),
                fields=parsed.get("fields"),
            )
            case_payload = CaseIn(
                playbook_id=payload.playbook_id,
                title=payload.title or str(parsed.get("title") or "JSON document"),
                as_of=payload.as_of or DEFAULT_AS_OF,
                source="json-upload",
                documents=[doc],
            )
    if case_payload is None:
        case_payload = CaseIn(
            playbook_id=payload.playbook_id,
            title=payload.title,
            as_of=payload.as_of or DEFAULT_AS_OF,
            source="text-upload",
            documents=[DocIn(name=payload.title or "Pasted document", text=payload.text)],
        )
    return _new_case(case_payload, source=case_payload.source or "raw-upload")


@app.get("/api/cases")
def list_cases() -> dict[str, Any]:
    return {"cases": [_case_summary(c) for c in store.list_cases()]}


@app.get("/api/cases/{case_id}")
def get_case(case_id: str) -> dict[str, Any]:
    return _case_detail(case_id)


@app.post("/api/cases/{case_id}/review")
def review_case(case_id: str, payload: ReviewIn) -> dict[str, Any]:
    case = store.get_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found")

    machine = case["machine_result"]
    corrections = {k: str(v) for k, v in payload.corrections.items() if str(v).strip() != ""}
    applied = dict(case.get("applied_corrections") or {})
    applied.update(corrections)

    sensors = [SourceDoc(doc_id=f"d{i + 1}", name=d["name"], text=d.get("text") or "", fields=d.get("fields"), declared_type=d.get("type"))
               for i, d in enumerate(case["inputs"])]
    try:
        recheck = run_pipeline(case["playbook_id"], sensors, case["as_of"], overrides=applied or None)
    except PipelineError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    outcome = HUMAN_OUTCOME[payload.action]
    suggested = {"PASS": "APPROVED", "FAIL": "REJECTED"}.get(machine["decision"])
    overrode = bool(suggested and outcome != suggested)

    case["final_result"] = recheck.to_dict()
    case["applied_corrections"] = applied
    case["status"] = "human_reviewed"
    case["human_review"] = {
        "action": payload.action,
        "outcome": outcome,
        "reviewer": payload.reviewer,
        "note": payload.note,
        "reviewed_at": now_iso(),
        "corrections": corrections,
        "machine_decision": machine["decision"],
        "decision_after_corrections": recheck.decision,
        "reason_codes_after_corrections": recheck.reason_codes,
        "final_decision": outcome,
        "overrode_machine": overrode,
    }
    store.add_case(case)

    store.append_audit(case_id, "HUMAN_REVIEW", payload.reviewer, {
        "action": payload.action,
        "outcome": outcome,
        "note": payload.note,
        "machine_decision": machine["decision"],
        "decision_after_corrections": recheck.decision,
        "reason_codes_after_corrections": recheck.reason_codes,
        "corrections": corrections,
        "overrode_machine": overrode,
    })
    return _case_detail(case_id)


@app.get("/api/cases/{case_id}/form")
def get_form(case_id: str, format: Literal["json", "markdown"] = Query(default="json")):
    case = store.get_case(case_id)
    if case is None:
        raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found")
    form = case["final_result"]["form"]
    if format == "markdown":
        return PlainTextResponse(form["markdown"], media_type="text/markdown")
    return form


@app.get("/api/audit-log")
def audit_log(case_id: str | None = None) -> dict[str, Any]:
    entries = store.audit_for(case_id) if case_id else store.all_audit()
    return {"entries": entries[-200:]}


@app.get("/api/samples/json-pack")
def sample_json_pack() -> PlainTextResponse:
    path = DATA_DIR / "sample-json-pack.json"
    if not path.exists():
        raise HTTPException(status_code=404, detail="sample-json-pack.json not found")
    return PlainTextResponse(path.read_text(encoding="utf-8"), media_type="application/json")


@app.get("/api/testcases")
def testcases() -> dict[str, Any]:
    path = DATA_DIR / "test-cases.json"
    bundle = json.loads(path.read_text(encoding="utf-8"))
    return {
        "meta": bundle.get("meta", {}),
        "cases": [
            {"id": c["id"], "title": c["title"], "category": c.get("category"), "expected": c["expected"]}
            for c in bundle["cases"]
        ],
    }


@app.post("/api/eval/run")
def eval_run() -> dict[str, Any]:
    report = run_evaluation()
    return report


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
