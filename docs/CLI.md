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
handoff show --repo /path/to/repo --format json
```

`examples/session.json` shows the portable session input. Export conversations explicitly,
or write the important notes manually. Session statements retain user-provided confidence.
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
