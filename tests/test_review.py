import pytest

from handoff.models import Evidence
from handoff.review import review_pack, review_screen
from handoff.service import create_pack
from handoff.store import load, save


def test_review_preserves_original_and_requires_freshness(repo):
    pack = create_pack(repo, "Fix expiry")
    save(repo, pack)
    reviewed = review_pack(repo, pack, approve=True)
    save(repo, reviewed)
    assert load(repo, pack.id).review == "draft"
    assert reviewed.review == "approved"
    assert reviewed.reviewed_at
    (repo / "auth.py").write_text("changed")
    with pytest.raises(ValueError, match="Refresh"):
        review_pack(repo, pack, approve=True)
    assert review_pack(repo, pack, approve=False).review == "rejected"


def test_review_screen_shows_observation_and_strips_terminal_controls(repo):
    pack = create_pack(repo, "Fix expiry")
    pack.evidence.append(
        Evidence(
            id="command-example",
            kind="command",
            summary="Failed test",
            command=["pytest"],
            exit_code=1,
            output="\x1b[2Jprofile test failed\x07",
        )
    )
    screen = review_screen(repo, pack)
    assert "profile test failed" in screen
    assert "Exit code 1" in screen
    assert "stale_evidence_ids" in screen
    assert "\x1b" not in screen and "\x07" not in screen


def test_interactive_review_cancels_without_creating_revision(repo, monkeypatch, capsys):
    import io

    from handoff.cli import execute, parser
    from handoff.store import list_packs

    pack = create_pack(repo, "Goal")
    save(repo, pack)

    class Terminal(io.StringIO):
        def isatty(self):
            return True

    monkeypatch.setattr("sys.stdin", Terminal("cancel\n"))
    args = parser().parse_args(["review", "--interactive", "--repo", str(repo)])
    assert execute(args) == 0
    assert len(list_packs(repo)) == 1
    assert "Current evidence freshness" in capsys.readouterr().out
