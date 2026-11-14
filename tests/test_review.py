import pytest

from handoff.review import review_pack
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
