"""Explicit session export ingestion, independent of a particular coding tool."""

from pathlib import Path

from handoff.git import snapshot_digest
from handoff.models import Evidence, Pack, SessionInput


def read_session(path: Path) -> SessionInput:
    with path.open("rb") as handle:
        data = handle.read(256_001)
    if len(data) > 256_000:
        raise ValueError("Session input exceeds 256 KB. Export the relevant context only.")
    return SessionInput.model_validate_json(data)


def attach_session(pack: Pack, session: SessionInput) -> Pack:
    pack.session = session
    pack.evidence.append(
        Evidence(
            id="session-input",
            kind="user",
            summary="Explicit session notes or conversation export",
            paths=session.references,
            output=session.model_dump_json(),
            repository_digest=snapshot_digest(pack.snapshot),
        )
    )
    known_paths = {file.path for file in pack.snapshot.files}
    missing = set(session.references) - known_paths
    if missing:
        raise ValueError(f"Session references absent from snapshot: {', '.join(sorted(missing))}")
    return pack
