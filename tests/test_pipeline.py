"""Integration tests for the pipeline, evaluation runner and LLM-assist hook."""

from __future__ import annotations

import json

import build_data as bd
import pytest

from app.engine import llm
from app.engine.evaluation import load_test_cases, run_evaluation
from app.engine.extract import SourceDoc
from app.engine.pipeline import PipelineError, run_pipeline

AS_OF = "2026-12-20"


def _sources(texts: list[str]) -> list[SourceDoc]:
    return [SourceDoc(f"d{i + 1}", f"Doc {i + 1}", text=t) for i, t in enumerate(texts)]


def test_all_15_test_cases_match_expected():
    report = run_evaluation(include_timestamp=False)
    assert report["total"] == 15
    assert report["passed"] == 15
    assert report["all_ok"] is True
    assert report["decision_accuracy"] == 1.0
    assert report["code_exact_match"] == 1.0
    assert report["distribution_expected"] == {"PASS": 5, "FAIL": 6, "ABSTAIN": 4}
    assert report["distribution_actual"] == {"PASS": 5, "FAIL": 6, "ABSTAIN": 4}
    assert all(r["ok"] for r in report["rows"])


def test_test_cases_have_prewritten_expectations():
    bundle = load_test_cases()
    assert bundle["meta"]["expected_written_before_run"] is True
    assert bundle["meta"]["cases"] == 15
    assert len(bundle["cases"]) == 15
    for case in bundle["cases"]:
        assert case["expected"]["decision"] in {"PASS", "FAIL", "ABSTAIN"}
        assert case["expected"]["reason_codes"]
        assert case["documents"], f"{case['id']} has no documents"
        assert case["as_of"] == AS_OF


def test_pipeline_is_deterministic():
    docs = [SourceDoc("d1", "BR", text=bd.business_registration()), SourceDoc("d2", "SC", text=bd.safety_certificate()),
            SourceDoc("d3", "COI", text=bd.insurance_coi(coverage="USD 500,000")), SourceDoc("d4", "U", text=bd.undertaking())]
    a = run_pipeline("vendor-compliance", docs, AS_OF).to_dict()
    b = run_pipeline("vendor-compliance", docs, AS_OF).to_dict()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_stages_and_summary_shape():
    r = run_pipeline("vendor-compliance", [s for s in _sources([
        bd.business_registration(), bd.safety_certificate(valid_until="[blurred]"), bd.insurance_coi(), bd.undertaking(),
    ])], AS_OF)
    assert [s["id"] for s in r.stages] == ["read", "validate", "form", "review"]
    assert r.stages[3]["status"] == "queued"
    assert "ABSTAIN" in r.summary
    assert r.mode == "deterministic"
    assert r.to_dict()["decision"] == "ABSTAIN"


def test_form_is_autofilled_for_every_decision():
    clean = run_pipeline("vendor-compliance", _sources([
        bd.business_registration(), bd.safety_certificate(), bd.insurance_coi(), bd.undertaking(),
    ]), AS_OF)
    form = clean.form
    assert form["title"] == "Vendor Compliance Clearance Form"
    assert form["form_id"].startswith("VCC-20261220-")
    status_field = next(f for f in form["fields"] if f["label"] == "Clearance Status")
    assert "APPROVED" in status_field["value"]
    labels = [f["label"] for f in form["fields"]]
    for expected in ("Vendor Legal Name", "Registration No.", "Safety Certificate Valid Until", "Coverage Limit", "Undertaking Signed"):
        assert expected in labels
    assert "# Vendor Compliance Clearance Form" in form["markdown"]
    assert "| Coverage Limit | $1,000,000 |" in form["markdown"]

    abstain = run_pipeline("vendor-compliance", _sources([
        bd.business_registration(), bd.safety_certificate(valid_until="[blurred]"), bd.insurance_coi(), bd.undertaking(),
    ]), AS_OF)
    expiry = next(f for f in abstain.form["fields"] if f["label"] == "Safety Certificate Valid Until")
    assert expiry["status"] == "unreadable"
    assert "not guessed" in expiry["value"]
    status_field = next(f for f in abstain.form["fields"] if f["label"] == "Clearance Status")
    assert "HUMAN REVIEW" in status_field["value"]


def test_human_override_corrects_abstain_to_pass():
    base = [bd.business_registration(), bd.safety_certificate(valid_until="[blurred]"), bd.insurance_coi(), bd.undertaking()]
    r = run_pipeline("vendor-compliance", _sources(base), AS_OF)
    assert r.decision == "ABSTAIN"
    fixed = run_pipeline("vendor-compliance", _sources(base), AS_OF, overrides={"safety_certificate.valid_until": "2027-06-30"})
    assert fixed.decision == "PASS"
    sc = next(d for d in fixed.documents if d.kind == "safety_certificate")
    assert sc.fields["valid_until"].source == "human_correction"
    assert sc.fields["valid_until"].value == "2027-06-30"


