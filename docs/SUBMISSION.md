# Patram Innovision Hackathon — Track 1: Paperwork on autopilot

**Project:** Paperwork Autopilot — *Vendor Compliance & Safety Certificate Gatekeeper*
**Team:** 문규 (Mungyu) · **Scenario status:** built and run live in the BharatGen Playground (Patram 1.5) — 15/15 cases match (`docs/RESULTS_PLAYGROUND.md`); workflow JSON `playground/patram_workflow.json`; HackerEarth submission `submitted`
**Official deadline (re-checked 2026-12-22 and 2026-12-23):** 2026-12-28 23:59 IST = 2026-12-29 03:29 KST · Team size 1–4 · free entry · no country/residency restriction stated on the event page ("Everyone welcome").

---

## 1. Three-sentence pitch

Every quarter, a clerk in an Indian manufacturing office re-reads four vendor papers — business registration, safety certificate, insurance certificate, signed undertaking — types the same twelve fields into a form, compares dates and names by hand, and decides. *Vendor Compliance & Safety Certificate Gatekeeper* does that reading with Patram 1.5, checks eight explicit rules, fills the clearance form, and routes every case to **auto-clear, reject, or human review** with a reason code. We prove it on **15 synthetic document cases (5 clean, 6 problem, 4 unreadable)** with expected outcomes written before running, and it matches **15/15 exactly** — including a certificate that expired **one day** before the check date and a scan whose expiry date is blurred (it abstains instead of guessing).

## 2. Problem and impact

In government, school and business offices, paperwork still flows through a person: read the document, type the fields, compare against other papers, decide. In vendor compliance this repeats every quarter for every vendor, and it is exactly where a keyword-matching or "summarise this PDF" shortcut fails:

| What goes wrong in real life | Why naive automation misses it | How the workflow catches it | Test case |
|---|---|---|---|
| Safety certificate expired **yesterday**; everything else is spotless | Model sees "Valid Until" text and passes the document | `R-EXP-01` compares the parsed date with the check date (inclusive boundary); **1-day expiry → FAIL** | TC-06 |
| Insurance coverage limit is half of the policy minimum | Amount is present, so it "looks fine" | `R-COI-01` numeric check ≥ USD 1,000,000 | TC-07 |
| Legal name differs by **one letter** between certificate and insurance (`Component` vs `Components`) | Each document is read in isolation | `R-NAME-01` normalises and compares the entity name across all four documents | TC-08 |
| Undertaking signature line is blank | "Undertaking received" is enough for a checklist bot | `R-SIGN-01` blank → FAIL; **illegible** → ABSTAIN | TC-09, TC-13 |
| A vendor uploads a tax invoice where the safety certificate belongs | Wrong document is filed under the right name | `R-DOC-02` classifies every page; foreign type → `WRONG_DOCUMENT` + `MISSING_DOCUMENT` | TC-11 |
| A blurred photocopy hides the expiry date or coverage limit | Hallucinating a value is worse than no answer | unreadable → **ABSTAIN** with reason code, never guessed | TC-12, TC-14 |
| OCR returns the expiry date with 0.62 confidence | Treated as truth | confidence `< 0.80` → **ABSTAIN** | TC-15 |

**Who benefits:** procurement/compliance clerks (no re-keying, no missed expiries), vendors (instant, specific reason codes instead of email ping-pong), and auditors (every field keeps its source and every decision is in an append-only log).

**Why Patram 1.5 fits:** Patram reads a page as an image (no separate OCR), pulls typed fields, and — critically for this process — **can abstain** when an answer is missing, unreadable or unclear. That abstention is the third branch of our workflow: `PASS → auto-clear`, `FAIL → return to vendor`, `ABSTAIN → human review`.

## 3. Approach — which step does what

> Question from the track: *Which steps should Patram do, which should rules check, and where should a person decide?*

