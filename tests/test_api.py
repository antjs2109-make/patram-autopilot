"""API tests (FastAPI TestClient) covering intake, pipeline, review and evaluation endpoints."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app, store

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def client():
    store.reset()
    with TestClient(app) as c:
        yield c


def test_health_and_index(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["mode"] == "keyless-deterministic"
    assert body["llm_enabled"] is False
    assert set(body["playbooks"]) == {"vendor-compliance", "expense-claim", "contract-intake"}

    idx = client.get("/")
    assert idx.status_code == 200
    assert "Paperwork Autopilot" in idx.text
    assert "data-testid=\"seed-grid\"" in idx.text


def test_playbooks_and_seeds(client):
    pb = client.get("/api/playbooks").json()
    assert len(pb["playbooks"]) == 3
    vc = next(p for p in pb["playbooks"] if p["id"] == "vendor-compliance")
    assert len(vc["rules"]) == 8
    assert [d["kind"] for d in vc["required_docs"]] == [
        "business_registration", "safety_certificate", "insurance_coi", "undertaking",
    ]
    seeds = client.get("/api/seeds").json()["seeds"]
    assert [s["id"] for s in seeds] == ["clean-vendor", "expense-trap", "contract-abstain"]
    assert all(s["documents"] for s in seeds)


def test_three_seed_packs_run_end_to_end(client):
    clean = client.post("/api/seeds/clean-vendor").json()
    assert clean["machine_result"]["decision"] == "PASS"
    assert clean["machine_result"]["reason_codes"] == ["ALL_CHECKS_PASSED"]
    assert len(clean["machine_result"]["documents"]) == 4
    assert clean["status"] == "machine_decided"
    assert [e["event"] for e in clean["audit"]] == ["CASE_CREATED", "PIPELINE_COMPLETED"]
    assert clean["audit"][1]["actor"] == "autopilot-engine"
    assert clean["final_result"]["form"]["title"] == "Vendor Compliance Clearance Form"

    trap = client.post("/api/seeds/expense-trap").json()
    assert trap["machine_result"]["decision"] == "FAIL"
    assert trap["machine_result"]["reason_codes"] == ["AMOUNT_MISMATCH"]

    abstain = client.post("/api/seeds/contract-abstain").json()
    assert abstain["machine_result"]["decision"] == "ABSTAIN"
    assert abstain["machine_result"]["reason_codes"] == ["UNREADABLE_TERM", "ILLEGIBLE_SIGNATURE"]
    assert abstain["machine_result"]["stages"][3]["status"] == "queued"

    assert client.post("/api/seeds/does-not-exist").status_code == 404


def test_create_case_with_json_fields(client):
    pack = json.loads((ROOT / "data" / "sample-json-pack.json").read_text(encoding="utf-8"))
    r = client.post("/api/cases", json=pack)
    assert r.status_code == 200, r.text
    case = r.json()
    assert case["machine_result"]["decision"] == "PASS"
    assert case["source"] == "manual"
    assert all(d["declared_type"] for d in case["machine_result"]["documents"])


def test_raw_endpoint_accepts_json_pack_and_plain_text(client):
    pack_text = (ROOT / "data" / "sample-json-pack.json").read_text(encoding="utf-8")
    r = client.post("/api/cases/raw", json={"text": pack_text, "playbook_id": "vendor-compliance"})
    assert r.status_code == 200, r.text
    assert r.json()["machine_result"]["decision"] == "PASS"
    assert r.json()["source"] == "json-upload"

    text = "[SYNTHETIC SAMPLE — NOT A REAL DOCUMENT — FOR TESTING ONLY]\n\nOCCUPATIONAL SAFETY & HEALTH COMPLIANCE CERTIFICATE\n\nCertificate No.: SAFE-1\nIssued To: Demo Pvt. Ltd.\nValid From: 2026-01-01\nValid Until: 2027-01-01\nStandard: ISO 45001:2018\n"
    r2 = client.post("/api/cases/raw", json={"text": text, "playbook_id": "vendor-compliance"})
    assert r2.status_code == 200, r2.text
    case = r2.json()
    assert case["source"] == "text-upload"
    assert case["machine_result"]["decision"] == "FAIL"
    assert case["machine_result"]["reason_codes"] == ["MISSING_DOCUMENT"]


def test_case_validation_errors(client):
    assert client.post("/api/cases", json={"documents": []}).status_code == 422
    r = client.post("/api/cases", json={"documents": [{"name": "empty"}]})
    assert r.status_code == 422 and "neither text nor fields" in r.text
    r = client.post("/api/cases", json={"playbook_id": "nope", "documents": [{"name": "a", "text": "x"}]})
    assert r.status_code == 422 and "Unknown playbook" in r.text
    r = client.post("/api/cases", json={"documents": [{"name": "a", "text": "x", "type": "passport"}]})
    assert r.status_code == 422 and "unknown type" in r.text
    r = client.post("/api/cases", json={"as_of": "20-12-2026", "documents": [{"name": "a", "text": "x"}]})
    assert r.status_code == 422 and "invalid as_of" in r.text
    assert client.get("/api/cases/case-missing").status_code == 404


def test_review_flow_on_abstain_with_corrections(client):
    case = client.post("/api/seeds/contract-abstain").json()
    cid = case["case_id"]
    assert case["machine_result"]["decision"] == "ABSTAIN"

    # Reviewer must give a decision and a name
    assert client.post(f"/api/cases/{cid}/review", json={"action": "maybe", "reviewer": "A"}).status_code == 422
    assert client.post(f"/api/cases/{cid}/review", json={"action": "approve", "reviewer": ""}).status_code == 422
    # Invalid correction path is rejected
    r = client.post(f"/api/cases/{cid}/review", json={
        "action": "approve", "reviewer": "A", "corrections": {"contract.no_such_field": "1"},
    })
    assert r.status_code == 422

    r = client.post(f"/api/cases/{cid}/review", json={
        "action": "approve",
        "reviewer": "A. Sharma (Compliance)",
        "note": "Checked the physical contract: term is 12 months and the buyer signed.",
        "corrections": {"contract.term_months": "12", "contract.signed_by_buyer": "/s/ S. Rao"},
    })
    assert r.status_code == 200, r.text
    updated = r.json()
    hr = updated["human_review"]
    assert hr["final_decision"] == "APPROVED"
    assert hr["machine_decision"] == "ABSTAIN"
    assert hr["decision_after_corrections"] == "PASS"
    assert hr["overrode_machine"] is False
    assert hr["corrections"] == {"contract.term_months": "12", "contract.signed_by_buyer": "/s/ S. Rao"}
    assert updated["final_result"]["decision"] == "PASS"
    assert updated["status"] == "human_reviewed"
    assert updated["applied_corrections"]["contract.term_months"] == "12"

    events = [e["event"] for e in updated["audit"]]
    assert events == ["CASE_CREATED", "PIPELINE_COMPLETED", "HUMAN_REVIEW"]
    last = updated["audit"][-1]
    assert last["actor"] == "A. Sharma (Compliance)"
    assert last["detail"]["outcome"] == "APPROVED"
    assert last["detail"]["corrections"]["contract.term_months"] == "12"

    # The case now appears as human-reviewed in the list
    listed = next(c for c in client.get("/api/cases").json()["cases"] if c["case_id"] == cid)
    assert listed["status"] == "human_reviewed"
    assert listed["decision"] == "APPROVED"


def test_review_override_of_fail_is_logged_as_override(client):
    case = client.post("/api/seeds/expense-trap").json()
    cid = case["case_id"]
    r = client.post(f"/api/cases/{cid}/review", json={
        "action": "approve", "reviewer": "CFO Office", "note": "Receipt short-paid; vendor credit note attached.",
    })
    assert r.status_code == 200
    hr = r.json()["human_review"]
    assert hr["final_decision"] == "APPROVED"
    assert hr["overrode_machine"] is True
    assert hr["decision_after_corrections"] == "FAIL"  # override does not rewrite the rule result
    assert r.json()["final_result"]["decision"] == "FAIL"


def test_form_endpoint_json_and_markdown(client):
    case = client.post("/api/seeds/clean-vendor").json()
    cid = case["case_id"]
    j = client.get(f"/api/cases/{cid}/form").json()
    assert j["title"] == "Vendor Compliance Clearance Form"
    md = client.get(f"/api/cases/{cid}/form?format=markdown")
    assert md.status_code == 200
    assert md.headers["content-type"].startswith("text/markdown")
    assert "# Vendor Compliance Clearance Form" in md.text
    assert "Reviewer: ____" in md.text
    assert client.get("/api/cases/nope/form").status_code == 404


def test_eval_endpoint(client):
    r = client.post("/api/eval/run")
    assert r.status_code == 200
    rep = r.json()
    assert rep["total"] == 15 and rep["passed"] == 15 and rep["all_ok"] is True
    assert len(rep["rows"]) == 15
    assert rep["distribution_actual"] == {"PASS": 5, "FAIL": 6, "ABSTAIN": 4}
    assert "generated_at" in rep

    tc = client.get("/api/testcases").json()
    assert tc["meta"]["cases"] == 15
    assert len(tc["cases"]) == 15


def test_audit_log_and_samples_endpoints(client):
    a = client.post("/api/seeds/clean-vendor").json()
    b = client.post("/api/seeds/contract-abstain").json()
    log = client.get("/api/audit-log").json()["entries"]
    assert len(log) == 4
    only_a = client.get("/api/audit-log", params={"case_id": a["case_id"]}).json()["entries"]
    assert len(only_a) == 2
    assert all(e["case_id"] == a["case_id"] for e in only_a)
    assert b["case_id"] in {e["case_id"] for e in log}

    sample = client.get("/api/samples/json-pack")
    assert sample.status_code == 200
    assert json.loads(sample.text)["playbook_id"] == "vendor-compliance"
