"""Review transitions produce immutable revisions."""

from pathlib import Path

from handoff.briefing import revision
from handoff.models import Pack, now
from handoff.validate import validate_pack


def review_pack(root: Path, pack: Pack, approve: bool) -> Pack:
    if approve:
        report = validate_pack(root, pack)
        if report["stale"] or report["stale_evidence_ids"]:
            raise ValueError(
                "Repository or command evidence changed. Refresh the pack before approval."
            )
    result = revision(pack)
    result.review = "approved" if approve else "rejected"
    result.reviewed_at = now()
    return Pack.model_validate_json(result.model_dump_json())
