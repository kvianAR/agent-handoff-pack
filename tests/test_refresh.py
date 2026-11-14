import sys

from handoff.commands import record
from handoff.models import SessionInput
from handoff.refresh import refresh_pack
from handoff.service import create_pack
from handoff.session import attach_session
from handoff.store import save
from handoff.validate import validate_pack


def test_refresh_preserves_stale_observations_until_explicitly_replaced(repo):
    command = record(repo, [sys.executable, "-c", "print('before')"])
    original = attach_session(
        create_pack(repo, "Fix expiry"),
        SessionInput(completed=["Initial implementation"], references=["auth.py"]),
    )
    original.evidence.append(command)
    save(repo, original)
    (repo / "auth.py").write_text("expiry = 90\n")
    updated = refresh_pack(repo, original)
    assert updated.parent_id == original.id
    assert updated.delta.changed_paths == ["auth.py"]
    assert updated.review == "draft"
    report = validate_pack(repo, updated)
    assert command.id in report["stale_evidence_ids"]
    assert "session-input" in report["stale_evidence_ids"]
    fresh_command = record(repo, [sys.executable, "-c", "print('after')"])
    current = refresh_pack(
        repo, updated, SessionInput(pending=["Inspect profile"]), [fresh_command]
    )
    assert not validate_pack(repo, current)["stale"]
    assert command.id not in {e.id for e in current.evidence}
