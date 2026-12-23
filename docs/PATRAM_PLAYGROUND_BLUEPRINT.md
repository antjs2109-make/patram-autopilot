# Patram Playground Workflow Blueprint — Vendor Compliance & Safety Certificate Gatekeeper

> **Why this file exists.** The submission for Track 1 needs the **BharatGen Playground workflow JSON**
> (Playground → *Download*, or *Share → Copy as JSON*). The Playground needs a logged-in BharatGen account, so it could not be
> built from this workspace. This blueprint is the exact block-by-block build spec: each block, its prompt, its rule expression,
> and the 15 test cases with pre-written expectations, all already implemented and verified in the local reference prototype
> (`app/engine/`, `data/test-cases.json`, `docs/RESULTS.md`).

## 1. Workflow at a glance

```
Upload scanned compliant pack (1 PDF, 4 pages)        [Test suite: data/test-pdfs/TC-XX/*.pdf]
        │
        ▼
[Split]  → 4 documents (business registration · safety certificate · COI · undertaking)
        │
        ▼
[Classify · Patram]  per document → type ∈ {business_registration, safety_certificate,
                                            insurance_coi, undertaking, other}  + reason
        │
        ▼
[Extract · Patram]  per type → fields (JSON, null when not clearly readable)
        │
        ▼
[Check rules · deterministic]  8 rules, R-DOC-01 … R-SIGN-01  →  status ∈ {pass, fail, abstain}
        │
        ▼
[Branch]
  ├─ any FAIL     → status = FAIL     → [Review] "Return to vendor" (reason codes prefilled)
  ├─ else any ABSTAIN → status = ABSTAIN → [Review] "Human review" (confirm/correct/carry forward)
  └─ else         → status = PASS     → [Review] "Auto-clear sign-off" (one-click approve)
        │
        ▼
[Form · Chat/Section]  fill "Vendor Compliance Clearance Form"  →  reviewer signs off
```

**Division of labour** (answer to the track question):
- **Patram does the reading** — Classify, Extract/Parse (page image → type + typed fields + own confidence/abstention).
- **Check rules do the arithmetic and cross-document comparison** — dates, thresholds, normalised names, formats, signature presence.
- **A person decides** wherever the reading is uncertain (ABSTAIN) or where a hard rule fails and the business wants to override (Review).

**Playground limits to plan for** (from the Track 1 brief, 2026-12-20): new accounts get **1,000 credits**; a workflow step that calls the
model costs **5**, Check and Review are **free**; each step reads up to **8 pages**; workflows are saved only in the browser → **Download often**.
An estimated 4 model steps per pack (Classify + Extract/Parse for 4 pages ≈ 20 credits) → 15 cases ≈ 300 credits, comfortably inside 1,000.
Track 1 applicants can get **10,000 credits** (and request more) through the application team — event page note, re-checked 2026-12-22 and 2026-12-23: "We can talk to Application team and make sure track 1 applicants get 10,000 credits and they can request for more also". **Never upload real Aadhaar, PAN, bank or medical records** — every document in
`data/test-pdfs/` carries `[SYNTHETIC SAMPLE — NOT A REAL DOCUMENT — FOR TESTING ONLY]`.

**Playground sign-in (re-checked 2026-12-23):** `playground.bharatgen.com/vision/studio/build` redirects to a Sign in page — Google or email one-time code; "New here? An account is created automatically"; you must tick "I'm 18 or older" and agree to the Terms of service, "including that what I upload is used to train BharatGen's models". The Playground Terms of Service (v1.0, 25 Nov 2026) give BharatGen a worldwide, perpetual licence to use uploads and answers for training and forbid real ID, bank, medical or confidential documents — upload only the 60 synthetic PDFs here (they are labelled synthetic and contain no real data). One account per person; do not open a second account for credits.

---

## 2. Block-by-block specification

### Block 0 — Input
- Single PDF upload (the 4-page pack) **or** 4 separate PDFs. Test files: `data/test-pdfs/TC-01/…` (one PDF per document, 1 page each).
- Set the workflow **check date (`as_of`) = `2026-12-20`** (a constant for the whole test suite; use a literal in rules or a workflow variable).
- `data/test-pdfs/manifest.json` lists each case → files → **expected decision**.

