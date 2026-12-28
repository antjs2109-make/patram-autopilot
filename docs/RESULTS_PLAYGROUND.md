# Playground live run — results (BharatGen Playground, Patram 1.5)

- Run date: **2026-12-28 19:50–20:05 KST** (BharatGen Playground, account antjs2109, `playground.bharatgen.com/vision/studio/build`)
- Workflow: **Vendor Compliance & Safety Certificate Gatekeeper** — imported from `playground/patram_workflow.json`, exported back from the Playground (**Download**) to the same file (exported id `ful78sm`, 6 blocks, 15 checks)
- Input: `playground/packs/TC-XX_pack.pdf` — each test case's 1-page synthetic PDFs merged into one pack (one document per page)
- Check date (`as_of`): **2026-12-20** — literal in the Check block (`checked_on` figure)
- Credits: 1,000 at start → **330 left** after the run (17 live runs incl. 2 layout fixes; 40 credits per 4-page pack = 4 pages × (Classify + Extract) × 5 credits)

## Result — 15/15 match the pre-written expectations

| Case | Expected | Playground decision | Checks (pass / look / fail) | Expected reason codes | Playground failed / flagged checks | Match |
|---|---|---|---|---:|---|---|:---:|
| TC-01 | **PASS** | **PASS** (Passes every check) | 15 / 0 / 0 | `ALL_CHECKS_PASSED` | — (all 15 passed) | ✅ |
| TC-02 | **PASS** | **PASS** (Passes every check) | 15 / 0 / 0 | `ALL_CHECKS_PASSED` | — (all 15 passed) |
| TC-03 | **PASS** | **PASS** (Passes every check) | 15 / 0 / 0 | `ALL_CHECKS_PASSED` | — (all 15 passed; four cosmetic name spellings normalised to one key) | ✅ |
| TC-04 | **PASS** | **PASS** (Passes every check) | 15 / 0 / 0 | `ALL_CHECKS_PASSED` | — (all 15 passed; covering letter classified `other`, non-blocking) | ✅ |
| TC-05 | **PASS** | **PASS** (Passes every check) | 15 / 0 / 0 | `ALL_CHECKS_PASSED` | — (all 15 passed; mixed date/money formats normalised) | ✅ |
| TC-06 | **FAIL** | **FAIL** (Does not pass) | 14 / 0 / 1 | `CERT_EXPIRED` | failed: **R-EXP-01 CERT_EXPIRED** — Valid Until 19/12/2026 < 2026-12-20 | ✅ |
| TC-07 | **FAIL** | **FAIL** (Does not pass) | 14 / 0 / 1 | `COVERAGE_BELOW_MINIMUM` | failed: **R-COI-01 COVERAGE_BELOW_MINIMUM** — USD 500,000 < 1,000,000 | ✅ |
| TC-08 | **FAIL** | **FAIL** (Does not pass) | 14 / 0 / 1 | `ENTITY_NAME_MISMATCH` | failed: **R-NAME-01 ENTITY_NAME_MISMATCH** — Insured: Component vs Components | ✅ |
| TC-09 | **FAIL** | **FAIL** (Does not pass) | 14 / 0 / 1 | `MISSING_SIGNATURE` | failed: **R-SIGN-01 MISSING_SIGNATURE** — signature line blank, signed=false | ✅ |
| TC-10 | **FAIL** | **FAIL** (Does not pass) | 14 / 0 / 1 | `MISSING_DOCUMENT` | failed: **R-DOC-01 MISSING_DOCUMENT** — undertaking absent (other rules gated; 0 flags) | ✅ |
| TC-11 | **FAIL** | **FAIL** (Does not pass) | 13 / 0 / 2 | `MISSING_DOCUMENT, WRONG_DOCUMENT` | failed: **R-DOC-01 MISSING_DOCUMENT** (safety cert) + **R-DOC-02 WRONG_DOCUMENT** (tax invoice classified `wrong_document`) | ✅ |
| TC-12 | **ABSTAIN** | **ABSTAIN** (Marked for human review) | 13 / 2 / 0 | `UNREADABLE_VALID_UNTIL` | flagged: **R-EXP-01 CERT_EXPIRED** (Valid Until not read — blurred block) + **R-EXP-01b LOW_CONFIDENCE_VALID_UNTIL** (faint=yes) | ✅ |
| TC-13 | **ABSTAIN** | **ABSTAIN** (Marked for human review) | 14 / 1 / 0 | `ILLEGIBLE_SIGNATURE` | flagged: **R-SIGN-01 MISSING_SIGNATURE** — signature not read (illegible signature block) → ILLEGIBLE_SIGNATURE | ✅ |
| TC-14 | **ABSTAIN** | **ABSTAIN** (Marked for human review) | 14 / 1 / 0 | `UNREADABLE_COVERAGE_LIMIT` | flagged: **R-COI-01 COVERAGE_BELOW_MINIMUM** — coverage limit not read (occluded by stamp) → UNREADABLE_COVERAGE_LIMIT | ✅ |
| TC-15 | **ABSTAIN** | **ABSTAIN** (Marked for human review) | 14 / 1 / 0 | `LOW_CONFIDENCE_VALID_UNTIL` | flagged: **R-EXP-01b LOW_CONFIDENCE_VALID_UNTIL** — Valid Until printed faintly (faded grey print) | ✅ |

