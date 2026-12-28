# Paperwork Autopilot — Patram Innovision Hackathon · Track 1 (Paperwork on autopilot)

```bash
cd work/patram-autopilot
python3 -m pip install -r requirements.txt
python3 -m uvicorn app.main:app --port 8787      # → open http://127.0.0.1:8787
```

> **현황 (2026-12-28 갱신)**: **BharatGen Playground 라이브 실행 완료 — 15/15 일치** ([`docs/RESULTS_PLAYGROUND.md`](docs/RESULTS_PLAYGROUND.md)). 워크플로우 JSON [`playground/patram_workflow.json`](playground/patram_workflow.json) · 15개 팩 [`playground/packs/`](playground/packs) · 데모 영상 [`playground/Patram_Track1_Demo.mp4`](playground/Patram_Track1_Demo.mp4) · write-up [`docs/Patram_Track1_Writeup.pdf`](docs/Patram_Track1_Writeup.pdf) (1페이지) · 3분 영상 대본 `docs/SUBMISSION.md` §7.
> 로컬 참조 엔진: 15/15 합성 테스트 케이스 일치, pytest 96건(비E2E) / 97건(E2E 포함), 시크릿 스캔 53파일 0건.
> Playground 실행·HackerEarth 제출 기록은 `docs/RESULTS_PLAYGROUND.md` 와 `docs/SUBMISSION.md` §10 체크리스트 참고.

A working prototype for **Track 1: Paperwork on autopilot** of the *Patram Innovision Hackathon by BharatGen*
(18–28 Dec 2026, HackerEarth, ₹2,00,000 prize pool). Scenario: **Vendor Compliance & Safety Certificate Gatekeeper** —
a quarterly process that is *not* one of the Playground's 18 ready-made templates (KYC, loan sanction, invoice approval, vendor onboarding, …).

**One pipeline, four stages:** ① Classify & Extract → ② Check rules → ③ Auto-fill the standard form → ④ Human review gate (append-only audit log).
It runs **100% keyless**: a deterministic parser + rule engine handles everything. When `PAPERWORK_LLM_PROVIDER` + `PAPERWORK_LLM_API_KEY` are set, an LLM
may *fill unresolved fields only*, and its answers still pass through the same typed parsers and the same Check rules.

![Vendor compliance — clean pack PASS](docs/screenshots/01_vendor_clean_pass.png)

---

## What's in the box

| Area | What it does |
|---|---|
| **Intake** | 3 one-click synthetic seed packs (Vendor Compliance · clean PASS / Invoice+Receipt · amount trap FAIL / Application+Contract · blurred scan ABSTAIN) + paste any document text or JSON pack. JSON accepts `fields` for structured values. |
| **① Classify & Extract** | Weighted keyword classifier over 8 document kinds; field schemas per kind (`Label: value` lines or JSON fields); typed parsers for dates, money (USD/INR, `K`, `Million`, `lakh`, `crore`), ints, signatures and PAID stamps. |
| **② Check rules** | 8 policy rules for Vendor Compliance (expiry, coverage minimum, cross-document entity name, registration-number format, signature, missing/wrong document), 8 for Expense Claim and 8 for Contract Intake. |
| **Never guess** | A value that is `[blurred]` / `[illegible]` / masked / ambiguous (`?`) gets **no value** (`confidence 0`). A value with OCR confidence `< 0.80` is flagged low-confidence. Both route the case to **ABSTAIN → human review** with a reason code. |
| **③ Auto-fill** | Generates the standard approval form (e.g. *Vendor Compliance Clearance Form*, ID `VCC-20261220-XXXXXX`) as structured JSON + Markdown with each field's source document. |
| **④ Human review gate** | Reviewer picks `approve` / `reject` / `request_documents`, adds a note and optional field corrections (`kind.field` → value). Corrections **re-run validation**; machine decision vs human decision are both kept; everything is appended to the audit log (`var/audit-log.jsonl`, also shown in the UI). |
| **Evaluation tab / CLI** | Runs the 15 synthetic Track 1 test cases (5 PASS · 6 FAIL · 4 ABSTAIN) with pre-written expectations and prints exact-match results (`docs/RESULTS.md`). |
| **Synthetic test PDFs** | `python3 scripts/export_pdfs.py` renders the 15 cases into 60 one-page PDFs (`data/test-pdfs/TC-XX/…` + `manifest.json`) for the Playground run; blurred values are drawn as an actual grey occluding box, low-confidence values are faded, blank signatures become an empty line. |
| **Optional LLM assist** | OpenAI-compatible or Anthropic endpoint; fills only missing/unreadable/low-confidence fields; failures fall back to deterministic mode; the API key never appears in prompts, logs or responses. |