| Stage | Who does it | What happens | Prototype implementation (this repo) |
|---|---|---|---|
| 0. Intake / split | Playground `Split` (scanned pack → documents) | One uploaded compliance pack is split into its 4 pages/documents | `data/seeds.json` 3 one-click packs; text or JSON upload (`POST /api/cases/raw`) |
| 1. **Classify** | **Patram** `Classify` block | Each page → `business_registration` · `safety_certificate` · `insurance_coi` · `undertaking` (else `other`/foreign) | `app/engine/classify.py` (weighted keyword evidence; declared type wins) |
| 2. **Extract** | **Patram** `Extract` / `Parse` blocks | Fields per type (entity name, registration no., Valid Until, Coverage Limit, signature, NO etc.) with confidence | `app/engine/extract.py` + 8 doc-kind field schemas in `playbooks.py` |
| 3. **Check** | **Rules** (deterministic, free) | 8 rules; cross-document comparisons; date arithmetic; thresholds | `app/engine/validate.py` |
| 4. **Branch** | Workflow branches | FAIL / ABSTAIN / PASS → reason codes | `aggregate_decision()` — FAIL > ABSTAIN > PASS |
| 5. **Auto-fill** | Template | *Vendor Compliance Clearance Form* with field provenance | `app/engine/formfill.py` (JSON + Markdown) |
| 6. **Review** | **Person** (Playground `Review`) | Reviewer approves / rejects / requests documents, can correct a field → validation re-runs; audit log | `POST /api/cases/{id}/review`, `app/store.py` audit JSONL |

**Rules (Vendor Compliance playbook, 8 checks):**

| Rule | Check | Pass condition | Fail reason code | Abstain reason codes |
|---|---|---|---|---|
| `R-DOC-01` | Required documents present | all 4 kinds found | `MISSING_DOCUMENT` | — |
| `R-DOC-02` | Accepted document types | no document from another process | `WRONG_DOCUMENT` | — |
| `R-EXP-01` | Safety certificate validity | `Valid Until ≥ as_of` (inclusive) | `CERT_EXPIRED` | `UNREADABLE_VALID_UNTIL`, `LOW_CONFIDENCE_VALID_UNTIL` |
| `R-EXP-02` | Insurance validity | `Policy End ≥ as_of` | `INSURANCE_EXPIRED` | `UNREADABLE_INSURANCE_VALID_UNTIL`, `LOW_CONFIDENCE_INSURANCE_VALID_UNTIL` |
| `R-COI-01` | Coverage limit | `≥ USD 1,000,000` | `COVERAGE_BELOW_MINIMUM` | `UNREADABLE_COVERAGE_LIMIT`, `LOW_CONFIDENCE_COVERAGE_LIMIT`, `COVERAGE_CURRENCY_REVIEW` |
| `R-NAME-01` | Entity name consistency | normalised names equal across 4 docs | `ENTITY_NAME_MISMATCH` | `UNREADABLE_ENTITY_NAME`, `LOW_CONFIDENCE_ENTITY_NAME` |
| `R-REG-01` | Registration number | `UDYAM-XX-00-000000` format | `INVALID_REGISTRATION_NO` | `UNREADABLE_REGISTRATION_NO`, `LOW_CONFIDENCE_REGISTRATION_NO` |
| `R-SIGN-01` | Undertaking signature | signature present | `MISSING_SIGNATURE` | `ILLEGIBLE_SIGNATURE`, `LOW_CONFIDENCE_SIGNATURE` |

**Decision policy:** any FAIL → **FAIL**; else any ABSTAIN → **ABSTAIN**; else **PASS**. A blank required field is a hard failure (the document is plainly incomplete); a value that exists on the page but cannot be read or is low-confidence is an abstention (the engine never guesses). Check date for the test suite: **2026-12-20**.

**Is this one of the 18 templates?** No. The Playground templates include KYC, loan sanction, invoice approval and vendor onboarding; vendor *compliance certificate cross-verification* is not among them — vendor *onboarding* registers a new supplier once, whereas this gate re-checks an existing vendor's safety certificate, insurance and undertaking every quarter. (The repo also ships `expense-claim` and `contract-intake` playbooks for demo breadth only — they are **not** the Track 1 submission scenario.)

## 4. Test design and results

- **15 test cases**, 100% synthetic English documents (`data/test-cases.json`), each with **expected decision and reason codes written before running**, plus a rationale.
- **Distribution 5 PASS / 6 FAIL / 4 ABSTAIN** (33% / 40% / 27%): hard traps and abstentions are 67% of the set on purpose, so a pass-biased model cannot score well.
- A case counts as correct only if **both** the decision **and** the exact set of reason codes match.

| | PASS | FAIL | ABSTAIN |
|---|---|---|---|
| Expected | 5 | 6 | 4 |
| Actual | 5 | 6 | 4 |
| Correct | **5/5** | **6/6** | **4/4** |

