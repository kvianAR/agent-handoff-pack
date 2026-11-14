"""Explicit session export ingestion, independent of a particular coding tool."""

from pathlib import Path

from pydantic import ValidationError

from handoff.git import snapshot_digest
from handoff.models import Evidence, Pack, SessionInput


def read_session(path: Path) -> SessionInput:
    with path.open("rb") as handle:
        data = handle.read(256_001)
    if len(data) > 256_000:
        raise ValueError("Session input exceeds 256 KB. Export the relevant context only.")
    try:
        return SessionInput.model_validate_json(data)
    except ValidationError:
        raise ValueError(
            "Invalid session JSON schema. Check the example and relative references."
        ) from None


def attach_session(pack: Pack, session: SessionInput) -> Pack:
    references = list(dict.fromkeys(session.references + [r.path for r in session.code_references]))
    pack.session = session
    pack.evidence.append(
        Evidence(
            id="session-input",
            kind="user",
            summary="Explicit session notes or conversation export",
            paths=references,
            output=session.model_dump_json(),
            repository_digest=snapshot_digest(pack.snapshot),
        )
    )
    known_paths = {file.path for file in pack.snapshot.files}
    missing = set(references) - known_paths
    if missing:
        raise ValueError(f"Session references absent from snapshot: {', '.join(sorted(missing))}")
    return pack
