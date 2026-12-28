> **⏹ 2026-12-28 20:20 KST 제출 완료 — 이 문서의 ⏳ 표시는 12-25 시점 상태입니다.** 실제 제출: HackerEarth Published(팀 63783d3) · Playground 라이브 실행 15/15(`docs/RESULTS_PLAYGROUND.md`) · workflow JSON `playground/patram_workflow.json` · 영상 `playground/Patram_Track1_Demo.mp4` · repo https://github.com/antjs2109-make/patram-autopilot

# 최종 제출팩 — BharatGen Patram Innovision Hackathon · Track 1 「Paperwork on autopilot」 (`he-bharatgen-patram-2026`)

> **프로젝트:** Paperwork Autopilot — *Vendor Compliance & Safety Certificate Gatekeeper* (인도 제조사 벤더의 분기별 안전·보험 증빙 4문서를 Patram 1.5로 읽고 8개 규칙으로 검사해 자동 통과·반려·사람 검토로 보내는 워크플로)
> **기준 시각:** 2026-12-25 02:30 KST · **로컬 정본:** `work/patram-autopilot/` (git base `f092e8a` + 본 최종팩 로컬 커밋 · working tree clean · **원격 없음 = push 없음**)
> **공식 재확인 (12-24 23:03~23:05 KST, 비로그인 읽기):** 마감 **2026-12-29(화) 03:29 KST** (= 12-28 23:59 IST) · **D-4** · 팀 1–4인 · 무료 · “Everyone welcome. Beginners included.” · 등록 **825명 / 755팀** · 상금 공식 사이트 **₹2,00,000** (HackerEarth Prizes 블록은 ₹600,000 표기 불일치 유지 → 공식 사이트 기준) · 페이지 변동 없음.
> **하지 않은 것:** BharatGen Playground 로그인(18+·학습 이용 동의 체크·reCAPTCHA) · 워크플로우 빌드/Export · HackerEarth 가입·등록·제출 · 3분 영상 촬영 · 공개 GitHub push · 이메일 · `work/phase2/entries.json` 수정.
> **이 문서 하나로:** 오늘 게이트 → 제출물 5종 체크리스트 → **HackerEarth 제출 폼 복붙 원고** → **Playground 동의·reCAPTCHA 체크리스트** → 3분 영상 9컷 → 한계·미확인.

---

## 0. 한눈에 보기

| 항목 | 값 |
| --- | --- |
| 원장 ID | `he-bharatgen-patram-2026` |
| 대회 | BharatGen Patram Innovision Hackathon — Track 1 **Paperwork on autopilot** · HackerEarth 호스팅 |
| 마감 | **2026-12-29(화) 03:29 KST** (12-28 23:59 IST) · 12-25 02:30 기준 **4일 0시간 59분 (D-4)** |
| 상금 | **₹2,00,000** — Grand ₹1,00,000 1팀 + Top 5 Most Innovative ₹10,000×5 + Top 5 Most Well Executed ₹10,000×5 (공식 사이트 기준) |
| 자격·팀 | “Everyone welcome” · 1–4인(개인 참가 가능) · 무료 · 18세 이상(HackerEarth ToS) · 국가 제한 문구 없음 |
| Track 1 필수 제출물 | ① **워크플로우 JSON** (Playground Download / Share→Copy as JSON) ② **≥15 합성·공개 테스트케이스** (실행 전 기대결과 기록) ③ **결과표** ④ **≤3분 영상** ⑤ **≤2페이지 write-up** |
| 심사 (100점) | Evaluation quality 25 · Results 25 · Use of Patram 1.5 20 · Problem and impact 15 · Demo and documentation 15 — “organisers import the workflow and run its test cases. **Non-reproducible results receive no Results points.**” |
| 오늘 게이트 | `pytest` **96 passed**(비E2E; E2E 1건 포함 97 passed는 12-23) · `run_eval.py` **15/15 exact match** · `secret_scan.py` **44 files · 13 rules · 0 findings** · write-up PDF **1페이지** · 합성 PDF **60개/15케이스** |
| 이번에 완성 | `docs/SUBMISSION_FINAL.md`(본 문서) |
| **남은 블로커 1줄** | **BharatGen Playground 로그인(18세 이상·“업로드물이 모델 학습에 사용” 동의 체크 + reCAPTCHA — 문규님 본인) → 워크플로우 JSON Export · 3분 영상 → HackerEarth 가입·제출** |