def test_override_validation_errors():
    base = [bd.business_registration(), bd.safety_certificate(), bd.insurance_coi(), bd.undertaking()]
    with pytest.raises(PipelineError):
        run_pipeline("vendor-compliance", _sources(base), AS_OF, overrides={"badpath": "x"})
    with pytest.raises(PipelineError):
        run_pipeline("vendor-compliance", _sources(base), AS_OF, overrides={"safety_certificate.nope": "x"})
    with pytest.raises(PipelineError):
        run_pipeline("vendor-compliance", _sources(base), AS_OF, overrides={"safety_certificate.valid_until": "not a date"})


def test_pipeline_input_errors():
    with pytest.raises(PipelineError):
        run_pipeline("no-such-playbook", _sources(["x"]), AS_OF)
    with pytest.raises(PipelineError):
        run_pipeline("vendor-compliance", _sources(["x"]), "20-12-2026")
    with pytest.raises(PipelineError):
        run_pipeline("vendor-compliance", [], AS_OF)


def test_llm_assist_keyless_is_off_by_default(monkeypatch):
    assert llm.llm_enabled() is False
    r = run_pipeline("vendor-compliance", _sources([
        bd.business_registration(), bd.safety_certificate(valid_until="[blurred]"), bd.insurance_coi(), bd.undertaking(),
    ]), AS_OF)
    assert r.mode == "deterministic"
    assert r.decision == "ABSTAIN"


def test_llm_assist_falls_back_when_call_fails(monkeypatch):
    monkeypatch.setenv("PAPERWORK_LLM_PROVIDER", "openai-compatible")
    monkeypatch.setenv("PAPERWORK_LLM_API_KEY", "unit-test-placeholder-key")
    assert llm.llm_enabled() is True

    def boom(settings, prompt, timeout=20):
        raise OSError("network down")

    monkeypatch.setattr(llm, "call_llm", boom)
    r = run_pipeline("vendor-compliance", _sources([
        bd.business_registration(), bd.safety_certificate(valid_until="[blurred]"), bd.insurance_coi(), bd.undertaking(),
    ]), AS_OF)
    assert r.mode == "deterministic"
    assert r.decision == "ABSTAIN"
    assert "deterministic result kept" in r.summary


def test_llm_assist_fills_gap_but_rules_still_apply(monkeypatch):
    monkeypatch.setenv("PAPERWORK_LLM_PROVIDER", "openai-compatible")
    monkeypatch.setenv("PAPERWORK_LLM_API_KEY", "unit-test-placeholder-key")

    # 1) LLM reads a valid date → gap filled, PASS
    monkeypatch.setattr(llm, "call_llm", lambda settings, prompt, timeout=20: '{"valid_until": {"value": "2027-06-30", "confidence": 0.95}}')
    docs = [bd.business_registration(), bd.safety_certificate(valid_until="[blurred]"), bd.insurance_coi(), bd.undertaking()]
    r = run_pipeline("vendor-compliance", _sources(docs), AS_OF)
    assert r.mode == "llm-assisted"
    assert r.decision == "PASS"
    sc = next(d for d in r.documents if d.kind == "safety_certificate")
    assert sc.fields["valid_until"].source == "llm"

    # 2) LLM returns an expired date → the rule engine still rejects it (LLM cannot bypass rules)
    monkeypatch.setattr(llm, "call_llm", lambda settings, prompt, timeout=20: '{"valid_until": {"value": "2020-01-01", "confidence": 0.99}}')
    r2 = run_pipeline("vendor-compliance", _sources(docs), AS_OF)
    assert r2.mode == "llm-assisted"
    assert r2.decision == "FAIL"
    assert r2.reason_codes == ["CERT_EXPIRED"]

    # 3) LLM output with low confidence is not trusted
    monkeypatch.setattr(llm, "call_llm", lambda settings, prompt, timeout=20: '{"valid_until": {"value": "2027-06-30", "confidence": 0.40}}')
    r3 = run_pipeline("vendor-compliance", _sources(docs), AS_OF)
    assert r3.decision == "ABSTAIN"


def test_llm_prompt_does_not_include_api_key(monkeypatch):
    monkeypatch.setenv("PAPERWORK_LLM_PROVIDER", "openai-compatible")
    monkeypatch.setenv("PAPERWORK_LLM_API_KEY", "unit-test-placeholder-key")
    captured = {}

    def fake_call(settings, prompt, timeout=20):
        captured["prompt"] = prompt
        captured["settings"] = settings
        return '{"valid_until": {"value": "2027-06-30", "confidence": 0.95}}'

    monkeypatch.setattr(llm, "call_llm", fake_call)
    run_pipeline("vendor-compliance", _sources([
        bd.business_registration(), bd.safety_certificate(valid_until="[blurred]"), bd.insurance_coi(), bd.undertaking(),
    ]), AS_OF)
    assert "unit-test-placeholder-key" not in captured["prompt"]
    assert captured["settings"].api_key == "unit-test-placeholder-key"
