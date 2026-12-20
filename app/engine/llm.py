"""Optional LLM assist (bring-your-own key).

The deterministic parser/rule engine is the default and works with no API key.
When PAPERWORK_LLM_PROVIDER and PAPERWORK_LLM_API_KEY are set, the LLM is asked to
fill only the fields the deterministic extractor could not confirm (missing /
unreadable / low-confidence). Its answers still pass through the same typed parser
and the same rule engine, so an LLM can never bypass a Check rule.

Security: the key is read from the environment at call time, sent only in the
Authorization header, and never logged or returned in API responses.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from .models import FIELD_LOW_CONFIDENCE, FIELD_MISSING, FIELD_OK, FIELD_UNREADABLE, DocumentResult
from .playbooks import DOC_KINDS, DocKindSpec


@dataclass
class LLMSettings:
    provider: str
    api_key: str | None
    model: str
    base_url: str

    @property
    def configured(self) -> bool:
        return bool(self.api_key)


def load_settings() -> LLMSettings:
    provider = os.environ.get("PAPERWORK_LLM_PROVIDER", "").strip().lower() or "openai-compatible"
    api_key = os.environ.get("PAPERWORK_LLM_API_KEY", "").strip() or None
    model = os.environ.get("PAPERWORK_LLM_MODEL", "gpt-4o-mini").strip()
    base_url = os.environ.get("PAPERWORK_LLM_BASE_URL", "https://api.openai.com/v1").strip().rstrip("/")
    return LLMSettings(provider=provider, api_key=api_key, model=model, base_url=base_url)


def llm_enabled() -> bool:
    env_provider = os.environ.get("PAPERWORK_LLM_PROVIDER", "").strip()
    return bool(env_provider and os.environ.get("PAPERWORK_LLM_API_KEY", "").strip())


def _post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 20) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - fixed provider endpoint from env
        return json.loads(resp.read().decode("utf-8"))


def call_llm(settings: LLMSettings, prompt: str, timeout: int = 20) -> str:
    """Call the configured chat model and return its text content. Raises on any failure."""
    if not settings.api_key:
        raise RuntimeError("LLM key not configured")
    if settings.provider == "anthropic":
        body = {
            "model": settings.model,
            "max_tokens": 1024,
            "messages": [{"role": "user", "content": prompt}],
        }
        resp = _post_json(
            f"{settings.base_url}/messages",
            body,
            {"x-api-key": settings.api_key, "anthropic-version": "2023-06-01"},
            timeout,
        )
        blocks = resp.get("content") or []
        return "".join(b.get("text", "") for b in blocks if isinstance(b, dict))
    # OpenAI-compatible chat completions (OpenAI, Azure-compatible gateways, local vLLM, ...)
    body = {
        "model": settings.model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": "You extract fields from documents and reply with JSON only."},
            {"role": "user", "content": prompt},
        ],
    }
    resp = _post_json(
        f"{settings.base_url}/chat/completions",
        body,
        {"Authorization": f"Bearer {settings.api_key}"},
        timeout,
    )
    choices = resp.get("choices") or []
    if not choices:
        raise ValueError("LLM response has no choices")
    return str(choices[0].get("message", {}).get("content", ""))


def build_extraction_prompt(doc: DocumentResult, spec: DocKindSpec, keys: list[str], text: str = "") -> str:
    fields = [f for f in spec.fields if f.key in keys]
    schema_lines = "\n".join(f'- "{f.key}" ({f.label}, type: {f.parser})' for f in fields)
    raw_text = "\n".join(
        f"[{f.label}] {f.raw or '(not found)'}" for f in doc.fields.values()
    )
    excerpt = (text or "").strip()[:4000]
    return (
        "Read the document excerpt below and return a single JSON object.\n"
        "Only include the requested keys. If a value is not clearly readable, return null for it.\n"
        f"Requested keys:\n{schema_lines}\n\n"
        "Reply with JSON of the form {\"<key>\": {\"value\": \"...\", \"confidence\": 0.0-1.0}}.\n\n"
        f"Document: {doc.name} (classified as {doc.kind})\n"
        f"Extracted field rows:\n{raw_text}\n\n"
        f"Document excerpt:\n{excerpt}\n"
    )


def _parse_llm_json(text: str) -> dict[str, Any] | None:
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        if t.lower().startswith("json"):
            t = t[4:]
        t = t.strip()
    start, end = t.find("{"), t.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        parsed = json.loads(t[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def assist_document(doc: DocumentResult, spec: DocKindSpec, text: str = "") -> tuple[bool, str]:
    """Try to fill non-OK fields with the LLM. Returns (used_llm, note)."""
    gaps = [k for k, fv in doc.fields.items() if fv.status in (FIELD_MISSING, FIELD_UNREADABLE, FIELD_LOW_CONFIDENCE)]
    if not gaps:
        return False, ""
    if not llm_enabled():
        return False, ""
    from .extract import evaluate_value  # local import avoids a cycle

    settings = load_settings()
    try:
        content = call_llm(settings, build_extraction_prompt(doc, spec, gaps, text))
    except Exception as exc:  # noqa: BLE001 - any failure falls back to deterministic mode
        return False, f"LLM assist unavailable for '{doc.name}' — deterministic result kept ({type(exc).__name__})"
    parsed = _parse_llm_json(content)
    if not parsed:
        return False, f"LLM assist returned no usable JSON for '{doc.name}' — deterministic result kept"
    filled = 0
    for key in gaps:
        item = parsed.get(key)
        if item is None:
            continue
        if isinstance(item, dict):
            value = item.get("value")
            conf = item.get("confidence", 0.85)
        else:
            value, conf = item, 0.85
        if value is None:
            continue
        fspec = next((f for f in spec.fields if f.key == key), None)
        if fspec is None:
            continue
        try:
            conf_f = float(conf)
        except (TypeError, ValueError):
            conf_f = 0.85
        new_fv = evaluate_value(
            fspec, {"value": value, "confidence": conf_f}, doc_id=doc.doc_id, doc_kind=doc.kind,
            snippet="llm assist", source="llm", force_confidence=conf_f,
        )
        if new_fv.status == FIELD_OK:
            doc.fields[key] = new_fv
            filled += 1
    doc.notes.append(f"LLM assist filled {filled} of {len(gaps)} unresolved field(s)")
    return True, f"LLM assist filled {filled}/{len(gaps)} unresolved field(s) on '{doc.name}'"


def known_kind_spec(kind: str) -> DocKindSpec | None:
    return DOC_KINDS.get(kind)