**Result: 15/15 exact match — decision accuracy 100%, reason-code exact match 100%.**

Full table: [`docs/RESULTS.md`](RESULTS.md) (generated by `python3 scripts/run_eval.py`; machine-readable copy in `results/eval_report.json`).

**PASS cases include boundaries, not just easy ones:** certificate valid *on* the check date (inclusive, TC-02), coverage *equal to* the USD 1.0M minimum with an extra covering letter that must be ignored (TC-04), names written four cosmetic ways (TC-03), and mixed formats (`30 June 2027`, `March 31, 2027`, `01-Dec-2026`, `USD 1.25 Million`, TC-05).

**ABSTAIN rule (explicit, so grading is unambiguous):** a value that is masked/blurred/occluded (`confidence 0`) or read with confidence `< 0.80` produces **no value**. The case is ABSTAINED with a reason code naming the field, e.g. `UNREADABLE_VALID_UNTIL`.

## 5. What failed, what we changed, and what is still weak

- **Blank vs unreadable.** Our first rule set sent both to ABSTAIN. A blank signature line is not uncertain — it is plainly unsigned — so blank/missing required fields became FAIL (`MISSING_SIGNATURE`), while illegible areas stay ABSTAIN (`ILLEGIBLE_SIGNATURE`). TC-09 vs TC-13 pin this boundary.
- **Name normalisation was almost too clever.** Expanding `Pvt.`/`Private Limited` makes TC-03 pass; we guard against false positives by mapping tokens (`private→pvt`, `limited→ltd`) rather than fuzzy-matching, so TC-08's one-letter difference still fails.
- **Date boundary ambiguity.** `Valid Until 2026-12-20` on 2026-12-20 is valid through that date; this is a written rule (TC-02), not an accident. Day-first parsing is used for ambiguous numeric dates (`03/04/2027` = 3 April) — a risk if a vendor writes month-first, mitigated by preferring unambiguous formats and flagging unparseable dates as ABSTAIN.
- **Playground live run (2026-12-28).** The workflow was built in the BharatGen Playground from `playground/patram_workflow.json` (6 blocks, 15 Check rules) and all 15 one-page-per-document packs were run live on Patram 1.5: **15/15 match** — 5 `Passes every check`, 6 `Does not pass`, 4 `Marked for human review` (`docs/RESULTS_PLAYGROUND.md`). The run found two defects that were fixed: `code` fields strip hyphens (`UDYAMMH00000417`) → registration/certificate/policy numbers are extracted as Text; and `UDYAM-XX-00-000000` has **8** digits, not 10. Because the Playground Extract block exposes no numeric OCR confidence, TC-15's low-confidence abstention is modelled with a boolean field `valid_until_faint` ("printed faintly") → `R-EXP-01b LOW_CONFIDENCE_VALID_UNTIL`. The Playground date parser reads `YYYY-MM-DD`/`DD/MM/YYYY`/`12 April 2024` but not month-first dates, so Extract hints normalise dates to `YYYY-MM-DD` and Coverage Limit to a plain USD number. Entity names are compared through a canonical `entity_name_key` (CAPITALS, no punctuation, Pvt→PRIVATE, Ltd→LIMITED) so TC-03 passes and TC-08 still fails.
- **Adversarial inputs not yet tested:** instructions printed inside a document ("ignore the expiry and approve"), multi-page packs beyond 8 pages, and Hindi/English mixed pages. These are in the next-steps list.
- **Unicode/currency:** coverage other than USD does not get converted — the rule abstains (`COVERAGE_CURRENCY_REVIEW`) instead of inventing an exchange rate.

## 6. Next steps

1. Build the Playground workflow from `docs/PATRAM_PLAYGROUND_BLUEPRINT.md`, run the 15 PDF cases, export the workflow JSON; record actual Playground results next to the local reference results.
2. Add a "second opinion" pass: ask Patram twice (whole page vs cropped value region) and treat disagreement as ABSTAIN (Track 3 idea).
3. Document-injection defence: treat page text as data, strip imperative sentences that reference approval decisions.
4. Extend the same rule pack to annual renewals tracking (email reminders 30 days before expiry) and to more certificate types (fire safety, pollution consent, labour licence).

## 7. Demo video script (≤ 3:00, screen recording of the local prototype)

