import subprocess

import pytest
from pydantic import ValidationError

from handoff.models import Briefing, Claim, FileState
from handoff.service import create_pack
from handoff.store import load, save
from handoff.validate import validate_pack


def test_pack_detects_changed_deleted_and_new_files(repo):
    pack = create_pack(repo, "Fix session expiry")
    save(repo, pack)
    assert not validate_pack(repo, load(repo))["stale"]
    (repo / "auth.py").write_text("expiry = 90\n")
    (repo / "profile.py").write_text("protected = False\n")
    report = validate_pack(repo, pack)
    assert report["changes"] == [
        {"path": "auth.py", "status": "changed"},
        {"path": "profile.py", "status": "added"},
    ]
    (repo / "auth.py").unlink()
    assert {"path": "auth.py", "status": "deleted"} in validate_pack(repo, pack)["changes"]


def test_cli_round_trip_and_stale_exit_code(repo):
    result = subprocess.run(
        ["handoff", "create", "--repo", str(repo), "--goal", "Fix expiry"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    args = ["handoff", "validate", "--repo", str(repo)]
    assert subprocess.run(args, check=False, capture_output=True).returncode == 0
    (repo / "auth.py").write_text("changed")
    assert subprocess.run(args, check=False, capture_output=True).returncode == 1


def test_schema_requires_valid_evidence_and_safe_paths(repo):
    pack = create_pack(repo, "Goal")
    pack.briefing = Briefing(
        summary="Draft",
        claims=[Claim(text="Tests passed", status="completed", confidence="verified")],
    )
    with pytest.raises(ValidationError):
        save(repo, pack)
    with pytest.raises(ValidationError):
        FileState(path="../secret")
    with pytest.raises(ValueError):
        load(repo, "../../secret")


def test_storage_cannot_follow_symlink_or_overwrite_pack(repo, tmp_path_factory):
    pack = create_pack(repo, "Goal")
    save(repo, pack)
    with pytest.raises(FileExistsError):
        save(repo, pack)
    (repo / ".handoff" / "packs" / f"{pack.id}.json").unlink()
    outside = tmp_path_factory.mktemp("outside") / "pack.json"
    outside.write_text(pack.model_dump_json())
    (repo / ".handoff" / "packs" / f"{pack.id}.json").symlink_to(outside)
    with pytest.raises(ValueError):
        load(repo, pack.id)


def test_symlink_is_uncertain_without_reading_target(repo):
    (repo / "link.py").symlink_to("/etc/hosts")
    pack = create_pack(repo, "Goal")
    assert next(f for f in pack.snapshot.files if f.path == "link.py").sha256 is None
    assert validate_pack(repo, pack)["stale"]


def test_read_operations_do_not_create_storage_and_mode_changes_are_detected(repo):
    from handoff.store import list_packs

    assert list_packs(repo) == []
    assert not (repo / ".handoff").exists()
    pack = create_pack(repo, "Goal")
    (repo / "auth.py").chmod(0o755)
    assert validate_pack(repo, pack)["stale"]
