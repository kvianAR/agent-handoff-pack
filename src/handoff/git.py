"""Read repository evidence without invoking shell commands or Git filters."""

import hashlib
import json
import subprocess
from pathlib import Path

from handoff.models import FileState, Snapshot

MAX_DIFF = 256_000
MAX_FILES = 20_000


def snapshot_digest(snapshot: Snapshot) -> str:
    data = {"head": snapshot.head, "files": [f.model_dump() for f in snapshot.files]}
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def git(root: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-c", "core.fsmonitor=false", "-C", str(root), *args],
        capture_output=True,
        check=check,
        timeout=30,
    )


def repository(path: Path) -> Path:
    result = git(path.resolve(), "rev-parse", "--show-toplevel", check=False)
    if result.returncode:
        raise ValueError("Select a Git repository with --repo.")
    return Path(result.stdout.decode().strip()).resolve()


def excluded(path: str) -> bool:
    parts = Path(path).parts
    name = Path(path).name.lower()
    return (
        ".handoff" in parts
        or ".git" in parts
        or name == ".env"
        or name.startswith(".env.")
        or name.endswith((".pem", ".key", ".p12", ".pfx"))
        or name in {"credentials.json", "credentials", ".netrc", ".npmrc", ".pypirc"}
    )


def file_state(root: Path, name: str) -> FileState:
    path = root / name
    # Inspect every component to avoid reading through a directory symlink.
    current = root
    for part in Path(name).parts:
        current /= part
        if current.is_symlink():
            return FileState(path=name, state="symlink")
    if not path.exists():
        return FileState(path=name, state="deleted")
    if not path.is_file():
        return FileState(path=name, state="unreadable")
    try:
        before = path.stat()
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(65536), b""):
                digest.update(block)
        after = path.stat()
        if (before.st_ino, before.st_mtime_ns, before.st_size, before.st_mode) != (
            after.st_ino,
            after.st_mtime_ns,
            after.st_size,
            after.st_mode,
        ):
            return FileState(path=name, state="unstable")
        return FileState(path=name, sha256=digest.hexdigest(), mode=after.st_mode & 0o777)
    except OSError:
        return FileState(path=name, state="unreadable")


def capture(path: Path) -> Snapshot:
    root = repository(path)
    head_result = git(root, "rev-parse", "--verify", "HEAD", check=False)
    head = head_result.stdout.decode().strip() if head_result.returncode == 0 else None
    branch = git(root, "symbolic-ref", "--short", "-q", "HEAD", check=False)
    names = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    paths = sorted({name.decode("utf-8") for name in names.stdout.split(b"\0") if name})
    paths = [name for name in paths if not excluded(name)]
    if len(paths) > MAX_FILES:
        raise ValueError(f"Repository exceeds {MAX_FILES} files. Narrow the repository first.")
    diff_args = ["diff", "--no-ext-diff", "--no-textconv"]
    if head:
        diff_args.append("HEAD")
    diff_args.extend(["--", ".", ":(exclude).handoff/**"])
    # Exclude sensitive tracked paths even if they were committed earlier.
    tracked = git(root, "ls-files", "-z").stdout.split(b"\0")
    diff_args.extend(
        f":(literal,exclude){name.decode('utf-8')}"
        for name in tracked
        if name and excluded(name.decode("utf-8"))
    )
    diff = git(root, *diff_args).stdout
    roots = git(root, "rev-list", "--max-parents=0", "HEAD").stdout.decode().split() if head else []
    return Snapshot(
        head=head,
        branch=branch.stdout.decode().strip() or "(detached)",
        roots=roots,
        files=[file_state(root, name) for name in paths],
        status=git(root, "status", "--short", "--untracked-files=all").stdout.decode(
            "utf-8", errors="replace"
        ),
        diff=diff[:MAX_DIFF].decode("utf-8", errors="replace"),
        diff_truncated=len(diff) > MAX_DIFF,
        shallow=git(root, "rev-parse", "--is-shallow-repository").stdout.strip() == b"true",
    )
