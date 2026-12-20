"""Browser E2E test: real uvicorn server + Playwright Chromium (headless).

Covers: 3 one-click seed packs (PASS / FAIL / ABSTAIN), human review with corrections,
audit log entries, the 15-case evaluation view, the cases list and JSON upload.
Screenshots are written to docs/screenshots/ as demo evidence.
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SCREEN_DIR = ROOT / "docs" / "screenshots"
# Chromium system libraries (libnspr4, libnss3, ...) staged in this workspace (not part of the repo).
CHROMIUM_LIB_DIR = Path("/workspace/.local/aptlibs/root/usr/lib/x86_64-linux-gnu")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


@pytest.fixture(scope="module")
def server():
    port = _free_port()
    env = dict(os.environ)
    env["PAPERWORK_AUDIT_LOG"] = str(ROOT / "var" / "e2e-audit-log.jsonl")
    env.pop("PAPERWORK_LLM_PROVIDER", None)
    env.pop("PAPERWORK_LLM_API_KEY", None)
    (ROOT / "var").mkdir(exist_ok=True)
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(ROOT), env=env,
    )
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 30
    ready = False
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(base + "/api/health", timeout=1) as r:  # noqa: S310 - localhost
                if r.status == 200:
                    ready = True
                    break
        except Exception:  # noqa: BLE001
            time.sleep(0.25)
    if not ready:
        proc.terminate()
        raise RuntimeError("uvicorn did not start in time")
    yield base
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()


@pytest.fixture(scope="module")
def browser():
    if CHROMIUM_LIB_DIR.exists():
        cur = os.environ.get("LD_LIBRARY_PATH", "")
        os.environ["LD_LIBRARY_PATH"] = str(CHROMIUM_LIB_DIR) + (":" + cur if cur else "")
    last_err: Exception | None = None
    with sync_playwright() as p:
        for attempt in range(4):
            try:
                b = p.chromium.launch(headless=True)
                break
            except Exception as exc:  # noqa: BLE001 - transient sandbox resource limits
                last_err = exc
                time.sleep(2 + attempt * 2)
        else:
            raise RuntimeError(f"Chromium could not be launched: {last_err}")
        yield b
        b.close()


def _shot(page, name: str) -> None:
    """Hide the toast, scroll to the top and let the fade-in finish, then capture the full page."""
    page.evaluate(
        "() => { const el = document.getElementById('toast'); if (el) el.hidden = true; window.scrollTo(0, 0); }"
    )
    page.wait_for_timeout(300)
    page.screenshot(path=str(SCREEN_DIR / name), full_page=True)


def test_full_browser_flow(server, browser):
    SCREEN_DIR.mkdir(parents=True, exist_ok=True)
    page = browser.new_page(viewport={"width": 1360, "height": 900})
    page.goto(server, wait_until="networkidle")

    # Landing: mode pill, 3 seed cards
    expect(page.get_by_test_id("mode-pill")).to_contain_text("deterministic")
    expect(page.get_by_test_id("seed-grid").locator("article")).to_have_count(3)

    # 1) Clean vendor pack → PASS
    page.get_by_test_id("run-seed-clean-vendor").click()
    expect(page.get_by_test_id("decision-banner")).to_have_attribute("data-decision", "PASS")
    expect(page.get_by_test_id("decision-text")).to_have_text("PASS")
    expect(page.get_by_test_id("reason-codes")).to_contain_text("ALL_CHECKS_PASSED")
    expect(page.get_by_test_id("doc-card")).to_have_count(4)
    expect(page.get_by_test_id("check-row")).to_have_count(8)
    expect(page.locator('[data-testid="check-row"][data-status="fail"]')).to_have_count(0)
    expect(page.get_by_test_id("form-title")).to_have_text("Vendor Compliance Clearance Form")
    expect(page.get_by_test_id("stepper").locator(".stage")).to_have_count(4)
    expect(page.get_by_test_id("audit-item")).to_have_count(2)
    _shot(page, "01_vendor_clean_pass.png")

    # 2) Human review on the PASS case
    page.get_by_test_id("review-action").select_option("approve")
    page.get_by_test_id("reviewer-name").fill("A. Sharma (Compliance)")
    page.get_by_test_id("review-note").fill("Documents match originals; cleared for Q4 onboarding.")
    page.get_by_test_id("review-submit").click()
    expect(page.get_by_test_id("review-record")).to_be_visible()
    expect(page.get_by_test_id("human-outcome")).to_have_text("APPROVED")
    expect(page.get_by_test_id("audit-item")).to_have_count(3)
    expect(page.locator('[data-testid="audit-item"][data-event="HUMAN_REVIEW"]')).to_have_count(1)
    _shot(page, "02_vendor_human_approval.png")

    # 3) Invoice + receipt trap → FAIL
    page.get_by_test_id("tab-intake").click()
    page.get_by_test_id("run-seed-expense-trap").click()
    expect(page.get_by_test_id("decision-banner")).to_have_attribute("data-decision", "FAIL")
    expect(page.get_by_test_id("reason-codes")).to_contain_text("AMOUNT_MISMATCH")
    expect(page.get_by_test_id("decision-summary")).to_contain_text("₹48,380")
    _shot(page, "03_expense_amount_mismatch.png")

    # 4) Blurred contract → ABSTAIN → correct fields + approve
    page.get_by_test_id("tab-intake").click()
    page.get_by_test_id("run-seed-contract-abstain").click()
    expect(page.get_by_test_id("decision-banner")).to_have_attribute("data-decision", "ABSTAIN")
    expect(page.get_by_test_id("reason-codes")).to_contain_text("UNREADABLE_TERM")
    expect(page.get_by_test_id("reason-codes")).to_contain_text("ILLEGIBLE_SIGNATURE")
    expect(page.locator('[data-testid="check-row"][data-status="abstain"]')).to_have_count(2)
    _shot(page, "04_contract_abstain_human_review.png")

    page.get_by_test_id("correction-path").fill("contract.term_months")
    page.get_by_test_id("correction-value").fill("12")
    page.get_by_test_id("add-correction").click()
    page.get_by_test_id("correction-path").fill("contract.signed_by_buyer")
    page.get_by_test_id("correction-value").fill("/s/ S. Rao")
    page.get_by_test_id("add-correction").click()
    expect(page.get_by_test_id("correction-list").locator("li")).to_have_count(2)

    page.get_by_test_id("review-action").select_option("approve")
    page.get_by_test_id("reviewer-name").fill("A. Sharma (Compliance)")
    page.get_by_test_id("review-note").fill("Verified the physical contract: term 12 months, buyer signature present.")
    page.get_by_test_id("review-submit").click()
    expect(page.get_by_test_id("review-record")).to_be_visible()
    expect(page.get_by_test_id("human-outcome")).to_have_text("APPROVED")
    expect(page.get_by_test_id("review-record")).to_contain_text("after corrections: PASS")
    expect(page.locator('[data-testid="audit-item"][data-event="HUMAN_REVIEW"]')).to_have_count(1)
    _shot(page, "05_contract_human_corrections.png")

    # 5) Evaluation tab: 15/15
    page.get_by_test_id("tab-eval").click()
    page.get_by_test_id("run-eval").click()
    expect(page.get_by_test_id("eval-summary")).to_contain_text("15/15")
    expect(page.get_by_test_id("eval-row")).to_have_count(15)
    expect(page.locator('[data-testid="eval-row"][data-ok="true"]')).to_have_count(15)
    _shot(page, "06_evaluation_15_of_15.png")

    # 6) Cases tab lists the 3 cases and opens one
    page.get_by_test_id("tab-cases").click()
    expect(page.get_by_test_id("case-row")).to_have_count(3)
    page.get_by_test_id("case-row").first.locator("button").click()
    expect(page.get_by_test_id("decision-banner")).to_be_visible()

    # 7) JSON pack upload from the intake textarea
    page.get_by_test_id("tab-intake").click()
    page.get_by_test_id("load-json-sample").click()
    expect(page.get_by_test_id("raw-input")).to_have_value(re.compile('"documents"'))
    page.get_by_test_id("raw-run").click()
    expect(page.get_by_test_id("decision-banner")).to_have_attribute("data-decision", "PASS")
    expect(page.get_by_test_id("decision-summary")).to_contain_text("all 8 checks passed")
    _shot(page, "07_json_upload_pass.png")

    page.close()
