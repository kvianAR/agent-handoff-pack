"""Refresh file evidence while preserving historical observation provenance."""

from pathlib import Path

from handoff.briefing import local_briefing
from handoff.git import snapshot_digest
from handoff.models import Evidence, Pack, RefreshInfo, SessionInput
from handoff.service import create_pack
from handoff.session import attach_session
from handoff.validate import validate_pack


def refresh_pack(
    root: Path,
    previous: Pack,
    session: SessionInput | None = None,
    records: list[Evidence] | None = None,
) -> Pack:
    report = validate_pack(root, previous)
    if report["foreign_repository"]:
        raise ValueError("Cannot refresh a pack from an unrelated repository.")
    result = create_pack(root, previous.goal, previous.acceptance)
    result.parent_id = previous.id
    result.delta = RefreshInfo(
        previous_head=previous.snapshot.head,
        changed_paths=[item["path"] for item in report["changes"]],
    )
    if session is not None:
        result = attach_session(result, session)
    elif previous.session:
        result.session = previous.session.model_copy(deep=True)
        notes = next(e for e in previous.evidence if e.id == "session-input").model_copy(deep=True)
        if notes.repository_digest is None:
            notes.repository_digest = snapshot_digest(previous.snapshot)
        result.evidence.append(notes)
    result.evidence.extend(
        records if records is not None else [e for e in previous.evidence if e.kind == "command"]
    )
    result.briefing = local_briefing(result)
    return Pack.model_validate_json(result.model_dump_json())
