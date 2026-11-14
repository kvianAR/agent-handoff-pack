import subprocess

import pytest


@pytest.fixture
def repo(tmp_path):
    def run(*args):
        return subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)

    run("init", "-b", "main")
    run("config", "user.name", "Handoff Test")
    run("config", "user.email", "test@example.invalid")
    (tmp_path / "auth.py").write_text("expiry = 60\n")
    run("add", ".")
    run("commit", "-m", "fixture")
    return tmp_path