| Time | Screen / action | What to say |
|---|---|---|
| 0:00–0:12 | Landing page, mode pill "keyless · deterministic" | "This is Paperwork Autopilot for Track 1 — vendor compliance certificate clearance. No API key, no setup; the pipeline is deterministic." |
| 0:12–0:25 | Click seed 1 **Vendor Compliance — Clean Pack** | "One click loads a synthetic four-document vendor pack: registration, safety certificate, insurance certificate and signed undertaking." |
| 0:25–0:50 | Case view: PASS banner, 4 stage cards, document cards with extracted fields | "Stage one classified and read all four documents — 23 fields, with confidences. Stage two ran eight Check rules: all pass. Stage three filled the Vendor Compliance Clearance Form." |
| 0:50–1:05 | Scroll to check table and form | "Every rule shows expected and actual — expiry date 2027-06-30, coverage two million dollars, names matching across all four documents." |
| 1:05–1:25 | Stage 4: approve as reviewer "A. Sharma (Compliance)" | "A person signs off. The approval, who did it and when, goes into the append-only audit log." |
| 1:25–1:45 | Intake → seed 2 **Invoice + Receipt — Amount Trap** | "Seed two shows a different playbook — invoice 48,380 rupees against a receipt for 45,000. Rule R-AMT-01 catches the 3,380 shortfall; status FAIL, reason AMOUNT_MISMATCH." |
| 1:45–2:10 | Intake → seed 3 **Application + Contract — Blurred Scan** | "Seed three is the important one. The contract term is blurred and the buyer signature is illegible. The system does **not** guess: status ABSTAIN, reason codes UNREADABLE_TERM and ILLEGIBLE_SIGNATURE, queued for a person." |
| 2:10–2:35 | Fill two correction inputs (`contract.term_months = 12`, `contract.signed_by_buyer = /s/ S. Rao`), approve | "The reviewer corrects the two fields; validation re-runs and flips to PASS; both the machine decision and the human decision stay in the audit record." |
| 2:35–2:50 | Evaluation tab → **Run 15 test cases** → 15/15 | "The evidence: fifteen synthetic cases — five clean, six problems, four unreadable — expected outcomes written before running. Fifteen exact matches, decisions and reason codes." |
| 2:50–3:00 | Close on the table | "Deterministic, reproducible, and built to say 'I don't know' when the page is unclear." |

## 8. Write-up (≤ 2 pages — ready to print to PDF)

**Paperwork Autopilot — Vendor Compliance & Safety Certificate Gatekeeper**
*Track 1: Paperwork on autopilot*

