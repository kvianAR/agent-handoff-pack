# Agent Handoff Pack

Portable coding-session context backed by Git snapshots, recorded commands, and explicit decisions.
Create a pack in one coding tool and inspect it from another through a CLI or MCP server.

## Build plan

Each phase has six implementation commits. Acceptance gates must pass before the next phase.

| Phase | Six checkpoints | Acceptance gate |
| --- | --- | --- |
| 1. Schema and CLI | Package, schema, Git capture, storage/rendering, commands, drift checks | Create, show, and validate against changed files |
| 2. AI briefing | Session input, command evidence, grounded draft, provider adapter, review, verification | Evidence-linked briefing with malformed output rejected |
| 3. MCP | Server, pack tools, validation, context resources, client setup, protocol checks | Real stdio client discovers and calls tools |
| 4. Polish | Redaction, incremental updates, compact retrieval, review interface, distribution/CI, end-to-end release | Installed CLI and MCP workflow pass together |

Requires Python 3.11+ and Git. Local pack data lives in `.handoff/` and is ignored by this repository.