---

## 1. 오늘 게이트 (2026-12-25 02:20~02:25 KST, 로컬 · `work/patram-autopilot/`)

| 검사 | 명령 | 결과 |
| --- | --- | --- |
| 테스트 (브라우저 E2E 제외) | `python3 -m pytest tests --ignore=tests/test_e2e_playwright.py -q` | **96 passed**, 1 warning in 0.94 s — 전체 **97 passed**(E2E 1건 포함, 12-23 실측 11.77 s) |
| 평가 | `python3 scripts/run_eval.py` | **15/15 exact match** — PASS 5 · FAIL 6 · ABSTAIN 4 · decision 100% · reason-code 100% (출력표 재생성 후 원복: 타임스탬프만 변경) |
| 시크릿·PII 스캔 | `python3 scripts/secret_scan.py` | **44 files · 13 rules · 0 findings · PASS** |
| Write-up PDF | `docs/Patram_Track1_Writeup.pdf` | **1페이지 · ~598단어** (≤2페이지 한도) — 12-23 실측, 변경 없음 |
| 합성 테스트 PDF | `data/test-pdfs/` | **60 PDF / 15 케이스 폴더** + `manifest.json` — 각 PDF에 `[SYNTHETIC SAMPLE — NOT A REAL DOCUMENT — FOR TESTING ONLY]` |
| git | `git log -1 --oneline` / `git status --short` | base **`f092e8a`** + 본 문서 커밋 · **working tree clean** · remote 없음(push 없음) |

> 코드·평가 데이터 변경 없음. 이번 최종팩은 `docs/SUBMISSION_FINAL.md` 추가와 `README.md` 안내 한 줄 뿐이다.

---

## 2. 제출물 5종 체크리스트 (Track 1 필수)

| # | 제출물 | 상태 | 파일/경로 |
| --- | --- | --- | --- |
| 1 | 워크플로우 JSON (Download / Share→Copy as JSON) | ⏳ **미생성 — Playground 로그인 필요** | 목표 `workflow/patram_workflow.json` · 빌드는 `docs/PATRAM_PLAYGROUND_BLUEPRINT.md` 7블록 그대로 |
| 2 | ≥15 테스트케이스 + 사전 기대결과 | ✅ **완비** | `data/test-cases.json` (15건, expected 선기록) · 업로드용 `data/test-pdfs/TC-01 … TC-15/` (60 PDF) + `manifest.json` |
| 3 | 결과표 | ✅ **완비** | `docs/RESULTS.md` · `results/eval_report.json` (15/15) · Playground 실행 후 `docs/RESULTS_PLAYGROUND.md`에 실제값 기록(신규) |
| 4 | ≤3분 데모 영상 | ⏳ **미촬영** | 9컷 대본 `docs/SUBMISSION.md` §7 · 0:00–3:00 (2:50–2:55에 끝내기 권장) |
| 5 | ≤2페이지 write-up | ✅ **완비 (1페이지)** | `docs/Patram_Track1_Writeup.pdf` (~598단어) · 텍스트는 `docs/SUBMISSION.md` §8 |

- 체크 날짜(`as_of`): **2026-12-20** — 15케이스 공통.
- Playground 추정 소모: 4 모델 스텝/팩 ≈ 20크레딧 × 15 ≈ **300크레딧** (신규 계정 1,000 · Track 1 지원팀 경유 10,000 요청 가능 · 모델 스텝 5 · **Check/Review 무료** · 스텝당 8페이지 · 워크플로우는 브라우저에만 저장 → 자주 Download).

---

## 3. HackerEarth 제출 폼 복붙 원고 (그대로 붙여넣기)

