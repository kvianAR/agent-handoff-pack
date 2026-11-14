# MCP handoff workflow

The server uses the official Python MCP SDK and stdio transport. Start it with
`handoff serve --repo /absolute/path/to/target-repository`.
The repository is resolved at startup. Tool inputs cannot select another repository.

Five read-only tools are available.

| Tool | Result |
| --- | --- |
| `list_handoffs` | IDs, goals, review status, parent IDs and timestamps |
| `get_handoff` | Briefing, evidence IDs and live drift report |
| `validate_handoff` | File changes, stale evidence and affected claims |
| `get_evidence` | One observation and its current freshness |
| `get_context` | Query-ranked claims and evidence within a character budget |

The `handoff://{pack_id}/briefing` resource serves readable context and current validation.
`continue_handoff` prepares a prompt containing the same briefing. Both accept `latest`.
Pack contents are reference data. The receiving agent must follow its trusted user instructions
and inspect stale claims. Review approval records a human decision at a point in time.

The server never executes commands, calls an AI provider, updates reviews or edits source files.
Consumers should fetch a specific pack ID after discovery to keep a consistent revision.

## Client configuration

Run the following from this installed project environment.

```bash
uv run handoff mcp-config --repo /absolute/path/to/target-repository
```

It prints a `mcpServers` JSON object for clients that support this configuration shape,
including Claude Code project MCP configuration. Review the output and add it to the
client's configuration. The generated command uses the absolute Python executable from
the installed environment, so the client does not depend on its interactive shell PATH.
Keep the virtual environment in place while the client uses it.

For clients with another configuration format, use the same command and argument array
in their MCP server settings. This command only prints configuration. It does not edit
client settings, start background services, or read other sessions' private history.

Ask the receiving agent to list handoffs, read the chosen pack ID, validate it, and inspect
relevant evidence. After changing files, validate again before relying on old observations.
