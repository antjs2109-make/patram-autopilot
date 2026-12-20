# Evaluation Results — 15 synthetic Track 1 test cases

- Suite: `patram-track1-vendor-compliance` v1.0
- Data policy: 100% synthetic English documents (no real Aadhaar / PAN / bank / medical records)
- Result: **15/15 exact match** (100%) — decision accuracy 100%, reason-code exact match 100%
- Distribution (expected): PASS 5 · FAIL 6 · ABSTAIN 4
- Distribution (actual): PASS 5 · FAIL 6 · ABSTAIN 4
- Expected outcomes were written before running (stored in `data/test-cases.json`).

| Case | Scenario | Expected | Actual | Decision | Expected reasons | Actual reasons | Codes | Result |
|---|---|---|---|:---:|---|---|:---:|:---:|
| TC-01 | Clean baseline — all four documents valid | **PASS** | **PASS** | ✅ | `ALL_CHECKS_PASSED` | `ALL_CHECKS_PASSED` | ✅ | PASS |
| TC-02 | Boundary — certificate valid on the check date (inclusive) | **PASS** | **PASS** | ✅ | `ALL_CHECKS_PASSED` | `ALL_CHECKS_PASSED` | ✅ | PASS |
| TC-03 | Entity name cosmetic variants (Pvt. Ltd. / Private Limited) | **PASS** | **PASS** | ✅ | `ALL_CHECKS_PASSED` | `ALL_CHECKS_PASSED` | ✅ | PASS |
| TC-04 | Minimum coverage boundary + extra covering letter | **PASS** | **PASS** | ✅ | `ALL_CHECKS_PASSED` | `ALL_CHECKS_PASSED` | ✅ | PASS |
| TC-05 | Mixed date and money formats | **PASS** | **PASS** | ✅ | `ALL_CHECKS_PASSED` | `ALL_CHECKS_PASSED` | ✅ | PASS |
| TC-06 | Expired 1-Day Trap — certificate expired 1 day before check date | **FAIL** | **FAIL** | ✅ | `CERT_EXPIRED` | `CERT_EXPIRED` | ✅ | PASS |
| TC-07 | Coverage below minimum — USD 500,000 vs required USD 1,000,000 | **FAIL** | **FAIL** | ✅ | `COVERAGE_BELOW_MINIMUM` | `COVERAGE_BELOW_MINIMUM` | ✅ | PASS |
| TC-08 | Cross-document entity mismatch ('Component' vs 'Components') | **FAIL** | **FAIL** | ✅ | `ENTITY_NAME_MISMATCH` | `ENTITY_NAME_MISMATCH` | ✅ | PASS |
| TC-09 | Missing signature — undertaking signature line blank | **FAIL** | **FAIL** | ✅ | `MISSING_SIGNATURE` | `MISSING_SIGNATURE` | ✅ | PASS |
| TC-10 | Missing required document — undertaking not submitted | **FAIL** | **FAIL** | ✅ | `MISSING_DOCUMENT` | `MISSING_DOCUMENT` | ✅ | PASS |
| TC-11 | Wrong document — tax invoice uploaded instead of safety certificate | **FAIL** | **FAIL** | ✅ | `MISSING_DOCUMENT, WRONG_DOCUMENT` | `MISSING_DOCUMENT, WRONG_DOCUMENT` | ✅ | PASS |
| TC-12 | Blurred Valid Until on safety certificate → ABSTAIN | **ABSTAIN** | **ABSTAIN** | ✅ | `UNREADABLE_VALID_UNTIL` | `UNREADABLE_VALID_UNTIL` | ✅ | PASS |
| TC-13 | Illegible undertaking signature → ABSTAIN | **ABSTAIN** | **ABSTAIN** | ✅ | `ILLEGIBLE_SIGNATURE` | `ILLEGIBLE_SIGNATURE` | ✅ | PASS |
| TC-14 | Occluded coverage limit on COI → ABSTAIN | **ABSTAIN** | **ABSTAIN** | ✅ | `UNREADABLE_COVERAGE_LIMIT` | `UNREADABLE_COVERAGE_LIMIT` | ✅ | PASS |
| TC-15 | Low OCR confidence on Valid Until (0.62 < 0.80) → ABSTAIN | **ABSTAIN** | **ABSTAIN** | ✅ | `LOW_CONFIDENCE_VALID_UNTIL` | `LOW_CONFIDENCE_VALID_UNTIL` | ✅ | PASS |

## Per-class breakdown

| Expected class | Cases | Correct |
|---|---:|---:|
| PASS | 5 | 5 |
| FAIL | 6 | 6 |
| ABSTAIN | 4 | 4 |

## Notes

- A case passes only when both the decision and the exact set of reason codes match the pre-written expectation.
- ABSTAIN cases are unreadable / low-confidence scans: the engine never guesses a value; it routes the case to a human reviewer with a reason code.
- PASS boundary rule: a certificate whose `Valid Until` equals the check date (2026-12-20) is valid through that date (inclusive).
- Reproduce: `python3 scripts/run_eval.py` (writes `results/eval_report.json` and this file).

