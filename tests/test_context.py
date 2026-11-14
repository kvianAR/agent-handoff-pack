import json

import pytest

from handoff.briefing import brief_pack
from handoff.context import compact_context
from handoff.models import SessionInput
from handoff.service import create_pack
from handoff.session import attach_session


def test_context_prioritizes_query_within_budget_and_keeps_stale_warning(repo):
    pack = brief_pack(
        attach_session(
            create_pack(repo, "Fix expiry"),
            SessionInput(
                completed=[f"Unrelated task {i} " + "details " * 100 for i in range(25)],
                pending=["Inspect profile session authentication"],
                references=["auth.py"],
            ),
        )
    )
    (repo / "auth.py").write_text("changed")
    result = compact_context(repo, pack, query="profile authentication", max_chars=3000)
    assert len(json.dumps(result, ensure_ascii=False)) <= 3000
    assert result["claims"][0]["text"] == "Inspect profile session authentication"
    assert result["validation"]["stale"]
    assert result["omitted_claims"] > 0
    with pytest.raises(ValueError):
        compact_context(repo, pack, max_chars=100)
