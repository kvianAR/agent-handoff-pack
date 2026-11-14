"""Compare a saved observation against the repository now."""

from pathlib import Path

from handoff.git import capture, snapshot_digest
from handoff.models import Pack


def validate_pack(root: Path, pack: Pack) -> dict:
    current = capture(root)
    previous_files = {file.path: file for file in pack.snapshot.files}
    current_files = {file.path: file for file in current.files}
    changes = []
    for name in sorted(previous_files.keys() | current_files.keys()):
        before, after = previous_files.get(name), current_files.get(name)
        if before == after and (after is None or after.state in {"present", "deleted"}):
            continue
        status = "changed"
        if after is None or after.state == "deleted":
            status = "deleted"
        elif before is None:
            status = "added"
        elif after.state != "present":
            status = after.state
        changes.append({"path": name, "status": status})
    incomplete_history = pack.snapshot.shallow or current.shallow
    foreign = not incomplete_history and bool(
        pack.snapshot.roots
        and current.roots
        and not (set(pack.snapshot.roots) & set(current.roots))
    )
    uncertain_identity = incomplete_history or not pack.snapshot.roots or not current.roots
    changed_paths = {item["path"] for item in changes}
    digest = snapshot_digest(current)
    stale_evidence = [
        item.id
        for item in pack.evidence
        if foreign
        or bool(set(item.paths) & changed_paths)
        or (item.repository_digest is not None and item.repository_digest != digest)
        or (item.kind == "command" and (item.workspace_changed or item.repository_digest is None))
    ]
    claims = []
    if pack.briefing:
        claims = [
            {"text": claim.text, "stale": bool(set(claim.evidence_ids) & set(stale_evidence))}
            for claim in pack.briefing.claims
        ]
    return {
        "pack_id": pack.id,
        "stale": bool(changes) or foreign or bool(stale_evidence),
        "foreign_repository": foreign,
        "identity_uncertain": uncertain_identity,
        "head_changed": pack.snapshot.head != current.head,
        "changes": changes,
        "stale_evidence_ids": stale_evidence,
        "claims": claims,
        "note": "Validation compares observations. It does not re-run tests or prove correctness.",
    }
