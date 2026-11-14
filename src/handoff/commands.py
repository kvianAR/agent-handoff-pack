"""Record commands only on explicit CLI request. Pack consumers never execute them."""

import os
import signal
import subprocess
import tempfile
from contextlib import suppress
from pathlib import Path
from uuid import UUID, uuid4

from handoff.git import capture, snapshot_digest
from handoff.models import Evidence
from handoff.redact import redact_data
from handoff.store import MAX_PACK_BYTES, pack_directory, publish


def directory(root: Path) -> Path:
    pack_directory(root, create=True)
    folder = root / ".handoff" / "commands"
    if folder.is_symlink():
        raise ValueError("Command storage must not be a symbolic link.")
    folder.mkdir(exist_ok=True)
    return folder


def record(root: Path, argv: list[str], timeout: int = 60) -> Evidence:
    if not argv or not 1 <= timeout <= 600:
        raise ValueError("Provide command arguments and a timeout between 1 and 600 seconds.")
    before = snapshot_digest(capture(root))
    with tempfile.TemporaryFile() as output:
        process = subprocess.Popen(
            argv, cwd=root, stdout=output, stderr=subprocess.STDOUT, start_new_session=True
        )
        try:
            exit_code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            exit_code = 124
        except BaseException:
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
            process.wait()
            raise
        output.seek(0)
        content = output.read(64_001)
    after = snapshot_digest(capture(root))
    text = content[:64_000].decode("utf-8", errors="replace")
    if len(content) > 64_000:
        text += "\n[output truncated]"
    evidence = Evidence(
        id=str(uuid4()),
        kind="command",
        summary="Explicitly recorded command result",
        command=argv,
        exit_code=exit_code,
        output=text,
        repository_digest=before,
        workspace_changed=before != after,
    )
    evidence = Evidence.model_validate(redact_data(evidence.model_dump()))
    publish(directory(root) / f"{evidence.id}.json", evidence.model_dump_json(indent=2).encode())
    return evidence


def read_record(root: Path, record_id: str) -> Evidence:
    path = directory(root) / f"{UUID(record_id)}.json"
    if path.is_symlink():
        raise ValueError("Command records must not be symbolic links.")
    with path.open("rb") as handle:
        content = handle.read(MAX_PACK_BYTES + 1)
    if len(content) > MAX_PACK_BYTES:
        raise ValueError("Command record exceeds supported size.")
    evidence = Evidence.model_validate(
        redact_data(Evidence.model_validate_json(content).model_dump())
    )
    if evidence.id != str(UUID(record_id)) or evidence.kind != "command":
        raise ValueError("Command record identity mismatch.")
    return evidence
