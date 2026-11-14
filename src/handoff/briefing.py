"""Grounded briefing generation with explicit source and confidence."""

from uuid import uuid4

from handoff.models import Briefing, Claim, Pack, now


def revision(pack: Pack) -> Pack:
    result = pack.model_copy(deep=True)
    result.parent_id = pack.id
    result.id = str(uuid4())
    result.created_at = now()
    result.review = "draft"
    result.reviewed_at = None
    return result


def local_briefing(pack: Pack) -> Briefing:
    claims = []
    next_steps = []
    if pack.session:
        session = pack.session
        for status, items in (
            ("completed", session.completed),
            ("failure", session.observations),
            ("pending", session.pending),
        ):
            claims.extend(
                Claim(
                    text=text,
                    status=status,
                    confidence="user-provided",
                    evidence_ids=["session-input"],
                )
                for text in items
            )
        claims.extend(
            Claim(
                text=decision.choice,
                status="decision",
                confidence="user-provided",
                evidence_ids=["session-input"],
                reason=decision.reason,
            )
            for decision in session.decisions
        )
        next_steps.extend(session.pending)
    for item in pack.evidence:
        if item.kind == "command":
            claims.append(
                Claim(
                    text=f"Recorded command {item.command!r} exited with code {item.exit_code}.",
                    status="completed" if item.exit_code == 0 else "failure",
                    confidence="verified",
                    evidence_ids=[item.id],
                    reason="Historical command observation. Validate freshness before relying on it.",
                )
            )
    if not next_steps:
        next_steps.append(
            "Validate this pack against the current repository, then inspect the goal."
        )
    return Briefing(
        summary=f"Continue work on: {pack.goal}",
        claims=claims,
        next_steps=next_steps,
    )


def brief_pack(pack: Pack) -> Pack:
    result = revision(pack)
    result.briefing = local_briefing(result)
    return Pack.model_validate_json(result.model_dump_json())