## Architecture

```
document text / JSON pack
        │
        ▼
┌─────────────────────────────  app/engine/pipeline.py  ─────────────────────────────┐
│                                                                                    │
│  ① READ (Patram reading layer)                                                      │
│     classify.py  ─ weighted keyword evidence → document kind (or "other")            │
│     extract.py   ─ per-kind field specs → typed value + confidence + status         │
│                    (ok | missing | unreadable | low_confidence)                     │
│     llm.py       ─ optional: fills only non-ok fields (still re-parsed & validated) │
│                                                                                    │
│  ② VALIDATE (Check rules)                                                           │
│     validate.py  ─ vendor-compliance / expense-claim / contract-intake rule sets    │
│                    aggregate: FAIL  >  ABSTAIN  >  PASS                             │
│                                                                                    │
│  ③ AUTO-FILL (standard form)                                                        │
│     formfill.py  ─ layout per playbook → JSON + Markdown form, field provenance     │
│                                                                                    │
│  ④ HUMAN REVIEW GATE                                                                │
│     app/main.py + app/store.py ─ review endpoint, corrections → re-run pipeline,   │
│                                  append-only audit log (JSONL)                      │
└────────────────────────────────────────────────────────────────────────────────────┘
        │
        ▼
  app/static/ (vanilla HTML/CSS/JS, no build step)   ← FastAPI serves UI + JSON API
```

| Module | Responsibility |
|---|---|
| `app/engine/parsers.py` | Unreadable/blank/confidence markers, date · money · int · signature · PAID-stamp parsers, entity-name normalisation, `Label: value` line reader |
| `app/engine/classify.py` | Document type classifier (text keywords / JSON field-schema overlap; uploader-declared type wins) |
| `app/engine/extract.py` | Builds `DocumentResult` with a `FieldValue` per schema field |
| `app/engine/playbooks.py` | Doc-kind schemas, keywords, 3 playbooks & thresholds |
| `app/engine/validate.py` | Rule engine + decision aggregation + summary text |
| `app/engine/formfill.py` | Standard form auto-fill (JSON + Markdown) |
| `app/engine/pipeline.py` | Orchestrator, overrides (human corrections), 4-stage trace |
| `app/engine/llm.py` | Optional key-gated LLM assist (never bypasses rules) |
| `app/engine/evaluation.py` | 15-case runner + Markdown results table |
| `app/store.py` | In-memory cases + append-only audit log (`var/audit-log.jsonl`) |
| `app/main.py` | FastAPI routes + static files |
| `scripts/build_data.py` | Builds `data/test-cases.json`, `data/seeds.json`, `data/sample-json-pack.json` (synthetic docs) |
| `scripts/run_eval.py` | Runs evaluation → `results/eval_report.json`, `docs/RESULTS.md` |
| `scripts/secret_scan.py` | Scans the repo for keys/tokens/Aadhaar/PAN/email/phone patterns |
| `tests/` | 96 unit/integration/API tests + 1 Playwright browser E2E (full flow) |

## Playbooks

| Playbook | Required documents | Example rules |
|---|---|---|
| **`vendor-compliance`** (Track 1 submission scenario) | Business Registration · Occupational Safety Certificate · Certificate of Insurance (COI) · Undertaking | `R-EXP-01` safety cert valid until ≥ check date (inclusive) · `R-EXP-02` insurance valid · `R-COI-01` coverage ≥ USD 1,000,000 · `R-NAME-01` entity name matches across all 4 docs · `R-REG-01` UDYAM-XX-00-000000 format · `R-SIGN-01` undertaking signed · `R-DOC-01` missing document · `R-DOC-02` wrong document type |
| `expense-claim` (extra demo) | Tax Invoice · Cash Receipt | invoice total = amount paid · vendor match · 30-day window · GSTIN format · INR 50,000 cap · PAID stamp |
| `contract-intake` (extra demo) | Registration Application · Service Agreement | entity match · term ≤ 12 months · value match · Net ≤ 45 days · effective date ≥ check date · dual signature |

### Decision policy (documented business rules)

