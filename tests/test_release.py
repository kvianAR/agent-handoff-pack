import importlib.util
import subprocess

from handoff.service import create_pack
from handoff.validate import validate_pack


def test_login_handoff_demo_uses_cli_and_mcp(tmp_path):
    from pathlib import Path

    path = Path(__file__).parents[1] / "examples" / "demo.py"
    spec = importlib.util.spec_from_file_location("handoff_demo", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = module.demo(tmp_path)
    assert report["initial_command_exit"] == 1
    assert report["stale_claim_detected"]
    assert report["fixed_command_exit"] == 0
    assert report["mcp_review"] == "approved"


def test_shallow_history_reports_uncertain_identity(repo, tmp_path_factory):
    destination = tmp_path_factory.mktemp("clone-parent") / "clone"
    subprocess.run(
        ["git", "clone", "--depth", "1", repo.as_uri(), str(destination)],
        check=True,
        capture_output=True,
    )
    report = validate_pack(destination, create_pack(repo, "Goal"))
    assert report["identity_uncertain"]
    assert not report["foreign_repository"]


def test_unrelated_repository_is_flagged(repo, tmp_path_factory):
    foreign = tmp_path_factory.mktemp("foreign")

    def git(*args):
        subprocess.run(["git", "-C", str(foreign), *args], check=True, capture_output=True)

    git("init", "-b", "main")
    git("config", "user.name", "Other Repository")
    git("config", "user.email", "other@example.invalid")
    (foreign / "unrelated.py").write_text("different_repository = True\n")
    git("add", ".")
    git("commit", "-m", "different root")
    report = validate_pack(foreign, create_pack(repo, "Goal"))
    assert report["foreign_repository"]
    assert report["stale"]
