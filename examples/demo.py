"""Reproduce a login-bug handoff through the installed CLI and a real MCP client.

Run `uv run python examples/demo.py`. Temporary repositories are removed after the demo.
Use `--keep /path/to/new/demo-directory` to preserve the generated repository and packs.
"""

import argparse
import asyncio
import json
import subprocess
import sys
import tempfile
from datetime import timedelta
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def run(argv: list[str], *, cwd: Path | None = None, expected: int = 0) -> str:
    result = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, check=False, timeout=60)
    if result.returncode != expected:
        raise RuntimeError(f"Demo command failed ({result.returncode}): {result.stderr}")
    return result.stdout


def demo(base: Path) -> dict:
    root = base / "repository"
    root.mkdir(parents=True, exist_ok=False)
    run(["git", "init", "-b", "main"], cwd=root)
    run(["git", "config", "user.name", "Handoff Demo"], cwd=root)
    run(["git", "config", "user.email", "demo@example.invalid"], cwd=root)
    (root / ".gitignore").write_text(".handoff/\n__pycache__/\n")
    (root / "auth_session.py").write_text(
        "def is_expired(expires_at, now):\n    return now >= expires_at\n"
    )
    (root / "profile_api.py").write_text("def can_access(expires_at, now):\n    return True\n")
    (root / "test_profile.py").write_text(
        "import unittest\nfrom profile_api import can_access\n\n"
        "class ProfileTests(unittest.TestCase):\n"
        "    def test_expired_session_is_blocked(self):\n"
        "        self.assertFalse(can_access(100, 101))\n"
        "    def test_active_session_is_allowed(self):\n"
        "        self.assertTrue(can_access(100, 99))\n"
    )
    run(["git", "add", "."], cwd=root)
    run(["git", "commit", "-m", "Reproduce expired-session profile access"], cwd=root)
    cli = [sys.executable, "-m", "handoff.cli"]

    def handoff(command: str, *args: str, expected: int = 0) -> str:
        return run([*cli, command, "--repo", str(root), *args], expected=expected)

    failed = json.loads(handoff("record", "--", sys.executable, "-m", "unittest", "-q", expected=1))
    notes = base / "session.json"
    notes.write_text(
        json.dumps(
            {
                "completed": ["Expiry helper exists"],
                "observations": ["Expired session still accesses profile"],
                "decisions": [
                    {"choice": "Use shared expiry helper", "reason": "Apply one expiry policy"}
                ],
                "pending": ["Wire the profile endpoint to the expiry helper"],
                "code_references": [{"path": "profile_api.py", "symbol": "can_access"}],
            }
        )
    )
    handoff(
        "create",
        "--goal",
        "Block profile access after session expiry",
        "--session",
        str(notes),
        "--record",
        failed["id"],
    )
    handoff("brief")
    original = json.loads(handoff("show", "--format", "json"))
    handoff("review", "--approve")
    (root / "profile_api.py").write_text(
        "from auth_session import is_expired\n\n"
        "def can_access(expires_at, now):\n    return not is_expired(expires_at, now)\n"
    )
    stale = json.loads(handoff("validate", original["id"], expected=1))
    if not stale["stale"] or not any(c["stale"] for c in stale["claims"]):
        raise RuntimeError("Demo did not flag the old claim as stale")
    passed = json.loads(handoff("record", "--", sys.executable, "-m", "unittest", "-q"))
    notes.write_text(
        json.dumps(
            {
                "completed": ["Profile now checks the shared expiry helper"],
                "pending": ["Review the diff before merging"],
                "code_references": [{"path": "profile_api.py", "symbol": "can_access"}],
            }
        )
    )
    handoff("refresh", "--session", str(notes), "--record", passed["id"])
    approved = json.loads(handoff("review", "--approve"))

    async def read_from_next_client():
        parameters = StdioServerParameters(
            command=sys.executable, args=["-m", "handoff.cli", "serve", "--repo", str(root)]
        )
        async with (
            stdio_client(parameters) as (reader, writer),
            ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=15)) as client,
        ):
            await client.initialize()
            result = await client.call_tool(
                "get_context",
                {
                    "pack_id": approved["id"],
                    "query": "profile expiry",
                    "max_chars": 6000,
                },
            )
            if result.isError or result.structuredContent["validation"]["stale"]:
                raise RuntimeError("Receiving MCP client could not read a fresh handoff")
            return result.structuredContent["review"]

    review = asyncio.run(read_from_next_client())
    return {
        "initial_command_exit": failed["exit_code"],
        "stale_claim_detected": True,
        "fixed_command_exit": passed["exit_code"],
        "mcp_review": review,
        "final_pack_id": approved["id"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--keep", type=Path)
    args = parser.parse_args()
    if args.keep:
        args.keep.mkdir(parents=True, exist_ok=True)
        report = demo(args.keep)
    else:
        with tempfile.TemporaryDirectory(prefix="handoff-demo-") as directory:
            report = demo(Path(directory))
    print(json.dumps(report, indent=2))
