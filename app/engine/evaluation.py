"""Evaluation runner for the 15 synthetic Track 1 test cases (expected outcomes pre-written)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from .extract import SourceDoc
from .pipeline import PipelineError, run_pipeline

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
DEFAULT_CASES_PATH = DATA_DIR / "test-cases.json"
KST = timezone(timedelta(hours=9))


def load_test_cases(path: str | Path | None = None) -> dict[str, Any]:
    p = Path(path) if path else DEFAULT_CASES_PATH
    return json.loads(p.read_text(encoding="utf-8"))


def run_case(case: dict[str, Any], default_as_of: str) -> dict[str, Any]:
    sources = [
        SourceDoc(doc_id=f"{case['id']}-d{i + 1}", name=d["name"], text=d.get("text", ""))
        for i, d in enumerate(case["documents"])
    ]
    expected = case["expected"]
    exp_decision = expected["decision"]
    exp_codes = list(expected["reason_codes"])
    try:
        result = run_pipeline(case.get("playbook", "vendor-compliance"), sources, case.get("as_of", default_as_of))
        actual_decision = result.decision
        actual_codes = list(result.reason_codes)
        summary = result.summary
        checks = result.checks
    except PipelineError as exc:  # pragma: no cover - defensive
        actual_decision, actual_codes, summary, checks = "ERROR", [], str(exc), []

    decision_match = actual_decision == exp_decision
    codes_match = set(actual_codes) == set(exp_codes)
    return {
        "id": case["id"],
        "title": case["title"],
        "category": case.get("category", ""),
        "as_of": case.get("as_of", default_as_of),
        "expected_decision": exp_decision,
        "actual_decision": actual_decision,
        "decision_match": decision_match,
        "expected_codes": exp_codes,
        "actual_codes": actual_codes,
        "codes_match": codes_match,
        "ok": bool(decision_match and codes_match),
        "checks_run": len(checks),
        "checks_passed": sum(1 for c in checks if c.status == "pass"),
        "checks_failed": sum(1 for c in checks if c.status == "fail"),
        "checks_abstained": sum(1 for c in checks if c.status == "abstain"),
        "summary": summary,
    }


def run_evaluation(path: str | Path | None = None, include_timestamp: bool = True) -> dict[str, Any]:
    bundle = load_test_cases(path)
    default_as_of = bundle.get("default_as_of", "2026-12-20")
    rows = [run_case(case, default_as_of) for case in bundle["cases"]]

    total = len(rows)
    passed = sum(1 for r in rows if r["ok"])
    decision_correct = sum(1 for r in rows if r["decision_match"])
    codes_correct = sum(1 for r in rows if r["codes_match"])

    class_breakdown: dict[str, dict[str, int]] = {}
    for r in rows:
        bucket = class_breakdown.setdefault(r["expected_decision"], {"total": 0, "correct": 0})
        bucket["total"] += 1
        bucket["correct"] += int(r["decision_match"])

    actual_dist: dict[str, int] = {}
    for r in rows:
        actual_dist[r["actual_decision"]] = actual_dist.get(r["actual_decision"], 0) + 1

    report: dict[str, Any] = {
        "suite": bundle.get("meta", {}).get("suite", "patram-track1-vendor-compliance"),
        "version": bundle.get("meta", {}).get("version", "1.0"),
        "total": total,
        "passed": passed,
        "failed": total - passed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "decision_accuracy": round(decision_correct / total, 4) if total else 0.0,
        "code_exact_match": round(codes_correct / total, 4) if total else 0.0,
        "all_ok": passed == total,
        "distribution_expected": bundle.get("meta", {}).get("distribution", {}),
        "distribution_actual": actual_dist,
        "class_breakdown": class_breakdown,
        "rows": rows,
    }
    if include_timestamp:
        report["generated_at"] = datetime.now(KST).isoformat(timespec="seconds")
    return report


def render_markdown(report: dict[str, Any]) -> str:
    """Render the results table (docs/RESULTS.md)."""
    lines = [
        "# Evaluation Results — 15 synthetic Track 1 test cases",
        "",
        f"- Suite: `{report['suite']}` v{report['version']}",
        f"- Data policy: 100% synthetic English documents (no real Aadhaar / PAN / bank / medical records)",
        f"- Result: **{report['passed']}/{report['total']} exact match** ({report['pass_rate'] * 100:.0f}%) — "
        f"decision accuracy {report['decision_accuracy'] * 100:.0f}%, reason-code exact match {report['code_exact_match'] * 100:.0f}%",
        f"- Distribution (expected): PASS {report['distribution_expected'].get('PASS', 0)} · "
        f"FAIL {report['distribution_expected'].get('FAIL', 0)} · "
        f"ABSTAIN {report['distribution_expected'].get('ABSTAIN', 0)}",
        f"- Distribution (actual): PASS {report['distribution_actual'].get('PASS', 0)} · "
        f"FAIL {report['distribution_actual'].get('FAIL', 0)} · "
        f"ABSTAIN {report['distribution_actual'].get('ABSTAIN', 0)}",
        "- Expected outcomes were written before running (stored in `data/test-cases.json`).",
        "",
        "| Case | Scenario | Expected | Actual | Decision | Expected reasons | Actual reasons | Codes | Result |",
        "|---|---|---|---|:---:|---|---|:---:|:---:|",
    ]
    for r in report["rows"]:
        lines.append(
            "| {id} | {title} | **{ed}** | **{ad}** | {dm} | `{ec}` | `{ac}` | {cm} | {ok} |".format(
                id=r["id"], title=r["title"].replace("|", "/"),
                ed=r["expected_decision"], ad=r["actual_decision"],
                dm="✅" if r["decision_match"] else "❌",
                ec=", ".join(r["expected_codes"]), ac=", ".join(r["actual_codes"]) or "—",
                cm="✅" if r["codes_match"] else "❌",
                ok="PASS" if r["ok"] else "FAIL",
            )
        )
    lines += [
        "",
        "## Per-class breakdown",
        "",
        "| Expected class | Cases | Correct |",
        "|---|---:|---:|",
    ]
    for cls in ("PASS", "FAIL", "ABSTAIN"):
        b = report["class_breakdown"].get(cls, {"total": 0, "correct": 0})
        lines.append(f"| {cls} | {b['total']} | {b['correct']} |")
    lines += [
        "",
        "## Notes",
        "",
        "- A case passes only when both the decision and the exact set of reason codes match the pre-written expectation.",
        "- ABSTAIN cases are unreadable / low-confidence scans: the engine never guesses a value; it routes the case to a human reviewer with a reason code.",
        "- PASS boundary rule: a certificate whose `Valid Until` equals the check date (2026-12-20) is valid through that date (inclusive).",
        "- Reproduce: `python3 scripts/run_eval.py` (writes `results/eval_report.json` and this file).",
        "",
    ]
    return "\n".join(lines)
