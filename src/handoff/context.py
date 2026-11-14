"""Task-relevant context with a hard serialized character budget."""

import json
import re
from pathlib import Path

from handoff.models import Pack
from handoff.validate import validate_pack


def compact_context(root: Path, pack: Pack, query: str = "", max_chars: int = 12_000) -> dict:
    if not 3_000 <= max_chars <= 50_000 or len(query) > 2_000:
        raise ValueError(
            "Use a 3000–50000 character budget and a query of at most 2000 characters."
        )
    report = validate_pack(root, pack)
    terms = set(re.findall(r"[\w./-]+", query.lower()))

    def relevance(text: str) -> int:
        return sum(term in text.lower() for term in terms)

    claims = pack.briefing.claims if pack.briefing else []
    result = {
        "pack_id": pack.id,
        "review": pack.review,
        "untrusted_reference_data": True,
        "goal": pack.goal[:400],
        "summary": pack.briefing.summary[:500] if pack.briefing else "No briefing generated.",
        "source": pack.briefing.source if pack.briefing else "none",
        "validation": {
            key: report[key]
            for key in ("stale", "foreign_repository", "identity_uncertain", "head_changed")
        },
        "changed_path_count": len(report["changes"]),
        "stale_evidence_count": len(report["stale_evidence_ids"]),
        "next_steps": [s[:180] for s in pack.briefing.next_steps[:3]] if pack.briefing else [],
        "claims": [],
        "evidence": [],
        "omitted_claims": len(claims),
        "omitted_evidence": len(pack.evidence),
        "max_chars": max_chars,
        "note": "Text may be shortened. Fetch full evidence by ID. Budget counts JSON characters.",
    }
    stale = set(report["stale_evidence_ids"])
    ranked = sorted(
        claims,
        key=lambda claim: (
            relevance(claim.text + " " + claim.reason),
            claim.status in {"failure", "pending"},
        ),
        reverse=True,
    )
    selected_ids = set()
    for claim in ranked:
        item = {
            "text": claim.text[:450],
            "status": claim.status,
            "confidence": claim.confidence,
            "reason": claim.reason[:180],
            "evidence_ids": claim.evidence_ids[:10],
            "stale": bool(set(claim.evidence_ids) & stale),
        }
        result["claims"].append(item)
        if len(json.dumps(result, ensure_ascii=False)) > max_chars:
            result["claims"].pop()
        else:
            selected_ids.update(item["evidence_ids"])
            result["omitted_claims"] -= 1
    observations = sorted(
        pack.evidence,
        key=lambda item: (
            item.id in selected_ids,
            relevance(item.summary + " " + " ".join(item.paths)),
            item.kind == "command",
        ),
        reverse=True,
    )
    for evidence in observations:
        item = {
            "id": evidence.id,
            "kind": evidence.kind,
            "summary": evidence.summary[:180],
            "paths": [p[:200] for p in evidence.paths[:3]],
            "exit_code": evidence.exit_code,
            "stale": evidence.id in stale,
        }
        result["evidence"].append(item)
        if len(json.dumps(result, ensure_ascii=False)) > max_chars:
            result["evidence"].pop()
        else:
            result["omitted_evidence"] -= 1
    return result
