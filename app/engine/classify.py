"""Document type classification from explicit keyword evidence (deterministic)."""

from __future__ import annotations

from .playbooks import DOC_KINDS

CLASSIFY_THRESHOLD = 3.0


def classify_text(text: str) -> tuple[str, float, str]:
    """Classify a document by weighted keyword evidence. Returns (kind, confidence, reason)."""
    lower = (text or "").lower()
    scored: list[tuple[float, str, list[str]]] = []
    for kind, spec in DOC_KINDS.items():
        matched = [phrase for phrase, _w in spec.keywords if phrase in lower]
        score = sum(w for phrase, w in spec.keywords if phrase in lower)
        scored.append((score, kind, matched))

    scored.sort(key=lambda item: (-item[0], item[1]))
    best_score, best_kind, best_hits = scored[0]
    second_score = scored[1][0] if len(scored) > 1 else 0.0

    if best_score < CLASSIFY_THRESHOLD:
        return "other", 0.0, f"no document type reached threshold {CLASSIFY_THRESHOLD} (best: {best_kind} {best_score:.1f})"

    confidence = round(min(0.99, 0.55 + best_score / 25.0), 2)
    reason = (
        f"matched {len(best_hits)} keyword(s) [{', '.join(best_hits)}] "
        f"score {best_score:.1f} (next: {scored[1][1] if len(scored) > 1 else 'none'} {second_score:.1f})"
    )
    return best_kind, confidence, reason


def classify_fields(field_keys: list[str]) -> tuple[str, float, str]:
    """Classify a JSON-field document by which kind's field schema it matches best."""
    keys = {k.strip().lower() for k in field_keys}
    scored: list[tuple[int, str]] = []
    for kind, spec in DOC_KINDS.items():
        spec_keys = set()
        for f in spec.fields:
            spec_keys.add(f.key.lower())
            spec_keys.update(a.lower() for a in f.aliases)
        overlap = len(keys & spec_keys)
        scored.append((overlap, kind))
    scored.sort(key=lambda item: (-item[0], item[1]))
    best_overlap, best_kind = scored[0]
    second = scored[1][0] if len(scored) > 1 else 0
    if best_overlap < 2:
        return "other", 0.0, f"too few field keys matched a known schema (best: {best_kind} {best_overlap})"
    confidence = round(min(0.95, 0.5 + best_overlap / 10.0), 2)
    return best_kind, confidence, f"{best_overlap} field key(s) matched the {best_kind} schema (next: {second})"