> 폼 칸 이름·글자 수·용량 한도는 **로그인 후에만 보인다**(미확인). 아래는 어떤 칸이 와도 쓸 수 있게 준비한 영문 원문이다.
> **이메일 평문은 넣지 않는다** — `python3 scripts/secret_scan.py`가 이메일 패턴을 차단하므로 문서에 적지 않았다. 폼의 이메일 칸에는 **HackerEarth에 가입한 본인 계정 이메일**을 직접 입력한다.

| 폼 칸 (예상/공통) | 붙여넣을 값 |
| --- | --- |
| Track | `Track 1 — Paperwork on autopilot` |
| Submission title / Project name | `Paperwork Autopilot — Vendor Compliance & Safety Certificate Gatekeeper` |
| Team | `Mungyu (문규) — solo, 1 member` |
| Contact email | ⟨HackerEarth 가입 계정 이메일 — 직접 입력⟩ |
| Check date (`as_of`) | `2026-12-20` |
| Demo video link (≤3:00) | ⟨유튜브 일부 공개 링크 — 촬영 후⟩ |
| Workflow JSON (첨부) | ⟨`workflow/patram_workflow.json` — Playground Export 후⟩ |
| Write-up (첨부) | `docs/Patram_Track1_Writeup.pdf` |
| Test cases (첨부) | `data/test-cases.json` + `data/test-pdfs/` (60 PDF, 15케이스 폴더) + `manifest.json` |
| Results table (첨부) | `docs/RESULTS.md` (+ `results/eval_report.json`) |
| Repository link (있으면) | 없음 — 로컬 git `f092e8a`, 원격 없음 (Track 1은 공개 repo 불필요) |

### 3-1. 프로젝트명

```
Paperwork Autopilot — Vendor Compliance & Safety Certificate Gatekeeper
```

### 3-2. 한 줄 피치 (One-line pitch)

```
Quarterly vendor-compliance clearance: Patram 1.5 reads four vendor documents, eight rules check them, and every case routes to auto-clear, reject, or human review with a reason code.
```

### 3-3. 3문장 피치 (Short description / About)

```
Every quarter, a clerk in an Indian manufacturing office re-reads four vendor papers — business registration, safety certificate, insurance certificate, signed undertaking — types the same twelve fields into a form, compares dates and names by hand, and decides. Vendor Compliance & Safety Certificate Gatekeeper does that reading with Patram 1.5, checks eight explicit rules, fills the clearance form, and routes every case to auto-clear, reject, or human review with a reason code. We prove it on 15 synthetic document cases (5 clean, 6 problem, 4 unreadable) with expected outcomes written before running, and it matches 15/15 exactly — including a certificate that expired one day before the check date and a scan whose expiry date is blurred (it abstains instead of guessing).
```

### 3-4. 템플릿 차별 문장 (해당 칸이 있을 때만)

```
It is not the Playground's vendor-onboarding template (that registers a new supplier once); this gate re-checks an existing vendor's certificates every quarter.
```

### 3-5. Technology / tags

```
Patram 1.5 (BharatGen Playground: Classify, Split, Extract, Parse, Check, Review), OCR 3.0 prompts, document AI, human-in-the-loop, FastAPI, Playwright
```

### 3-6. Long description / write-up 원문 (≤2페이지 · `docs/Patram_Track1_Writeup.pdf`와 같은 내용)

