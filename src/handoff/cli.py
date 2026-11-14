"""Command-line entry point."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from handoff import __version__
from handoff.ai import ai_briefing
from handoff.briefing import brief_pack
from handoff.commands import read_record, record
from handoff.context import compact_context
from handoff.git import repository
from handoff.refresh import refresh_pack
from handoff.render import markdown
from handoff.review import review_pack, review_screen
from handoff.service import create_pack
from handoff.session import attach_session, read_session
from handoff.store import list_packs, load, save
from handoff.validate import validate_pack


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(prog="handoff", description=__doc__)
    result.add_argument("--version", action="version", version=__version__)
    commands = result.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="Capture a repository handoff")
    create.add_argument("--goal", required=True)
    create.add_argument("--accept", action="append", default=[])
    create.add_argument("--session", type=Path, help="Structured session JSON export")
    create.add_argument("--record", action="append", default=[], help="Recorded command UUID")
    show = commands.add_parser("show", help="Read a saved pack")
    show.add_argument("pack_id", nargs="?", default="latest")
    show.add_argument("--format", choices=["json", "markdown"], default="markdown")
    commands.add_parser("list", help="List saved packs")
    validate = commands.add_parser("validate", help="Flag repository drift")
    validate.add_argument("pack_id", nargs="?", default="latest")
    run = commands.add_parser("record", help="Explicitly run and record a command")
    run.add_argument("--timeout", type=int, default=60)
    run.add_argument("argv", nargs=argparse.REMAINDER, help="Use -- before command arguments")
    brief = commands.add_parser("brief", help="Create an evidence-linked briefing revision")
    brief.add_argument("pack_id", nargs="?", default="latest")
    brief.add_argument(
        "--ai", action="store_true", help="Send pack evidence to configured AI provider"
    )
    review = commands.add_parser("review", help="Approve or reject a pack revision")
    review.add_argument("pack_id", nargs="?", default="latest")
    choice = review.add_mutually_exclusive_group(required=True)
    choice.add_argument("--approve", action="store_true")
    choice.add_argument("--reject", action="store_true")
    choice.add_argument(
        "--interactive", action="store_true", help="Inspect evidence before choosing"
    )
    commands.add_parser("serve", help="Run a repository-scoped stdio MCP server")
    commands.add_parser("mcp-config", help="Print stdio MCP client JSON configuration")
    refresh = commands.add_parser(
        "refresh", help="Capture a new revision with an incremental delta"
    )
    refresh.add_argument("pack_id", nargs="?", default="latest")
    refresh.add_argument(
        "--session", type=Path, help="Replace historical notes with current session JSON"
    )
    refresh.add_argument("--record", action="append", help="Replace historical command records")
    context = commands.add_parser(
        "context", help="Read task-relevant context within a character budget"
    )
    context.add_argument("pack_id", nargs="?", default="latest")
    context.add_argument("--query", default="")
    context.add_argument("--max-chars", type=int, default=12_000)
    for command in commands.choices.values():
        command.add_argument("--repo", type=Path, default=Path.cwd())
    return result


def execute(args: argparse.Namespace) -> int:
    root = repository(args.repo)
    if args.command == "serve":
        from handoff.mcp_server import serve

        serve(root)
        return 0
    if args.command == "mcp-config":
        print(
            json.dumps(
                {
                    "mcpServers": {
                        "agent-handoff-pack": {
                            "command": sys.executable,
                            "args": ["-m", "handoff.cli", "serve", "--repo", str(root)],
                        }
                    }
                },
                indent=2,
            )
        )
        return 0
    if args.command == "create":
        pack = create_pack(root, args.goal, args.accept)
        if args.session:
            pack = attach_session(pack, read_session(args.session))
        pack.evidence.extend(read_record(root, record_id) for record_id in args.record)
        path = save(root, pack)
        print(json.dumps({"id": pack.id, "path": str(path)}))
    elif args.command == "show":
        pack = load(root, args.pack_id)
        print(pack.model_dump_json(indent=2) if args.format == "json" else markdown(pack))
    elif args.command == "list":
        print(
            json.dumps(
                [
                    {"id": p.id, "goal": p.goal, "created_at": p.created_at, "review": p.review}
                    for p in list_packs(root)
                ],
                indent=2,
            )
        )
    elif args.command == "validate":
        report = validate_pack(root, load(root, args.pack_id))
        print(json.dumps(report, indent=2))
        return 1 if report["stale"] else 0
    elif args.command == "record":
        argv = args.argv[1:] if args.argv[:1] == ["--"] else args.argv
        evidence = record(root, argv, args.timeout)
        print(evidence.model_dump_json(indent=2))
        return 0 if evidence.exit_code == 0 else 1
    elif args.command == "brief":
        original = load(root, args.pack_id)
        pack = ai_briefing(original) if args.ai else brief_pack(original)
        save(root, pack)
        print(markdown(pack))
    elif args.command == "review":
        original = load(root, args.pack_id)
        approve = args.approve
        if args.interactive:
            if not sys.stdin.isatty():
                raise ValueError("Interactive review needs a terminal. Use --approve or --reject.")
            print(review_screen(root, original))
            answer = input("Type approve, reject, or cancel: ").strip().lower()
            if answer == "cancel":
                return 0
            if answer not in {"approve", "reject"}:
                raise ValueError("Review cancelled. Choose approve, reject, or cancel.")
            approve = answer == "approve"
        pack = review_pack(root, original, approve)
        save(root, pack)
        print(json.dumps({"id": pack.id, "review": pack.review, "parent_id": pack.parent_id}))
    elif args.command == "refresh":
        session = read_session(args.session) if args.session else None
        records = [read_record(root, value) for value in args.record] if args.record else None
        pack = refresh_pack(root, load(root, args.pack_id), session, records)
        save(root, pack)
        print(markdown(pack))
    elif args.command == "context":
        result = compact_context(root, load(root, args.pack_id), args.query, args.max_chars)
        print(json.dumps(result, ensure_ascii=False))
    return 0


def main() -> None:
    arguments = parser()
    args = arguments.parse_args()
    try:
        code = execute(args)
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"handoff: {error}", file=sys.stderr)
        code = 2
    sys.exit(code)


if __name__ == "__main__":
    main()