### Block 1 — Split (only if the pack arrives as one multi-page PDF)
- Use the `Split` block to cut the pack into its documents (one per page in our test set).
- If the upload is already 4 documents, skip this block.

### Block 2 — Classify (Patram block)
Run once per document. Outputs: `doc_type` and a one-line reason.

**Prompt (paste as the Classify instruction):**

```
You are sorting one page from a vendor compliance pack into exactly one type.
Choose one of:
- business_registration : UDYAM / business registration certificate (Registration No., Enterprise Name, Date of Registration)
- safety_certificate    : occupational safety & health / ISO 45001 certificate (Certificate No., Issued To, Valid Until)
- insurance_coi         : certificate of insurance / commercial general liability policy (Policy No., Insurer, Insured, Coverage Limit, Policy End)
- undertaking           : undertaking / self-declaration of compliance (Declarant Entity, Signature)
- other                 : a covering letter or any document that is none of the above, or a document that belongs to
                          another process (e.g. a tax invoice, receipt, application, service agreement)
Use the page title and the field labels on the page as evidence. Return the type and a short reason.
Never invent a type: if the page does not match one of the four types, return "other".
```

### Block 3 — Extract (Patram `Extract`/`Parse` block)
Run the schema for the detected `doc_type` on that document. A field that is **not present** → `null`; a field that is present but
**blurred / occluded / illegible** → `null` + mark the field "unreadable" (Patram abstains rather than guessing). Keep Patram's confidence if the block exposes it.

| doc_type | Fields (JSON keys) |
|---|---|
| `business_registration` | `entity_name` · `registration_no` · `registered_on` (date) · `certificate_status` |
| `safety_certificate` | `certificate_no` · `entity_name` (label "Issued To") · `valid_from` · `valid_until` (date) · `standard` · `signatory` |
| `insurance_coi` | `policy_no` · `insurer` · `entity_name` (label "Insured") · `valid_from` (Policy Start) · `valid_until` (Policy End) · `coverage_limit` (money) |
| `undertaking` | `entity_name` (Declarant Entity) · `signatory` · `signed` (true if a signature is present, false if blank, null if illegible) · `date_signed` |

**Extract instruction template:**

```
Read this {doc_type} page and return JSON with only these keys:
{schema for the type, see table above}
Rules:
- Copy dates as YYYY-MM-DD; copy money as written (e.g. "USD 1,000,000", "USD 1.25 Million").
- If a value is not on the page, return null.
- If a value is blurred, occluded, or you are not sure what it says, return null (do not guess).
- For "signed": true when a handwritten or /s/ signature is present, false when the signature line is blank,
  null when the signature area is illegible.
```

### Block 4 — Check rules (deterministic, free)
Implement as Playground **Check / code** steps on the extracted JSON. Status vocabulary: `pass` · `fail` · `abstain` · `skipped`.
Reason codes are returned verbatim to the reviewer. Reference implementation: `app/engine/validate.py`.

| Rule | Expression (pseudo-code) | Fail code(s) | Abstain code(s) |
|---|---|---|---|
| `R-DOC-01` | `missing = required \ present`; fail if `missing ≠ ∅` | `MISSING_DOCUMENT` | — |
| `R-DOC-02` | for each doc with `doc_type ∈ {invoice, receipt, application, contract}` → fail | `WRONG_DOCUMENT` | — |
| `R-EXP-01` | `safety_certificate.valid_until ≥ as_of` (inclusive: equal passes) | `CERT_EXPIRED` | `UNREADABLE_VALID_UNTIL`, `LOW_CONFIDENCE_VALID_UNTIL` |
| `R-EXP-02` | `insurance_coi.valid_until ≥ as_of` | `INSURANCE_EXPIRED` | `UNREADABLE_INSURANCE_VALID_UNTIL`, `LOW_CONFIDENCE_INSURANCE_VALID_UNTIL` |
| `R-COI-01` | parse money → amount; `amount ≥ 1,000,000` and currency USD | `COVERAGE_BELOW_MINIMUM` | `UNREADABLE_COVERAGE_LIMIT`, `LOW_CONFIDENCE_COVERAGE_LIMIT`, `COVERAGE_CURRENCY_REVIEW` |
| `R-NAME-01` | `norm(entity_name)` equal across all present required docs; `norm`: lowercase, strip punctuation, `private→pvt`, `limited→ltd` | `ENTITY_NAME_MISMATCH` | `UNREADABLE_ENTITY_NAME`, `LOW_CONFIDENCE_ENTITY_NAME` |
| `R-REG-01` | `registration_no` matches `^UDYAM-[A-Z]{2}-\d{2}-\d{6}$` | `INVALID_REGISTRATION_NO` | `UNREADABLE_REGISTRATION_NO`, `LOW_CONFIDENCE_REGISTRATION_NO` |
| `R-SIGN-01` | `undertaking.signed == true` | `MISSING_SIGNATURE` (blank/missing) | `ILLEGIBLE_SIGNATURE`, `LOW_CONFIDENCE_SIGNATURE` |

