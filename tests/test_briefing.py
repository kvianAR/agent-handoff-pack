import sys

import pytest

from handoff.briefing import brief_pack
from handoff.commands import read_record, record
from handoff.models import Decision, SessionInput
from handoff.service import create_pack
from handoff.session import attach_session
from handoff.validate import validate_pack


def test_session_claims_keep_user_confidence_and_decision_reason(repo):
    pack = attach_session(
        create_pack(repo, "Fix expiry"),
        SessionInput(
            completed=["Expiry validation added"],
            pending=["Inspect profile.py"],
            references=["auth.py"],
            decisions=[Decision(choice="Use config", reason="One policy")],
        ),
    )
    draft = brief_pack(pack)
    assert draft.parent_id == pack.id
    assert draft.id != pack.id
    assert draft.briefing.next_steps == ["Inspect profile.py"]
    assert all(c.confidence == "user-provided" for c in draft.briefing.claims)
    assert draft.briefing.claims[-1].reason == "One policy"


def test_command_observation_tracks_staleness(repo):
    observation = record(repo, [sys.executable, "-c", "print('passed')"])
    pack = create_pack(repo, "Check tests")
    pack.evidence.append(read_record(repo, observation.id))
    draft = brief_pack(pack)
    assert draft.briefing.claims[0].confidence == "verified"
    assert observation.id not in validate_pack(repo, draft)["stale_evidence_ids"]
    (repo / "auth.py").write_text("changed")
    assert observation.id in validate_pack(repo, draft)["stale_evidence_ids"]


def test_record_timeout_and_nonzero_exit(repo):
    failed = record(repo, [sys.executable, "-c", "raise SystemExit(7)"])
    assert failed.exit_code == 7
    timed_out = record(repo, [sys.executable, "-c", "import time; time.sleep(10)"], timeout=1)
    assert timed_out.exit_code == 124
    with pytest.raises(ValueError):
        record(repo, [])