```
**Paperwork Autopilot — Vendor Compliance & Safety Certificate Gatekeeper**
*Track 1: Paperwork on autopilot*

**Problem.** Medium and large Indian manufacturers clear every vendor's compliance papers on a quarterly cycle. A clerk reads four documents — the vendor's UDYAM (India's MSME) business registration, occupational safety certificate, certificate of insurance and a signed undertaking — retypes twelve fields into a form, compares dates, coverage and legal names by hand, and decides. The errors that hurt are small and mechanical: a safety certificate that expired yesterday, a $500,000 policy against a $1,000,000 requirement, an insured name that differs by one letter, an unsigned undertaking, or a tax invoice filed where the safety certificate belongs. A blurred scan makes it worse: a model that guesses the expiry date converts a missing value into a wrong approval.

**Approach.** We built the process as a four-stage workflow and kept each stage with the party that does it best. It is not the Playground's vendor-onboarding template (that registers a new supplier once); this gate re-checks an existing vendor's certificates every quarter. Patram 1.5 reads the pages (Classify and Extract/Parse blocks): it sorts each page into one of the four document types and pulls the typed fields. Deterministic Check rules do the arithmetic and the cross-document comparison: validity dates against the check date (inclusive boundary), coverage against the USD 1,000,000 minimum, normalised legal names across all four documents, registration-number format, and signature presence. Anything a rule cannot confirm from the reading — a blurred date, an occluded coverage limit, an illegible signature, or a value read below 0.80 confidence — produces **no value at all** and sends the case to a person with a reason code. The branch order is fixed: any hard violation is FAIL; otherwise any uncertainty is ABSTAIN; otherwise PASS. A filled clearance form with per-field provenance and an append-only human-review log close the loop.

**Results.** We wrote 15 synthetic cases — 5 clean, 6 problem, 4 unreadable — and recorded the expected decision and reason codes before running. The cases are deliberately hard: a certificate that expires one day before the check date (TC-06), coverage at half the minimum (TC-07), a one-letter name mismatch (TC-08), a blank signature (TC-09), a missing undertaking (TC-10), a tax invoice in place of the safety certificate (TC-11), and four unreadable/low-confidence scans (TC-12 to TC-15). Several clean cases are boundary cases: a certificate valid on the check date, coverage exactly at the minimum, four cosmetic spellings of the same company, mixed date and money formats. All 15 cases match the pre-written expectations exactly — both the decision and the full set of reason codes (100% / 100%).

**Failures and honest limits.** Our first rule set treated a blank signature and an illegible one the same; we separated them, because an unsigned page is a certainty and a smudged page is not. Name normalisation is rule-based (Private→pvt, Limited→ltd, punctuation removed), not fuzzy, so it absorbs cosmetic variants without hiding a real mismatch. The local reference engine reads page text; the page-image reading itself is Patram 1.5's job in the Playground, so the Playground run on the exported synthetic PDFs is the next evidence to collect. We have not yet tested instructions hidden inside a document, packs longer than eight pages, or mixed Hindi/English pages. An insurance policy written in INR rather than USD is not converted: the coverage rule sends it to a human reviewer (`COVERAGE_CURRENCY_REVIEW`).

**Next steps.** Run the workflow in the Playground on the 15 PDFs and publish the workflow JSON; add a second-opinion pass (whole page vs cropped value) and treat disagreement as abstention; defend against in-document instructions; extend the rule pack to renewal reminders and more certificate types.
```

---

## 4. BharatGen Playground — 동의·reCAPTCHA 체크리스트 (로그인은 문규님 본인만)

> **왜 여기까지인가:** `playground.bharatgen.com/vision/studio/build`는 **`/login`으로 리다이렉트**된다. 체크박스는 “업로드한 것이 모델 학습에 사용된다”는 **법적 동의**이고, reCAPTCHA·계정 생성·1회용 코드 수신은 본인만 할 수 있다 — 대신 체크·로그인하지 않았다.

### 4-1. 로그인 화면에서 일어나는 일 (12-24 23:0x 실측)

| 항목 | 화면 값 |
| --- | --- |
| 주소 | <https://playground.bharatgen.com/vision/studio/build> → <https://playground.bharatgen.com/login?next=%2Fvision%2Fstudio%2Fbuild> |
| 문구 | “Sign in — **New here? An account is created automatically.**” |
| 로그인 수단 | **Continue with Google** 또는 **Email address → Continue with email**(1회용 코드) |
| 필수 체크박스 (원문) | “**I'm 18 or older, and I agree to the Terms of service and Privacy policy, including that what I upload is used to train BharatGen's models.**” |
| 체크 전 | Google 버튼·이메일 칸 **비활성** (“Tick the box first”) |
| 봇 차단 | **reCAPTCHA** 있음 |

