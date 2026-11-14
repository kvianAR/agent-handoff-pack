"""Shared operations used by CLI and MCP clients."""

from pathlib import Path

from handoff.git import capture
from handoff.models import Evidence, Pack


def create_pack(root: Path, goal: str, acceptance: list[str] | None = None) -> Pack:
    snapshot = capture(root)
    evidence = [
        Evidence(
            id="git-diff",
            kind="diff",
            summary="Captured working-tree diff against HEAD",
            paths=[file.path for file in snapshot.files],
            output=snapshot.diff,
        )
    ]
    evidence.extend(
        Evidence(
            id=f"file-{index}",
            kind="file",
            summary=f"Captured {file.state} file",
            paths=[file.path],
        )
        for index, file in enumerate(snapshot.files)
    )
    return Pack(goal=goal, acceptance=acceptance or [], snapshot=snapshot, evidence=evidence)
