# Agent Handoff Pack

Carry coding-session context between AI tools, with Git evidence and repository drift checks.
Capture work in Codex, then let Claude Code or another MCP client read the same handoff.

A pack stores the goal, acceptance criteria, decisions and rationale, reported progress,
observed command results, pending work, file fingerprints, working-tree diff, branch and commit.
Every claim has a confidence label and evidence references. JSON is authoritative.
Markdown makes the briefing readable.

## Install

Requires Python 3.11+, Git, and a POSIX system such as macOS or Linux for command recording.

```bash
git clone https://github.com/kvianAR/agent-handoff-pack.git
cd agent-handoff-pack
uv sync --locked --python 3.12
uv run handoff --help
```

For a standalone CLI, install the built wheel with `uv tool install /path/to/package.whl`.
Keep the installed environment available to MCP clients using its Python executable.

## Create and continue a handoff

```bash
uv run handoff create --repo /path/to/repo --goal 'Fix session expiry' --session examples/session.json
uv run handoff brief --repo /path/to/repo
uv run handoff validate --repo /path/to/repo
uv run handoff review --repo /path/to/repo --interactive
uv run handoff mcp-config --repo /path/to/repo
```

Add the generated stdio server configuration to your MCP client. Ask the receiving agent to
list handoffs, fetch a specific pack, and inspect stale evidence before continuing.
Packs live under the target repository's `.handoff/`. Add that folder to its `.gitignore`.

## Features

- Git snapshots include tracked and untracked files, hashes, executable permissions, HEAD,
  branch, and a bounded diff. Deleted files, symlinks, and unreadable files are explicit.
- Session JSON captures completed work, observations, decisions, rejected alternatives,
  pending tasks, references, and an optional conversation export.
- `record -- COMMAND` explicitly runs a command and saves arguments, exit code, output,
  timestamp, and repository provenance. Consumers read these observations through MCP.
- `brief` builds a local briefing. `brief --ai` uses an optional OpenAI-compatible provider.
  Provider output must cite existing evidence and retain inferred or user-provided confidence.
- `validate` flags changed files, stale evidence, affected claims, and unrelated repositories.
- `review` supports interactive inspection, approval, and rejection. Revisions preserve history.
- `refresh` creates an incremental snapshot while retaining historical observation timestamps
  and provenance. Replacing old notes and command records is explicit.
- `context --query ... --max-chars ...` selects relevant claims within a character budget.
- Redaction masks known secret formats before storage and provider requests. Sensitive file
  names and key-file extensions are excluded from snapshots and patches.

## MCP interface

| Tool | Purpose |
| --- | --- |
| `list_handoffs` | Discover pack IDs, review state, and ancestry |
| `get_handoff` | Read a briefing and current drift report |
| `validate_handoff` | Compare repository state and observation provenance |
| `get_evidence` | Inspect one recorded observation |
| `get_context` | Retrieve focused context within a size budget |

The server also exposes a briefing resource and a continuation prompt. It is scoped to the
repository selected at startup. Tool annotations identify its operations as read-only.

## AI provider

Set `HANDOFF_AI_BASE_URL`, `HANDOFF_AI_MODEL`, and `HANDOFF_AI_API_KEY`, then run
`handoff brief --ai`. The default base URL is `https://api.openai.com/v1`.
Local HTTP providers on loopback addresses can run without a key. Provider costs depend on
your selected service and model. Only the explicit AI command sends evidence to the provider.

## Verification and coverage

```bash
uv run ruff check src tests
uv run ruff format --check src tests
uv run pytest -q
uv build
uv run python examples/demo.py
```

Tests exercise installed CLI commands, real MCP stdio communication, malformed AI output,
HTTP failures, command timeout, history, drift, and redaction. Provider tests use a local HTTP
fixture. A live model and individual coding-client sessions require separate configuration.

The demo records a failing expired-session test, creates a briefing, changes the endpoint,
checks that the previous claim became stale, records passing tests, refreshes the notes,
and reads the approved pack through a real MCP client. Use `--keep /path/to/new/directory`
to retain the generated sample repository and packs.

Conversation history is supplied by explicit exports or notes. Redaction recognizes known
patterns and needs human review before sharing. Excluded secret files fall outside drift
coverage. Large diffs and command output are truncated with markers. Compact retrieval
reports omitted items and counts characters rather than model tokens. Shallow Git history
can make repository identity checks uncertain. Review submodule contents separately.

## Four-phase delivery

Each phase contains six meaningful implementation commits, for 24 commits total.

| Phase | Delivered checkpoints |
| --- | --- |
| 1. Schema and CLI | Package, schema, Git capture, storage/rendering, commands, drift checks |
| 2. AI briefing | Session input, command evidence, grounded draft, provider adapter, review, verification |
| 3. MCP | Server, pack tools, validation/evidence, resources/prompts, client setup, protocol checks |
| 4. Polish | Redaction, incremental updates, compact retrieval, review interface, distribution/CI, release verification |

See [CLI workflow](docs/CLI.md) and [MCP setup](docs/MCP.md) for detailed usage.
MIT licensed.