1. **FAIL** if any rule reports a hard violation (expired by even 1 day, coverage shortfall, name mismatch, missing signature, missing/wrong document, invalid ID format).
2. **Else ABSTAIN** if any rule cannot confirm a decision-relevant value: field is blank/missing (FAIL for required fields) vs **unreadable** (blurred/occluded → ABSTAIN) vs **low confidence < 0.80** (ABSTAIN).
3. **Else PASS** — every rule satisfied.
4. `Valid Until == check date` is valid *through that date* (inclusive boundary). `as_of` defaults to `2026-12-20` (override per request or `PAPERWORK_AS_OF`).
5. Ambiguous numeric dates such as `03/04/2027` are read **day-first** (Indian convention); unambiguous formats (`30 June 2027`, `June 30, 2027`, `15-Jan-2027`, ISO) are preferred in the test set.
6. Entity names are compared after normalisation: case, punctuation, `Private`→`pvt`, `Limited`→`ltd`, repeated tokens.

## Evaluation — 15 synthetic Track 1 test cases (`docs/RESULTS.md`)

- **15/15 exact match** — decision accuracy 100%, reason-code exact match 100%.
- Distribution **5 PASS / 6 FAIL / 4 ABSTAIN** (written before running in `data/test-cases.json`).
- Representative traps: **Expired 1-Day Trap** (TC-06), **Coverage below minimum** (TC-07), **Cross-document name mismatch** with one missing letter (TC-08), **Wrong document** = tax invoice instead of safety certificate (TC-11), **Blurred / illegible / occluded** (TC-12–14), **low OCR confidence 0.62** (TC-15).
- Reproduce: `python3 scripts/run_eval.py` → prints the table, writes `results/eval_report.json` and `docs/RESULTS.md`; in the UI: **Evaluation · 15 cases → Run 15 test cases**; API: `POST /api/eval/run`.

## Verification (executed 2026-12-20, re-run 2026-12-22 and 2026-12-23, local)

> Re-run during the 2026-12-23 pre-submission audit (23:01–23:15 KST): `pytest tests -q` → **97 passed** (incl. the Playwright E2E; 96 without it), `scripts/run_eval.py` → **15/15 exact match**, `scripts/secret_scan.py` → **43 files / 13 rules / 0 findings**, `compileall` → OK, 60 PDFs in 15 case folders, `scripts/export_writeup_pdf.py` → 1 page. A fresh clone (`git clone` → tests → E2E) and a live API smoke (3 seeds, review corrections re-validating to PASS, eval, JSON pack) also passed.

| Check | Command | Result |
|---|---|---|
| Unit + integration + API tests | `python3 -m pytest tests --ignore=tests/test_e2e_playwright.py -q` | **96 passed** |
| Evaluation (15 synthetic cases) | `python3 scripts/run_eval.py` | **15/15 exact match** (PASS 5 · FAIL 6 · ABSTAIN 4) |
| Secret / PII scan | `python3 scripts/secret_scan.py` | **PASS — 0 findings** (43 files scanned, 13 rules) |
| Synthetic PDF export | `python3 scripts/export_pdfs.py` | **60 PDFs in 15 case folders** + `manifest.json` |
| Write-up PDF export | `python3 scripts/export_writeup_pdf.py` | **1 page** (≤ 2-page limit), ~598 words |
| Browser E2E (real uvicorn + Playwright Chromium) | `bash scripts/run_e2e.sh` | **1 passed** — 7 screenshots in `docs/screenshots/` |
| Full test suite | `python3 -m pytest tests -q` | **97 passed** |
| Syntax check | `python3 -m compileall -q app scripts tests` | OK |
| Live API smoke | `python3 -m uvicorn app.main:app --port 8787` + `GET /api/health` | `ok: true, mode: keyless-deterministic` |

The E2E test drives the real UI: click seed → assert `PASS` / `FAIL` / `ABSTAIN` banner, reason codes, field table, 8 check rows,
auto-filled form, human review (approve + field corrections re-running validation), audit log entries, the 15/15 evaluation table,
the cases list, and the JSON-pack upload path.

