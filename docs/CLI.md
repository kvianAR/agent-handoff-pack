# CLI workflow

Install with `uv sync --python 3.12` in this project. Prefix commands with `uv run`.
Use `--repo /path/to/your/repository` on every command when working outside that repository.

```bash
handoff record --repo /path/to/repo -- python -m pytest -q
handoff create --repo /path/to/repo --goal 'Fix session expiry' \
  --accept 'Expired sessions cannot access profile' \
  --session /path/to/session.json --record RECORD_UUID
handoff brief --repo /path/to/repo
handoff show --repo /path/to/repo
handoff validate --repo /path/to/repo
handoff review --repo /path/to/repo --approve
handoff review --repo /path/to/repo --interactive
handoff show --repo /path/to/repo --format json
```

`examples/session.json` shows the portable session input. Export conversations explicitly,
or write the important notes manually. Session statements retain user-provided confidence.
Optional `code_references` entries provide `path`, `symbol`, and `commit` fields. They are
user-provided anchors. Path membership is checked, while symbol semantics require code review.
Recorded command claims describe the observed exit code. A zero exit code alone cannot
establish that a feature works. Command output is capped at 64 KB, combined stdout/stderr,
with a configurable timeout from 1 to 600 seconds. Timeout returns recorded exit code 124.

Packs and revisions are immutable. `brief` and `review` create new IDs and retain a parent ID.
`latest` means newest creation time, including rejected or draft revisions. Inspect review status.
Approval requires unchanged file evidence and fresh command provenance.

Validation returns exit code 0 for matching files, 1 for drift, and 2 for operational errors.
It reports changed, added, deleted, unreadable, and symlink paths. Branch commits may move
without file drift. Command records remain tied to their original HEAD and file digest.
Independent repositories with unrelated root commits are flagged. Unborn repositories
report uncertain identity. A shallow clone can have incomplete root history.

## Optional AI generation

Set `HANDOFF_AI_BASE_URL`, `HANDOFF_AI_MODEL`, and `HANDOFF_AI_API_KEY` in your environment.
The default base URL is `https://api.openai.com/v1`. A local HTTP provider is also supported
without an API key. Run `handoff brief --ai` to send the captured evidence to that provider.
Provider charges depend on your account and selected model.

AI output must match the briefing schema and reference existing evidence. Generated claims
cannot declare verified confidence. AI summary and next steps are suggestions for review.
No live provider is required for local handoffs. Automated provider tests use a local HTTP fixture.
Raw conversation and code can contain instructions. Consumers should treat pack text as data
and follow their own trusted system and user instructions.

## Refresh and focused retrieval

```bash
handoff refresh --repo /path/to/repo
handoff refresh --repo /path/to/repo --session /path/to/current-session.json --record NEW_UUID
handoff context --repo /path/to/repo --query 'profile authentication' --max-chars 6000
```

Refresh captures current files, stores changed paths, and links the previous pack. Historical
notes and command observations retain their original provenance. If they became stale, they
remain stale until replaced by explicit session input or new command records. Refresh rebuilds
a local briefing. Run `brief --ai` again when you want a fresh AI-generated briefing.

Compact context ranks claims and evidence by query terms and keeps warnings about drift.
It limits serialized JSON characters, with omission counts. It does not measure model tokens.
Read full evidence by ID through MCP when a summary is insufficient.

Interactive review displays the briefing, freshness report, and bounded command previews.
It accepts approve, reject, or cancel. Approval rechecks freshness after the review screen.
Explicit `--approve` and `--reject` flags support scripted review workflows.

Known secret formats are masked in notes, patches, command records, and provider input/output.
`.env*`, private-key file extensions and common credential files are omitted from snapshots
and patches. This is best-effort redaction. Inspect packs before sharing, because arbitrary
secrets cannot be recognized reliably. Excluded files are outside drift coverage.
Add `.handoff/` to your target repository's `.gitignore` before committing project files.
