import json
import subprocess
from pathlib import Path


def test_generated_client_configuration_uses_installed_python_and_fixed_repo(repo):
    result = subprocess.run(
        ["handoff", "mcp-config", "--repo", str(repo)],
        capture_output=True,
        text=True,
        check=True,
    )
    config = json.loads(result.stdout)["mcpServers"]["agent-handoff-pack"]
    assert Path(config["command"]).is_absolute()
    assert config["args"] == ["-m", "handoff.cli", "serve", "--repo", str(repo.resolve())]