## API quick reference

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/` | Web UI |
| `GET` | `/api/health` | Mode (`keyless-deterministic` / `llm-assisted`), playbooks, default `as_of` |
| `GET` | `/api/playbooks` | Playbook definitions, required docs, rule list |
| `GET` | `/api/seeds` · `POST /api/seeds/{id}` | List / run a one-click seed pack (`clean-vendor`, `expense-trap`, `contract-abstain`) |
| `POST` | `/api/cases` | Run the pipeline on `{playbook_id, as_of?, title?, documents:[{name, text?, type?, fields?}]}` |
| `POST` | `/api/cases/raw` | Same from pasted plain text (one document) or a JSON pack |
| `GET` | `/api/cases` · `/api/cases/{id}` | List summaries / full case (machine + final result, human review, audit) |
| `POST` | `/api/cases/{id}/review` | `{action: approve\|reject\|request_documents, reviewer, note, corrections:{kind.field: value}}` → re-validates, logs audit |
| `GET` | `/api/cases/{id}/form?format=json\|markdown` | Auto-filled form |
| `GET` | `/api/audit-log?case_id=` | Append-only audit entries |
| `POST` | `/api/eval/run` · `GET /api/testcases` | Run / inspect the 15-case evaluation |

## Optional LLM assist (bring your own key)

```bash
export PAPERWORK_LLM_PROVIDER=openai-compatible        # or "anthropic"
export PAPERWORK_LLM_API_KEY=...                       # never logged or returned by the API
export PAPERWORK_LLM_MODEL=gpt-4o-mini                 # any chat model
export PAPERWORK_LLM_BASE_URL=https://api.openai.com/v1
python3 -m uvicorn app.main:app --port 8787            # mode pill switches to "LLM-assisted extraction"
```

The LLM is asked **only** to read fields the deterministic extractor could not confirm (missing / unreadable / low-confidence).
Its reply is parsed by the same typed parsers and evaluated by the same Check rules. Any error → deterministic fallback with a note
in the summary. Unit tests cover fallback, gap-filling, low-confidence rejection and "LLM cannot bypass a rule".

## Data safety

- **100% synthetic English documents** in `data/` — every company, person, authority, policy and ID is fictional
  (`Suryodaya Precision Components Pvt. Ltd.`, `UDYAM-MH-00-000417`, `SYN-GST-0042`, `Kaveri General Insurance Co. (fictional …)`).
- No real Aadhaar / PAN / bank / medical records; documents carry the header `[SYNTHETIC SAMPLE — NOT A REAL DOCUMENT — FOR TESTING ONLY]`.
- `scripts/secret_scan.py` (13 rules incl. Aadhaar-like, PAN-like, e-mail, mobile) reports **0 findings** and runs as a pytest guard.

## Repo layout

```
work/patram-autopilot/
├── README.md  ├── requirements.txt  ├── .gitignore
├── app/            main.py · store.py · engine/ (parsers, classify, extract, playbooks, validate, formfill, pipeline, llm, evaluation, models) · static/ (index.html, app.js, styles.css)
├── data/           test-cases.json (15) · seeds.json (3) · sample-json-pack.json · test-pdfs/ (60 synthetic PDFs + manifest.json)
├── docs/           SUBMISSION_FINAL.md · SUBMISSION.md · RESULTS.md · PATRAM_PLAYGROUND_BLUEPRINT.md · Patram_Track1_Writeup.pdf · screenshots/
├── results/        eval_report.json
├── scripts/        build_data.py · export_pdfs.py · export_writeup_pdf.py · run_eval.py · secret_scan.py · run_e2e.sh
├── tests/          test_parsers · test_extract · test_validate · test_pipeline · test_api · test_secret_scan · test_e2e_playwright
└── var/            runtime audit log (gitignored)
```

## Official requirements check (verified 2026-12-20, re-verified 2026-12-22 and 2026-12-23 on bharatgen.hackerearth.com + the live HackerEarth event page)

- **Track 1 = BharatGen Playground, no code.** Patram blocks (`Classify, Split, Extract, Parse, Chat, Section`) read the documents; `Check` rules compare what they found; `Review` steps bring in a person; branches route each case. ≥15 test cases from synthetic/public documents with **expected outcomes written down before running**; a results table, a ≤3-min video and a ≤2-page write-up. New accounts get 1,000 credits (model step 5, Check/Review free, up to 8 pages per step); workflows are saved only in the browser → **Download JSON**. Never upload real Aadhaar/PAN/bank/medical records.
- **Credits (new, 2026-12-22).** The event page adds: "Track 1 applicants get 10,000 credits and they can request for more also" — arranged through the application team (so the 15-case run is far inside the budget).
- **Deadline and team size (re-checked 2026-12-23).** Hackathon 18–28 Dec 2026; submission closes **28 Dec 2026 23:59 IST = 29 Dec 2026 03:29 KST** (the HackerEarth page header shows "Dec 18 – Dec 29, 2026 · 11:30 PM – 3:29 AM · Asia/Seoul"). Team size **1–4**; free entry. The event page showed **555 registrations / 527 teams** on 2026-12-23 23:03 KST (395 / 375 on 2026-12-22; ~67–71 teams on 12-20). Track wording, deliverables and rubric were unchanged on 12-23.
- **Eligibility (2026-12-22, re-confirmed 2026-12-23).** "Everyone welcome. Beginners included." Neither the event page nor its T&C tab states a country, residency or KYC restriction. The rubric does require "a real user and a real process in India" (Problem and impact, 15 pts) — our UDYAM-registered Pune MSME vendor scenario is built for that. Overseas prize payment terms are not stated on the page → confirm with HackerEarth support (HackerEarth Support) or at registration before counting on the prize.
- **AI / data rules (2026-12-23).** "Patram must do the document reading"; other open models may be part of the pipeline. The BharatGen Playground Terms of Service (v1.0, 25 Nov 2026) require you to be 18+, give BharatGen a worldwide, perpetual licence to use uploads and answers to train its models, and forbid real ID, bank, medical or confidential documents — our 60 PDFs are 100% synthetic and marked as such. Playground sign-in is Google or an email one-time code; an account is created automatically on first sign-in. HackerEarth's own Terms of Service also require users to be 18+.
- **Prize display discrepancy (2026-12-22).** bharatgen.hackerearth.com (and its FAQ) states **₹2,00,000**: ₹1,00,000 grand winner + Top 5 most innovative ₹10,000 each + Top 5 most well executed ₹10,000 each. The HackerEarth event page's Prizes block reads "Total ₹600,000" with three headline amounts (₹1,00,000 / ₹50,000 / ₹50,000) — template-style text that contradicts the FAQ. Plan on ₹2,00,000.
- **Rubric (100):** Evaluation quality 25 · Results 25 · Use of Patram 1.5 20 · Problem and impact 15 · Demo and documentation 15. "Patram must do the document reading"; organisers re-run evaluations/workflow test cases; non-reproducible results get no Results points.
- This repository is the **local, deterministic reference implementation + the 15-case evidence pack** for that workflow. The Playground workflow JSON itself still has to be built in the (login-gated) Playground from the blueprint: **`docs/PATRAM_PLAYGROUND_BLUEPRINT.md`**.

<a id="remaining-submission-steps"></a>

### Remaining submission steps (not done here — need 문규님 approval / account access)

1. **BharatGen Playground** account (or login — Google or email one-time code; tick the 18+ / training-terms box) → build the workflow from `docs/PATRAM_PLAYGROUND_BLUEPRINT.md` with Patram 1.5 blocks → run the 15 cases → **Download / Copy as JSON** → save as `workflow/patram_workflow.json`.
2. **3-minute demo video** (script in `docs/SUBMISSION.md`, section "Demo video script").
3. **2-page write-up** (draft in `docs/SUBMISSION.md`, section "Write-up (≤ 2 pages)").
4. **HackerEarth registration & submission** for `he-bharatgen-patram-2026` (closes 2026-12-28 23:59 IST = 2026-12-29 03:29 KST; team 1–4; free) — workflow JSON, ≥15 test cases + results table, video, write-up (`docs/Patram_Track1_Writeup.pdf`). Also confirm overseas prize payment details with HackerEarth support.
5. Optional: public GitHub push / hosted demo (explicitly **not** done: no external deployment, no account signup, no submission).

## Known limitations (honest notes)

- This prototype reads **page text** (`Label: value` lines) and JSON fields; it does not run OCR on scanned images itself — in the Playground, the **Patram 1.5 blocks** do the page-image reading, and the prototype's status/confidence markers (`[blurred]`, `[illegible]`, `(OCR confidence: 0.62)`) model what Patram emits (Patram can abstain when a value is unclear).
- The extra `expense-claim` and `contract-intake` playbooks are demo breadth only — the Track 1 submission scenario is `vendor-compliance` (not a ready-made Playground template).
- Cases live in memory for the session; the audit log persists as JSONL under `var/` (gitignored). Restarting the server clears the cases list.
- Deterministic parsers cover the formats used in the synthetic set; free-form prose or new layouts would need new field aliases or the optional LLM assist.
- The optional LLM path was verified with mocked responses (unit tests), not against a live provider (no key in this workspace).
- Playground limits (credits, 8 pages per step, 32k context) and the Playground run itself are documented, not exercised here (login-gated; the public sign-in page requires 18+ and consent to uploads being used for model training). Playground outcomes on the 15 synthetic PDFs remain unmeasured.