- Expected outcomes were written before running (`data/test-cases.json`, `meta.expected_written_before_run = true`).
- Distribution: expected 5 PASS / 6 FAIL / 4 ABSTAIN — **Playground actual 5 / 6 / 4**.
- A decision counts as a match when the Playground decision title equals the expected class: `Passes every check` → PASS, `Does not pass` → FAIL, `Marked for human review` → ABSTAIN.
- Reason codes are carried verbatim in each Check rule's label (e.g. `R-EXP-01 CERT_EXPIRED · …`, `R-COI-01 COVERAGE_BELOW_MINIMUM · …`), so the failed/flagged check names in the Playground Decision panel are the reason codes.

## How the Playground workflow implements the 8-rule playbook (15 Check rules)

| Rule | Check rule in the Playground workflow | Op |
|---|---|---|
| R-DOC-01 | 4 rules: `any(has(fe.items[*].kind, "<kind>"))` for business_registration, safety_certificate, insurance_coi, undertaking | equals true → fail |
| R-DOC-02 | `any(has(fe.items[*].kind, "wrong_document"))` … equals false → fail | fail |
| R-EXP-01 | `fe.items[kind=safety_certificate].valid_until` | at_least 2026-12-20 → fail |
| R-EXP-01b | `valid_until_faint` (printed faintly = low-confidence read) equals false → **flag** | flag |
| R-EXP-02 | `fe.items[kind=insurance_coi].valid_until` | at_least 2026-12-20 → fail |
| R-COI-01 | `coverage_limit_usd >= 1000000` and `coverage_currency == "USD"` | equals true → fail |
| R-NAME-01 | 3 rules: `entity_name_key` of safety certificate / insurance / undertaking equals the business registration's | equals true → fail |
| R-REG-01 | `has(registration_no,"UDYAM-") && len==18 && len(digits)==8` | equals true → fail |
| R-SIGN-01 | `fe.items[kind=undertaking].signed` (true / false / null) | equals true → fail |
| (figure) | `checked_on` = `"2026-12-20"` | equals 2026-12-20 |

Rules that read a document are **gated** by `if(any(has(fe.items[*].kind,"<kind>")), <read>, <passing literal>)`: a document that is absent fails R-DOC-01 and does not add noise flags (TC-10 has exactly 1 failed check and 0 flags); a value that cannot be read returns `null` and the rule **flags** (abstain) instead of guessing.

## People steps (Review blocks)

1. **Compliance desk review** — `ports: true`, `editable: true`; runs after the Check block. The reviewer sees every check; **approve** (PASS auto-clear / ABSTAIN after confirming or correcting a field) or **turn it down** (FAIL → return to vendor, or an unreadable value that cannot be verified).
2. **Procurement sign-off (auto-clear)** — runs only when the desk review's outcome equals `approve`.

