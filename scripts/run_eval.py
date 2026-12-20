#!/usr/bin/env python3
"""Run the 15 synthetic Track 1 test cases and write the evidence files.

Outputs:
  results/eval_report.json  — machine-readable report (rows + metrics)
  docs/RESULTS.md           — results table (expected vs actual)
Exit code 0 when all 15 cases match the pre-written expectations.

Run:  python3 scripts/run_eval.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.engine.evaluation import render_markdown, run_evaluation  # noqa: E402


def main() -> int:
    report = run_evaluation()
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "results" / "eval_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (ROOT / "docs" / "RESULTS.md").write_text(render_markdown(report) + "\n", encoding="utf-8")

    print(f"{'CASE':<6} {'EXPECTED':<8} {'ACTUAL':<8} {'OK':<5} REASONS -> SCENARIO")
    for r in report["rows"]:
        print(
            f"{r['id']:<6} {r['expected_decision']:<8} {r['actual_decision']:<8} "
            f"{'PASS' if r['ok'] else 'FAIL':<5} {', '.join(r['expected_codes'])} -> {r['title']}"
        )
    print()
    print(
        f"RESULT: {report['passed']}/{report['total']} exact match "
        f"(decision accuracy {report['decision_accuracy'] * 100:.0f}%, "
        f"reason-code exact match {report['code_exact_match'] * 100:.0f}%)"
    )
    dist = report["distribution_actual"]
    print(f"DISTRIBUTION (actual): PASS {dist.get('PASS', 0)} / FAIL {dist.get('FAIL', 0)} / ABSTAIN {dist.get('ABSTAIN', 0)}")
    print("wrote results/eval_report.json and docs/RESULTS.md")
    return 0 if report["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