**Problem.** Medium and large Indian manufacturers clear every vendor's compliance papers on a quarterly cycle. A clerk reads four documents — the vendor's UDYAM (India's MSME) business registration, occupational safety certificate, certificate of insurance and a signed undertaking — retypes twelve fields into a form, compares dates, coverage and legal names by hand, and decides. The errors that hurt are small and mechanical: a safety certificate that expired yesterday, a $500,000 policy against a $1,000,000 requirement, an insured name that differs by one letter, an unsigned undertaking, or a tax invoice filed where the safety certificate belongs. A blurred scan makes it worse: a model that guesses the expiry date converts a missing value into a wrong approval.

**Approach.** We built the process as a four-stage workflow and kept each stage with the party that does it best. It is not the Playground's vendor-onboarding template (that registers a new supplier once); this gate re-checks an existing vendor's certificates every quarter. Patram 1.5 reads the pages — Split (one page per document), a For-each with Classify and Extract blocks: each page is sorted into one of the four document types and its typed fields are pulled. Deterministic Check rules do the arithmetic and the cross-document comparison: validity dates against the check date (inclusive boundary), coverage against the USD 1,000,000 minimum, normalised legal names across all four documents, registration-number format, and signature presence. Anything a rule cannot confirm from the reading — a blurred date, an occluded coverage limit, an illegible signature, or a date printed too faintly to trust — produces **no value at all** and sends the case to a person with a reason code. The branch order is fixed: any hard violation is FAIL; otherwise any uncertainty is ABSTAIN; otherwise PASS. A filled clearance form with per-field provenance and an append-only human-review log close the loop.

**Results.** We wrote 15 synthetic cases — 5 clean, 6 problem, 4 unreadable — and recorded the expected decision and reason codes before running: a certificate that expires one day before the check date (TC-06), coverage at half the minimum (TC-07), a one-letter name mismatch (TC-08), a blank signature (TC-09), a missing undertaking (TC-10), a tax invoice in place of the safety certificate (TC-11), four unreadable or faint scans (TC-12 to TC-15), and boundary clean cases (certificate valid on the check date, coverage exactly at the minimum, four spellings of one company, mixed date and money formats). We then built the workflow in the BharatGen Playground — one document block, Split (one page per document), a For-each over Classify and Extract, 15 Check rules, two Review steps — exported its JSON and ran all 15 cases live on Patram 1.5. Every case matched its pre-written expectation: 5 PASS (`Passes every check`), 6 FAIL (`Does not pass`), 4 ABSTAIN (`Marked for human review`), with the expected reason codes. The offline reference engine also scores 15/15.

**Failures and honest limits.** The live run found two defects we fixed: Code-type fields strip hyphens (`UDYAMMH00000417`), so registration numbers are extracted as Text; and `UDYAM-XX-00-000000` has eight digits, not ten. Patram's Extract returns no numeric OCR confidence, so low confidence is modelled by asking whether the date is printed faintly (TC-15 → ABSTAIN with LOW_CONFIDENCE_VALID_UNTIL). Names are compared through a canonical key the Extract block is asked to write (capitals, no punctuation, Pvt→PRIVATE, Ltd→LIMITED), which absorbs TC-03's four spellings but still fails TC-08. We have not yet tested instructions hidden inside a document, packs longer than eight pages, or mixed Hindi/English pages. Coverage in a currency other than USD is not converted — it is flagged for human review.

**Next steps.** Add a second-opinion pass (whole page vs cropped value) and treat disagreement as abstention; defend against in-document instructions; extend the rule pack to renewal reminders and more certificate types.

## 9. Reproducibility

```bash
cd work/patram-autopilot
python3 -m pip install -r requirements.txt
python3 scripts/run_eval.py                     # 15/15 — writes docs/RESULTS.md + results/eval_report.json
python3 scripts/build_playground_packs.py       # 15 one-page-per-document packs -> playground/packs/
python3 scripts/build_playground_workflow.py    # import source of playground/patram_workflow.json
python3 -m uvicorn app.main:app --port 8787     # http://127.0.0.1:8787 (UI: seeds, review, evaluation tab)
python3 -m pytest tests -q                      # 97 passed (incl. 1 Playwright browser E2E)
python3 scripts/secret_scan.py                  # 0 secrets / PII patterns
```

**For organisers (Track 1):** import the workflow JSON exported from the BharatGen Playground — `playground/patram_workflow.json` (6 blocks, 15 Check rules, exported by Download; live run record in `docs/RESULTS_PLAYGROUND.md`) — upload `playground/packs/TC-XX_pack.pdf` and run. Expected outcomes are in `data/test-cases.json → expected`; the reference results table is `docs/RESULTS.md`, the Playground live table is `docs/RESULTS_PLAYGROUND.md`. The check date is `2026-12-20` for every case (literal `checked_on` in the Check block).

## 10. Submission checklist

| Item | Status |
|---|---|
| Working prototype + keyless deterministic engine + HITL audit | ✅ local (`work/patram-autopilot`) |
| ≥15 synthetic test cases with pre-written expectations | ✅ `data/test-cases.json` (15) |
| Results table | ✅ `docs/RESULTS.md` (15/15) |
| Synthetic test PDFs for Playground upload | ✅ `data/test-pdfs/` (+ `manifest.json`) |
| Playground workflow blueprint (block-by-block prompts) | ✅ `docs/PATRAM_PLAYGROUND_BLUEPRINT.md` |
| Playground workflow JSON (Download / Copy as JSON) | ✅ `playground/patram_workflow.json` (live run 2026-12-28, 15/15) |
| Demo video ≤ 3 min | ✅ `playground/Patram_Track1_Demo.mp4` (script section 7) |
| **Write-up ≤ 2 pages** | ✅ `docs/Patram_Track1_Writeup.pdf` (1 page, inside the 2-page limit; rendered from section 8 by `python3 scripts/export_writeup_pdf.py`) |
| HackerEarth registration + final submission | ✅ registered (team `63783d3`) and submitted before the deadline 2026-12-28 23:59 IST = 2026-12-29 03:29 KST |
