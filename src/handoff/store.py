"""Local pack storage with atomic publication and bounded reads."""

import os
import tempfile
from pathlib import Path
from uuid import UUID

from pydantic import ValidationError

from handoff.models import Pack
from handoff.redact import redact_data

MAX_PACK_BYTES = 8_000_000


def pack_directory(root: Path, *, create: bool = False) -> Path:
    folder = root / ".handoff" / "packs"
    for candidate in (root / ".handoff", folder):
        if candidate.is_symlink():
            raise ValueError("Handoff storage must not be a symbolic link.")
    if create:
        folder.mkdir(parents=True, exist_ok=True)
    return folder


def pack_path(root: Path, pack_id: str) -> Path:
    try:
        canonical = str(UUID(pack_id))
    except ValueError as error:
        raise ValueError("Pack ID must be a UUID or 'latest'.") from error
    path = pack_directory(root) / f"{canonical}.json"
    if path.is_symlink():
        raise ValueError("Pack files must not be symbolic links.")
    return path


def read_file(path: Path) -> Pack:
    with path.open("rb") as handle:
        content = handle.read(MAX_PACK_BYTES + 1)
    if len(content) > MAX_PACK_BYTES:
        raise ValueError("Pack exceeds the supported size limit.")
    try:
        pack = Pack.model_validate(redact_data(Pack.model_validate_json(content).model_dump()))
    except ValidationError:
        raise ValueError(
            "Invalid pack schema. Check the schema version and evidence links."
        ) from None
    if path.stem != pack.id:
        raise ValueError("Pack ID does not match its filename.")
    return pack


def list_packs(root: Path) -> list[Pack]:
    folder = pack_directory(root)
    return sorted(
        [read_file(pack_path(root, path.stem)) for path in folder.glob("*.json")],
        key=lambda pack: (pack.created_at, pack.id),
        reverse=True,
    )


def load(root: Path, pack_id: str = "latest") -> Pack:
    if pack_id == "latest":
        packs = list_packs(root)
        if not packs:
            raise ValueError("No packs found. Run 'handoff create' first.")
        return packs[0]
    return read_file(pack_path(root, pack_id))


def save(root: Path, pack: Pack, *, replace: bool = False) -> Path:
    validated = Pack.model_validate(redact_data(pack.model_dump()))
    data = validated.model_dump_json(indent=2).encode()
    if len(data) > MAX_PACK_BYTES:
        raise ValueError("Pack exceeds the supported size limit.")
    pack_directory(root, create=True)
    target = pack_path(root, pack.id)
    publish(target, data, replace=replace)
    return target


def publish(target: Path, data: bytes, *, replace: bool = False) -> None:
    """Publish a complete local artifact with restrictive file permissions."""
    descriptor, temporary = tempfile.mkstemp(dir=target.parent, prefix=".pack-", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if replace:
            os.replace(temporary, target)
        else:
            os.link(temporary, target)
    finally:
        Path(temporary).unlink(missing_ok=True)
