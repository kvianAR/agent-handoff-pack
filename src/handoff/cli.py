"""Command-line entry point."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from handoff import __version__
from handoff.git import repository
from handoff.render import markdown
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
    show = commands.add_parser("show", help="Read a saved pack")
    show.add_argument("pack_id", nargs="?", default="latest")
    show.add_argument("--format", choices=["json", "markdown"], default="markdown")
    commands.add_parser("list", help="List saved packs")
    validate = commands.add_parser("validate", help="Flag repository drift")
    validate.add_argument("pack_id", nargs="?", default="latest")
    for command in commands.choices.values():
        command.add_argument("--repo", type=Path, default=Path.cwd())
    return result


def execute(args: argparse.Namespace) -> int:
    root = repository(args.repo)
    if args.command == "create":
        pack = create_pack(root, args.goal, args.accept)
        if args.session:
            pack = attach_session(pack, read_session(args.session))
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
