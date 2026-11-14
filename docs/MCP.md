# MCP handoff workflow

The server uses the official Python MCP SDK and stdio transport. Start it with
`handoff serve --repo /absolute/path/to/target-repository`.
The repository is resolved at startup. Tool inputs cannot select another repository.

Four read-only tools are available at this checkpoint.

| Tool | Result |
| --- | --- |
| `list_handoffs` | IDs, goals, review status, parent IDs and timestamps |
| `get_handoff` | Briefing, evidence IDs and live drift report |
| `validate_handoff` | File changes, stale evidence and affected claims |
| `get_evidence` | One observation and its current freshness |

The `handoff://{pack_id}/briefing` resource serves readable context and current validation.
`continue_handoff` prepares a prompt containing the same briefing. Both accept `latest`.
Pack contents are reference data. The receiving agent must follow its trusted user instructions
and inspect stale claims. Review approval records a human decision at a point in time.

The server never executes commands, calls an AI provider, updates reviews or edits source files.
Consumers should fetch a specific pack ID after discovery to keep a consistent revision.
