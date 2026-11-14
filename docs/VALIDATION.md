# Release validation — 2026-11-14

Version 0.1.0 was built and verified on macOS with Python 3.12.

## Observed results

- All 28 automated tests passed, including installed CLI entry points and real MCP stdio requests.
- Ruff lint and formatting checks passed.
- Wheel and source distribution built successfully through `uv build`.
- The wheel was installed into a separate virtual environment. Its CLI reported version 0.1.0.
- The installed wheel completed the login-bug demo through its own CLI and a real MCP client.
  The initial test returned exit code 1. Changing the endpoint invalidated a linked historical
  claim. The corrected tests returned exit code 0. The receiving client read an approved,
  fresh pack with compact context.
- GitHub Actions passed the packaging checkpoint on Python 3.11, 3.12, and 3.13.
  Every subsequent push runs the same workflow against its own commit.

## Scope of verification

Provider integration was exercised with a local HTTP fixture, including invalid JSON, unknown
evidence IDs, unsupported confidence, and HTTP failures. Live provider credentials and real
Codex or Claude Code application sessions were outside this test run. The official MCP SDK
client exercised server discovery, structured tools, resources, prompts, and drift reports.

Redaction tests cover known token formats, quoted and unquoted secrets, embedded session JSON,
credential URLs, private-key blocks, command arguments, outputs, and sensitive tracked files.
Human review is still necessary for secret formats outside those patterns.

The source supports macOS and Linux. Windows command process-group handling is outside the
current release's supported platforms. Symbol references are user-provided anchors and their
semantic correctness requires code inspection. File changes during hashing are marked unstable.
Shallow repositories report uncertain identity instead of a definitive foreign-repository result.

## Reproduce

```bash
uv sync --locked --python 3.12
uv run ruff check src tests examples/demo.py
uv run ruff format --check src tests examples/demo.py
uv run pytest -q
uv build
uv run python examples/demo.py
```

Generated local artifacts are kept under ignored `dist/` and `work/` directories. The demo's
`--keep` option preserves sample packs for manual inspection. Commit history records exactly
six implementation checkpoints per phase across four phases.
