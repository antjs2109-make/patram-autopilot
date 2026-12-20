"""Deterministic, dependency-free parsers for dates, money, ints, signatures and entity names.

These parsers are the heart of the keyless demo mode: every value is recognised by
explicit rules so the same input always produces the same output. When a value cannot
be read confidently we return a status instead of guessing (this is what powers the
ABSTAIN / human-review branch).
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

# ---------------------------------------------------------------------------
# Unreadable / blank / confidence markers
# ---------------------------------------------------------------------------

# "I could not read this" markers: masks, blurred blocks, question marks, long asterisks/underscores.
UNREADABLE_RE = re.compile(
    r"\[(?:illegible|blurred|obscured|unreadable|redacted|damaged|unclear|smudged|stamp|watermark)[^\]]*\]"
    r"|█{2,}|▓{2,}|░{2,}|▒{2,}|\?{2,}|\*{3,}|_{3,}",
    re.IGNORECASE,
)

# "This value is explicitly empty" markers: [blank], (unsigned), [missing] ...
BLANK_RE = re.compile(
    r"\[(?:blank|empty|missing|none|not\s+signed|unsigned)\b[^\]]*\]"
    r"|\(\s*(?:blank|empty|unsigned|not\s+signed|missing)\s*\)",
    re.IGNORECASE,
)

# Explicit OCR confidence marker, e.g. "(OCR confidence: 0.62)" or "[conf 0.55]".
CONF_RE = re.compile(
    r"(?:[\(\[]\s*)?(?:ocr\s+)?conf(?:idence)?\s*(?:[:=]|score)?\s*(0\.\d+|1(?:\.0+)?)\s*(?:[\)\]])?",
    re.IGNORECASE,
)

# A value that still carries a question mark where a digit/letter belongs (e.g. "2027-0?-30").
AMBIGUOUS_CHAR_RE = re.compile(r"[A-Za-z0-9?]*\?[A-Za-z0-9?]*")

CONFIDENCE_THRESHOLD = 0.80
CLEAN_CONFIDENCE = 0.95

_MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

_CURRENCY_PATTERNS = (
    ("USD", re.compile(r"(?:us\$|usd|\$)", re.IGNORECASE)),
    ("INR", re.compile(r"(?:₹|inr|rs\.?|rupees)", re.IGNORECASE)),
)

_MULTIPLIERS = {
    "thousand": 1e3, "k": 1e3,
    "million": 1e6, "mn": 1e6, "m": 1e6,
    "lakh": 1e5, "lakhs": 1e5, "lac": 1e5,
    "crore": 1e7, "crores": 1e7, "cr": 1e7,
}

_NUMBER_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)")
_AFTER_MULT_RE = re.compile(r"^\s*(thousand|million|lakhs?|crores?|mn|cr|[km])\b", re.IGNORECASE)


def strip_confidence(raw: str) -> tuple[str, float | None]:
    """Remove an explicit OCR-confidence marker from a value. Returns (text, confidence)."""
    marker_conf: float | None = None
    m = CONF_RE.search(raw)
    if m:
        try:
            marker_conf = float(m.group(1))
        except ValueError:
            marker_conf = None
        raw = (raw[: m.start()] + " " + raw[m.end():]).strip()
    return raw.strip(), marker_conf


def is_blank(raw: str | None) -> bool:
    if raw is None:
        return True
    t = raw.strip().strip(".,;:-–— ")
    if not t:
        return True
    if BLANK_RE.search(t):
        return True
    return t.lower() in {"n/a", "na", "nil", "none", "-", "--", "—"}


def is_unreadable(raw: str | None) -> bool:
    return bool(raw) and bool(UNREADABLE_RE.search(raw or ""))


def has_ambiguous_chars(raw: str | None) -> bool:
    if not raw or "?" not in raw:
        return False
    # Ignore a normal trailing question mark on a sentence; look for '?' embedded in a token.
    return any("?" in tok and len(tok) > 1 for tok in raw.split())


# ---------------------------------------------------------------------------
# Dates (day-first for ambiguous numeric dates, documented in README)
# ---------------------------------------------------------------------------

_ISO_RE = re.compile(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b")
_NUM_RE = re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4})\b")
_DMY_RE = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s-]+([A-Za-z]{3,9})\.?,?[\s-]+(\d{4})\b")
_MDY_RE = re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b")


def parse_date(text: str | None) -> date | None:
    """Parse a date from text. Returns None when no valid calendar date can be recognised."""
    if not text:
        return None
    s = text.strip()

    m = _ISO_RE.search(s)
    if m:
        return _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    m = _NUM_RE.search(s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        # Day-first by default (Indian/European convention); a value > 12 disambiguates.
        if a > 12 and b <= 12:
            day, month = a, b
        elif b > 12 and a <= 12:
            month, day = a, b
        else:
            day, month = a, b
        return _safe_date(y, month, day)

    m = _DMY_RE.search(s)
    if m:
        month = _MONTHS.get(m.group(2).lower())
        if month:
            return _safe_date(int(m.group(3)), month, int(m.group(1)))

    m = _MDY_RE.search(s)
    if m:
        month = _MONTHS.get(m.group(1).lower())
        if month:
            return _safe_date(int(m.group(3)), month, int(m.group(2)))

    return None


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Money
# ---------------------------------------------------------------------------


def parse_money(text: str | None) -> dict[str, Any] | None:
    """Parse a money amount. Returns {'amount': float, 'currency': 'USD'|'INR'|None} or None."""
    if not text:
        return None
    s = text.strip()

    currency: str | None = None
    # Currency symbol/prefix first, then suffix (e.g. "1,000,000 USD").
    for code, pattern in _CURRENCY_PATTERNS:
        if pattern.search(s):
            currency = code
            break

    m = _NUMBER_RE.search(s)
    if not m:
        return None
    try:
        amount = float(m.group(1).replace(",", ""))
    except ValueError:
        return None

    mult_match = _AFTER_MULT_RE.match(s[m.end():])
    if mult_match:
        word = mult_match.group(1).lower()
        amount *= _MULTIPLIERS.get(word, 1.0)

    return {"amount": round(amount, 2), "currency": currency}


def format_money(money: dict[str, Any] | None) -> str:
    if not money:
        return "—"
    cur = money.get("currency")
    symbol = {"USD": "$", "INR": "₹"}.get(cur or "", "")
    amount = money.get("amount", 0)
    try:
        return f"{symbol}{amount:,.0f}" if float(amount).is_integer() else f"{symbol}{amount:,.2f}"
    except (TypeError, ValueError):
        return str(amount)


# ---------------------------------------------------------------------------
# Integers (e.g. "Term: 12 months", "Payment Terms: Net 45 days")
# ---------------------------------------------------------------------------

_INT_RE = re.compile(r"-?\d[\d,]*")


def parse_int(text: str | None) -> int | None:
    if not text:
        return None
    m = _INT_RE.search(text)
    if not m:
        return None
    try:
        return int(m.group(0).replace(",", ""))
    except ValueError:
        return None


# ---------------------------------------------------------------------------
# Signature / stamp
# ---------------------------------------------------------------------------

_UNSIGNED_WORDS = (
    "unsigned", "not signed", "no signature", "not signed yet", "signature pending", "blank", "pending",
)
_SIGNED_WORDS = (
    "/s/", "signed", "signature applied", "digitally signed", "handwritten", "e-sign",
)


def parse_signature(text: str | None) -> bool | None:
    """Return True if a signature is present, False if explicitly absent, None if unclear."""
    if not text:
        return None
    t = text.strip().lower()
    if any(w in t for w in _UNSIGNED_WORDS):
        return False
    if any(w in t for w in _SIGNED_WORDS):
        return True
    # Any remaining non-trivial text on a Signature line (e.g. a name) counts as a signature.
    letters = re.sub(r"[^a-z]", "", t)
    return len(letters) >= 3


def parse_paid_stamp(text: str | None) -> bool | None:
    if not text:
        return None
    t = text.strip().lower()
    if "unpaid" in t or "not paid" in t or "pending" in t:
        return False
    if "paid" in t or "stamp" in t and "present" in t:
        return True
    if re.sub(r"[^a-z]", "", t) == "":
        return None
    return False


# ---------------------------------------------------------------------------
# Entity-name normalisation
# ---------------------------------------------------------------------------

_NAME_TOKEN_MAP = {
    "private": "pvt",
    "pvt": "pvt",
    "limited": "ltd",
    "ltd": "ltd",
    "incorporated": "inc",
    "inc": "inc",
    "corporation": "corp",
    "corp": "corp",
}


def normalize_entity(name: str | None) -> str:
    """Normalise a company name so cosmetic variants compare equal.

    Examples that normalise to the same string:
      "Suryodaya Precision Components Pvt. Ltd."
      "SURYODAYA PRECISION COMPONENTS PRIVATE LIMITED"
      "Suryodaya Precision Components Pvt Ltd"
    """
    if not name:
        return ""
    s = name.lower()
    s = re.sub(r"[^\w\s]", " ", s)  # punctuation -> space
    s = s.replace("_", " ")
    tokens = [_NAME_TOKEN_MAP.get(tok, tok) for tok in s.split()]
    # Collapse "pvt ltd" duplicates such as "pvt pvt ltd"
    out: list[str] = []
    for tok in tokens:
        if out and tok == out[-1] and tok in {"pvt", "ltd", "inc", "corp"}:
            continue
        out.append(tok)
    return " ".join(out).strip()


def extract_labeled_lines(text: str) -> list[tuple[str, str, str]]:
    """Return (label, value, original_line) for every "Label: value" line."""
    rows: list[tuple[str, str, str]] = []
    for line in text.splitlines():
        raw_line = line.strip()
        if not raw_line:
            continue
        # Strip list bullets / bold markdown.
        cleaned = re.sub(r"^[-*•]\s+", "", raw_line).replace("**", "")
        m = re.match(r"^([A-Za-z][A-Za-z0-9 /&().'\-]{1,48}?)\s*[:：]\s*(.*)$", cleaned)
        if m:
            rows.append((m.group(1).strip(), m.group(2).strip(), raw_line))
    return rows


def norm_label(label: str) -> str:
    s = label.lower().strip()
    s = re.sub(r"\s+", " ", s)
    return s.rstrip(" .:\uff1a").strip()