For this run the operator (the builder) answered the desk review: **approve** on the 5 PASS cases (then approved the procurement sign-off), **turn it down** on the 6 FAIL cases and the 4 ABSTAIN cases (an unreadable / faint value cannot be verified, so it goes back to the vendor for a cleaner copy). The Decision panel value recorded above is the Check block's outcome (the machine decision); the human outcome is stored with each review.

## What changed after the live run (honest log)

- **`code` fields strip hyphens** — registration_no extracted as a Code field became `UDYAMMH00000417`, so R-REG-01 failed on TC-01. Fix: `registration_no`, `certificate_no`, `policy_no` are **Text** fields ("exactly as printed, keep the hyphens").
- **Digit count** — `UDYAM-XX-00-000000` has **8** digits (not 10). Fixed the rule.
- **Classify labels**: the blueprint's `other` is split into `wrong_document` (tax invoice, receipt, PO, application, contract — blocking, R-DOC-02) and `other` (covering letter — non-blocking, TC-04 passes).
- **Entity names**: compared through `entity_name_key`, a canonical form the Extract block asks for (CAPITALS, no punctuation, Pvt→PRIVATE, Ltd→LIMITED). TC-03's four cosmetic spellings all yield `SURYODAYA PRECISION COMPONENTS PRIVATE LIMITED` and pass; TC-08's one-letter difference (`Component` vs `Components`) yields a different key and fails.
- **Dates and money**: Extract hints normalise dates to `YYYY-MM-DD` (so `30 June 2027` → `2027-06-30`, `March 31, 2027` → `2027-03-31`) and Coverage Limit to a plain USD number (`USD 1.25 Million` → `1250000`). The Check engine itself parses `YYYY-MM-DD`, `DD/MM/YYYY`, `12 April 2024` but not month-first dates, hence the normalising hints.
- **TC-15 low confidence**: the Playground `Extract` block does not expose a numeric OCR confidence. The same behaviour is modelled with a boolean field `valid_until_faint` ("true if the Valid Until date is printed faintly / light grey") → R-EXP-01b flags → `Marked for human review` (LOW_CONFIDENCE_VALID_UNTIL). TC-15 therefore abstains in the Playground too, for the same reason (a value printed too faintly to trust).
- **TC-12** flags two checks (R-EXP-01 cannot read Valid Until; R-EXP-01b faint = yes) — same single decision: `Marked for human review` (UNREADABLE_VALID_UNTIL).
- **Split** uses the free deterministic `pages` method (1 page = 1 document) instead of a model Split: the 15 packs are one document per page, so this spends no credits and cannot mis-group pages.
- The local reference engine (`app/engine/validate.py`, `scripts/run_eval.py`) stays as the fast offline re-check: 15/15 exact match (`docs/RESULTS.md`).

## Evidence files

- `playground/patram_workflow.json` — the workflow JSON exported from the Playground (Download)
- `playground/packs/TC-01_pack.pdf … TC-15_pack.pdf` + `playground/packs_manifest.json` (sha256 per pack)
- `playground/playground_results.tsv` — the per-case decision read from the Decision panel after each run
- `playground/run_result_TC-15.json` — the Playground "All results → Download JSON" for the last run (decision + all 15 check results)
- `playground/evidence/TC-01_PASS_decision.png` — Decision panel screenshot after TC-01 (15/15 pass)

## Reproduce

1. Open `https://playground.bharatgen.com/vision/studio/build` (sign in), **Import…** → `playground/patram_workflow.json`.
2. Upload `playground/packs/TC-01_pack.pdf` to **Vendor compliance pack** → **Run it live**.
3. Answer the two Review blocks (Compliance desk review → approve; Procurement sign-off → approve) and read the Decision panel.
4. Repeat with TC-02 … TC-15 (same pack order: business registration, safety certificate, COI, undertaking; TC-10 has 3 pages, TC-11 has the tax invoice on page 2, TC-04 adds the covering letter on page 5).
