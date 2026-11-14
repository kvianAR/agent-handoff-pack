import json
import subprocess
import sys

from handoff.commands import record
from handoff.models import SessionInput
from handoff.redact import redact_data, redact_text
from handoff.service import create_pack
from handoff.session import attach_session
from handoff.store import load, save


def test_redaction_covers_structured_and_embedded_credentials():
    values = [
        'password="phrase with spaces"',
        "token=exampleSecret123",
        "Bearer abc.def.ghi",
        "postgres://user:secret@localhost/db",
        "ghp_" + "a" * 30,
        "-----BEGIN PRIVATE KEY-----\nprivate material\n-----END PRIVATE KEY-----",
    ]
    redacted = [redact_text(value) for value in values]
    assert all("REDACTED" in value for value in redacted)
    assert "phrase with spaces" not in redacted[0]
    assert redact_data({"token": "sensitive"}) == {"token": "[REDACTED]"}
    assert redact_data({"command": ["tool", "--token", "sensitive"]})["command"][-1] == "[REDACTED]"
    assert redact_text(redacted[0]) == redacted[0]


def test_sensitive_tracked_files_are_omitted_from_patch_and_fingerprints(repo):
    (repo / ".env").write_text("PASSWORD=oldsecret\n")
    subprocess.run(["git", "-C", str(repo), "add", ".env"], check=True, capture_output=True)
    subprocess.run(
        ["git", "-C", str(repo), "commit", "-m", "env fixture"], check=True, capture_output=True
    )
    (repo / ".env").write_text("PASSWORD=newsecret\n")
    pack = create_pack(repo, "Goal")
    assert ".env" not in {file.path for file in pack.snapshot.files}
    assert "oldsecret" not in pack.snapshot.diff
    assert "newsecret" not in pack.snapshot.diff


def test_session_and_command_secrets_are_redacted_before_save(repo):
    pack = attach_session(
        create_pack(repo, "password=goalSecret"),
        SessionInput(transcript='api_key="transcriptSecret"'),
    )
    path = save(repo, pack)
    data = path.read_text()
    assert "goalSecret" not in data
    assert "transcriptSecret" not in data
    assert "REDACTED" in load(repo).goal
    evidence = record(repo, [sys.executable, "-c", "print('password=outputSecret')"])
    saved = json.loads((repo / ".handoff" / "commands" / f"{evidence.id}.json").read_text())
    assert "outputSecret" not in json.dumps(saved)