### 4-2. 체크박스를 누르기 전에 알아야 할 것 — Playground ToS (v1.0, 2026-11-25)

- **18세 이상** — 만 18세 미만 가입 불가.
- **계정 1인 1개** — “don't open more than one account to get more credits”.
- **업로드물·모델 응답에 대한 라이선스:** 전 세계·로열티 프리·비독점·**영구** 라이선스로 BharatGen 모델 학습·테스트·개선에 사용. 인도 자체 클러스터에서 처리, 오픈 웨이트로 공개될 수 있음, **학습 후 삭제 불가**.
- **업로드 금지:** 실제 신분증(Aadhaar·PAN·여권 등)·은행·세금·의료 기록·**비공개 기밀 사업문서**. “**Sample, dummy and public documents are ideal**”.
- 봇/스크래퍼 금지 · 사람 확인 없는 중대한 결정의 유일 근거로 답변 사용 금지(우리의 HITL 게이트와 정합).
- → 우리가 올리는 것은 전부 합성 문서다: `data/test-pdfs/` 60개 PDF, 각 페이지 상단에 `[SYNTHETIC SAMPLE — NOT A REAL DOCUMENT — FOR TESTING ONLY]` 표기, 실제 인물·회사·번호 없음.

### 4-3. 실행 체크리스트 (위에서 아래로)

- [ ] **본인 확인**: 1996년생(만 29세) — 18+ 충족.
- [ ] `https://playground.bharatgen.com/vision/studio/build` 열기 → 로그인 리다이렉트 확인.
- [ ] 체크박스 문구(18+ · ToS/Privacy · **업로드물 학습 이용**)를 읽고 직접 체크 — “Tick the box first”.
- [ ] reCAPTCHA 통과 → **Continue with Google** 또는 **이메일 1회용 코드**로 로그인 (계정 자동 생성 · **1인 1계정**).
- [ ] 로그인 후 크레딧 확인(신규 **1,000**). 부족하면 Track 1 지원팀 경유 **10,000 크레딧** 요청(이벤트 페이지 주석).
- [ ] `docs/PATRAM_PLAYGROUND_BLUEPRINT.md`의 7블록 순서대로 워크플로우 빌드: Input → Split → **Classify(Patram)** → **Extract/Parse(Patram)** → **Check 8룰** → Branch(FAIL/ABSTAIN/PASS) → Form(Vendor Compliance Clearance Form) → **Review 3갈래**. 체크 날짜 리터럴 **2026-12-20**.
- [ ] `data/test-pdfs/TC-01 … TC-15/` 15케이스를 실행하고 실제 결정·사유코드를 `docs/RESULTS_PLAYGROUND.md`에 솔직히 기록. (TC-15는 Playground가 confidence를 노출하지 않으면 PASS로 나올 수 있음 → 로컬 기준 결과 병기)
- [ ] **Download / Share → Copy as JSON** → `workflow/patram_workflow.json` 저장 (브라우저에만 저장되므로 자주 다운로드).
- [ ] (영상) `docs/SUBMISSION.md` §7 9컷 대본으로 ≤3:00 화면 녹화 → YouTube 일부 공개 링크.
- [ ] HackerEarth **가입 → Register now(무료)** → §3 복붙 원고로 **마감 2026-12-29 03:29 KST 전** 제출: 워크플로우 JSON · 테스트케이스+기대결과+결과표 · 영상 · `Patram_Track1_Writeup.pdf`.

### 4-4. 3분 데모 영상 9컷 (요약 — 전문 `docs/SUBMISSION.md` §7)

