"""Readable pack briefing. JSON remains the authoritative representation."""

from handoff.models import Pack


def markdown(pack: Pack) -> str:
    lines = [
        "# Agent Handoff Pack",
        "",
        f"Pack `{pack.id}`",
        f"Created {pack.created_at}",
        f"Review {pack.review}",
        "",
        "## Goal",
        "",
        pack.goal,
        "",
        "## Acceptance criteria",
        "",
        *[f"- {item}" for item in pack.acceptance],
        "",
        "## Repository",
        "",
        f"Branch `{pack.snapshot.branch}`, HEAD `{pack.snapshot.head or 'unborn'}`",
    ]
    if pack.session and pack.session.code_references:
        lines.extend(["", "## Code references", ""])
        for reference in pack.session.code_references:
            lines.append(
                f"- `{reference.path}` symbol `{reference.symbol or '(file)'}` "
                f"at `{reference.commit or 'captured working tree'}` (user-provided)"
            )
    if pack.delta:
        lines.extend(
            [
                "",
                "## Changes since previous pack",
                "",
                f"Parent `{pack.parent_id}`",
                *[f"- `{path}`" for path in pack.delta.changed_paths],
            ]
        )
    if pack.briefing:
        lines.extend(["", "## Briefing", "", pack.briefing.summary])
        for claim in pack.briefing.claims:
            lines.extend(
                [
                    "",
                    f"- **{claim.status} / {claim.confidence}** {claim.text}",
                    f"  Evidence {', '.join(claim.evidence_ids) or 'none'}",
                ]
            )
            if claim.reason:
                lines.append(f"  Reason {claim.reason}")
        lines.extend(["", "## Next steps", "", *[f"- {s}" for s in pack.briefing.next_steps]])
    lines.extend(["", "## Evidence", ""])
    for item in pack.evidence:
        lines.append(f"- `{item.id}` ({item.kind}) {item.summary}")
        if item.paths:
            lines.append(f"  Files {', '.join(item.paths)}")
    lines.extend(["", "## Captured files", ""])
    lines.extend(f"- `{file.path}` ({file.state})" for file in pack.snapshot.files)
    if pack.snapshot.diff_truncated:
        lines.extend(["", "Diff was truncated. Inspect the repository for the full change."])
    return "\n".join(lines) + "\n"