Field-state mapping: **null because absent on page → FAIL** for required fields; **null because blurred/occluded/illegible → ABSTAIN**;
**present but Patram confidence < 0.80 → ABSTAIN** (`LOW_CONFIDENCE_*`).

**Decision aggregation (workflow variable `status`, `reason_codes`):**
```
if any check.status == "fail"        -> status = "FAIL",    reason_codes = fail codes (+ any abstain codes)
elif any check.status == "abstain"   -> status = "ABSTAIN", reason_codes = abstain codes
else                                 -> status = "PASS",    reason_codes = ["ALL_CHECKS_PASSED"]
```

### Block 5 — Branch
- `status == "FAIL"` → **Review: return to vendor**
- `status == "ABSTAIN"` → **Review: human review**
- `status == "PASS"` → **Review: auto-clear sign-off**

### Block 6 — Auto-fill the standard form (Chat / Section block or template)
Title: **Vendor Compliance Clearance Form**; ID `VCC-<as_of YYYYMMDD>-<6-char hash>` (e.g. `VCC-20261220-031626`).

| Form field | Source |
|---|---|
| Vendor Legal Name | `business_registration.entity_name` |
| Registration No. / Date of Registration | `business_registration.registration_no` / `registered_on` |
| Safety Certificate No. / Standard / Valid Until | `safety_certificate.*` |
| Insurance Policy No. / Insurer / Coverage Limit / Insurance Valid Until | `insurance_coi.*` |
| Undertaking Signed / Undertaking Date | `undertaking.signed` (Yes/No) / `date_signed` |
| Clearance Status | `FAIL → REJECTED — RETURN TO VENDOR` · `ABSTAIN → REFERRED TO HUMAN REVIEW` · `PASS → APPROVED — AUTO-CLEARED (pending reviewer sign-off)` |
| Reason Codes / Checked On | `reason_codes` / `as_of` |
| Reviewer / Signature / Date | blank — filled by the Review block |

Missing/unreadable values render as `— (missing)` or `(unreadable — not guessed)` — never a guess.

### Block 7 — Review steps (person, free)
- **PASS branch:** "Confirm the auto-filled form and approve." One click → `APPROVED`.
- **ABSTAIN branch:** show reason codes and the fields that could not be confirmed. Reviewer may (a) approve after checking the
  physical copy, (b) enter the correct value for a field (e.g. `term_months = 12`) which **re-runs the Check rules**, or
  (c) reject / request documents. Record `reviewer`, `note`, `corrections`, and `machine_decision → decision_after_corrections → final_decision`.
- **FAIL branch:** show the failed rule(s) and evidence (expected vs actual). Reviewer may override with a mandatory note — the audit
  record keeps both the machine decision and the override.

---

## 3. Mapping: prototype ↔ Playground

| Prototype (this repo) | Playground block | Evidence / test |
|---|---|---|
| `app/engine/classify.py` | `Classify` (Patram) | TC-11 tax invoice classified `invoice` → `WRONG_DOCUMENT` |
| `app/engine/extract.py` + `playbooks.py` field specs | `Extract` / `Parse` (Patram) | TC-01/TC-05 extraction incl. `30 June 2027`, `USD 1.25 Million` |
| `app/engine/validate.py` (`validate_vendor_compliance`) | Check / code steps | TC-02, TC-06, TC-07, TC-08, TC-09, TC-10 |
| `aggregate_decision()` | Branch | FAIL > ABSTAIN > PASS (TC-12 + TC-07 precedence covered by unit test) |
| `app/engine/formfill.py` | Chat / Section template | Clearance form in UI + `GET /api/cases/{id}/form?format=markdown` |
| `POST /api/cases/{id}/review` + `app/store.py` | `Review` steps | human approval, corrections → re-validation, audit log |
| `data/test-cases.json` (15 cases) | Playground test cases | `docs/RESULTS.md`: 15/15 exact match |

