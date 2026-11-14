"""Review transitions produce immutable revisions."""

import json
import re
from pathlib import Path

from handoff.briefing import revision
from handoff.models import Pack, now
from handoff.render import markdown
from handoff.validate import validate_pack


def review_screen(root: Path, pack: Pack) -> str:
    report = validate_pack(root, pack)
    lines = [markdown(pack), "## Current evidence freshness", "", json.dumps(report, indent=2)]
    lines.extend(["", "## Recorded command details", ""])
    for item in pack.evidence:
        if item.kind == "command":
            lines.extend(
                [
                    f"Evidence {item.id}",
                    f"Arguments {item.command!r}",
                    f"Exit code {item.exit_code}; observed {item.observed_at}",
                    item.output[:2000],
                    "",
                ]
            )
            if len(item.output) > 2000:
                lines.append("[preview truncated; read full observation with get_evidence]")
    lines.append("Approval records your review. Validate again after repository changes.")
    text = "\n".join(lines)
    # Untrusted command output must not control the reviewer's terminal.
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text)
    return "".join(char for char in text if char in "\n\t" or ord(char) >= 32 and ord(char) != 127)


def review_pack(root: Path, pack: Pack, approve: bool) -> Pack:
    if approve:
        report = validate_pack(root, pack)
        if report["stale"] or report["stale_evidence_ids"]:
            raise ValueError(
                "Repository or command evidence changed. Refresh the pack before approval."
            )
    result = revision(pack)
    result.review = "approved" if approve else "rejected"
    result.reviewed_at = now()
    return Pack.model_validate_json(result.model_dump_json())