| 시간 | 화면 | 핵심 |
| --- | --- | --- |
| 0:00–0:12 | 랜딩 · “keyless · deterministic” | Track 1 벤더 컴플라이언스 클리어런스 소개 |
| 0:12–0:25 | 시드 1 **Clean Pack** 클릭 | 합성 4문서 팩 로드 |
| 0:25–0:50 | 케이스 뷰 PASS · 4단계 · 문서카드(23필드) | Classify·Extract → Check 8룰 → 폼 |
| 0:50–1:05 | 룰 표 + 클리어런스 폼 | 기대 vs 실제 값 |
| 1:05–1:25 | Stage 4 사람 승인 “A. Sharma (Compliance)” | append-only 감사 로그 |
| 1:25–1:45 | 시드 2 **Amount Trap** | ₹48,380 vs ₹45,000 → FAIL `AMOUNT_MISMATCH` |
| 1:45–2:10 | 시드 3 **Blurred Scan** | ABSTAIN `UNREADABLE_TERM` · `ILLEGIBLE_SIGNATURE` — 추측 안 함 |
| 2:10–2:35 | 보정 2건 → PASS + 승인 | 기계·사람 결정 모두 감사 기록 |
| 2:35–2:50 | Evaluation 탭 15/15 | 사전 기대 15건 전부 일치 |
| 2:50–3:00 | 결과표 클로즈 | “built to say 'I don't know' when the page is unclear” |

---

## 5. 검증된 것 / 검증하지 못한 것

| 구분 | 내용 |
| --- | --- |
| 검증됨 (오늘) | pytest 96 passed(비E2E) · `run_eval.py` **15/15 exact match** · `secret_scan.py` **44 files · 13 rules · 0 findings** · git clean · 문서 내 이메일/PII 0건 |
| 검증됨 (12-23 감사) | 전체 97 passed(E2E 포함) · 새 클론 재현 96+E2E 1 · 라이브 API 스모크 · write-up PDF 1페이지·~598단어 · 합성 PDF 60개+manifest · `compileall` OK |
| 검증되지 않음 | **Playground에서의 실제 빌드·15케이스 실행·워크플로우 JSON** (로그인 필요) · 3분 영상 · HackerEarth 제출 폼의 칸·글자 수·용량 한도(로그인 후 확인) |
| 미확인 리스크 1 | **해외(한국) 상금 수령 방법·세금·통화** — 페이지·T&C·FAQ에 문구 없음. HackerEarth support 문의 메일은 초안만(미발송·승인 사항 — 문서에는 주소 평문을 남기지 않음) |
| 미확인 리스크 2 | Playground 템플릿 18개 중 로그인 전에는 2개(Invoice approval · Vendor onboarding)만 보임 → 나머지와의 완전 중복 검증 불가. “vendor onboarding”(신규 공급사 1회 등록)과는 다르다는 문장을 write-up·피치에 명시 |
| 미확인 리스크 3 | TC-15(저신뢰 0.62)는 Playground가 confidence를 노출하지 않으면 PASS로 나올 수 있음 → 결과표에 로컬 기준과 병기 |
| 미확인 리스크 4 | HackerEarth Prizes 블록의 ₹600,000 표기 ↔ 공식 사이트 ₹2,00,000 불일치 → **₹2,00,000 기준**으로 기대값 산정 |
| 금지/주의 | 실제 신분증·은행·세금·의료·기밀 문서 업로드 금지 → 합성 PDF 60개만. AI 규정: “Patram must do the document reading”, “Safe data only”, “Never train on a benchmark's test data”. AI 사용 공개 의무 문구는 없음 |

---

## 6. 출처

- 이벤트: <https://bharatgen.hackerearth.com/> · <https://www.hackerearth.com/community/challenges/hackathon/bharatgen-hackathon-2026/>
- Playground: <https://playground.bharatgen.com/vision/studio/build> (→ `/login`) · ToS <https://bharatgen.com/terms-of-service/> (v1.0, 2026-11-25)
- 감사·재확인: `work/phase2/packs/bharatgen-patram-audit.md` (12-23 정밀 감사) · `urgent_d4_d5_20261224.md` §1 (12-24 23:0x 재확인)
- 로컬 정본: `README.md` · `docs/SUBMISSION.md` · `docs/PATRAM_PLAYGROUND_BLUEPRINT.md` · `docs/RESULTS.md` · `docs/Patram_Track1_Writeup.pdf` · `data/test-cases.json` · `data/test-pdfs/manifest.json`