---

## 4. Test pack for the Playground run

1. Upload the per-case PDFs from `data/test-pdfs/TC-XX/` (generated by `python3 scripts/export_pdfs.py`; manifest in `data/test-pdfs/manifest.json`).
   Each PDF is 1 page, synthetic, and states the header `[SYNTHETIC SAMPLE — NOT A REAL DOCUMENT — FOR TESTING ONLY]`.
2. For ABSTAIN cases TC-12–TC-14 the value region is **covered by a grey occluding box** in the PDF (no readable text underneath).
   TC-15 prints the date in a **faded 55% grey** to simulate a low-confidence read — if the Playground Extract block does not expose
   confidence, record TC-15's Playground outcome honestly (it may PASS there) and keep the local reference result alongside.
3. Check date **2026-12-20** for every case. Record for each case: `actual_decision`, `actual_reason_codes`, pass/fail vs `expected`.
4. Expected outcomes (pre-written in `data/test-cases.json`):

| Case | Scenario | Expected | Expected reason codes |
|---|---|---|---|
| TC-01 | Clean baseline | PASS | `ALL_CHECKS_PASSED` |
| TC-02 | Certificate valid on the check date (inclusive) | PASS | `ALL_CHECKS_PASSED` |
| TC-03 | Entity name cosmetic variants | PASS | `ALL_CHECKS_PASSED` |
| TC-04 | Coverage exactly USD 1,000,000 + covering letter | PASS | `ALL_CHECKS_PASSED` |
| TC-05 | Mixed date/money formats | PASS | `ALL_CHECKS_PASSED` |
| TC-06 | Expired 1-Day Trap (Valid Until 2026-12-19) | FAIL | `CERT_EXPIRED` |
| TC-07 | Coverage USD 500,000 < USD 1,000,000 | FAIL | `COVERAGE_BELOW_MINIMUM` |
| TC-08 | Insured name "Component" vs "Components" | FAIL | `ENTITY_NAME_MISMATCH` |
| TC-09 | Undertaking signature blank | FAIL | `MISSING_SIGNATURE` |
| TC-10 | Undertaking not submitted | FAIL | `MISSING_DOCUMENT` |
| TC-11 | Tax invoice uploaded instead of safety certificate | FAIL | `MISSING_DOCUMENT`, `WRONG_DOCUMENT` |
| TC-12 | Safety certificate Valid Until blurred | ABSTAIN | `UNREADABLE_VALID_UNTIL` |
| TC-13 | Undertaking signature illegible | ABSTAIN | `ILLEGIBLE_SIGNATURE` |
| TC-14 | COI coverage limit occluded by stamp | ABSTAIN | `UNREADABLE_COVERAGE_LIMIT` |
| TC-15 | Valid Until read at OCR confidence 0.62 | ABSTAIN | `LOW_CONFIDENCE_VALID_UNTIL` |

---

## 5. Definition of done for the Playground build (remaining work)

- [ ] BharatGen Playground login (Google or email one-time code; tick the 18+ / training-terms box; 1,000 free credits; request 10,000 for Track 1 if needed).
- [ ] Build the 7 blocks above with the 4 document schemas + 8 Check rules + 3 Review branches.
- [ ] Run all 15 cases on the exported PDFs; record actual vs expected (target: 15/15 as in the reference run).
- [ ] **Download / Share → Copy as JSON** → save as `workflow/patram_workflow.json` and commit (with the results table in `docs/RESULTS_PLAYGROUND.md`).
- [ ] Re-record the 3-minute demo video showing the Playground workflow on 3 representative cases (clean / expired 1-day / blurred) if the submission asks for the Playground UI; the local prototype demo script is in `docs/SUBMISSION.md`.
- [ ] Export `docs/SUBMISSION.md` section 8 to a 2-page PDF — done: `docs/Patram_Track1_Writeup.pdf` (`python3 scripts/export_writeup_pdf.py`).
- [ ] Register and submit on HackerEarth (`he-bharatgen-patram-2026`; closes **2026-12-28 23:59 IST = 2026-12-29 03:29 KST**; team size 1–4; free; no country restriction stated) — **needs 문규님 approval**.
