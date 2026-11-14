import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from handoff.ai import ai_briefing
from handoff.service import create_pack


@pytest.fixture
def provider(monkeypatch):
    state = {"status": 200, "content": "{}", "requests": []}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state["requests"].append(
                json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            )
            self.send_response(state["status"])
            self.end_headers()
            self.wfile.write(
                json.dumps({"choices": [{"message": {"content": state["content"]}}]}).encode()
            )

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("HANDOFF_AI_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("HANDOFF_AI_MODEL", "fixture-model")
    monkeypatch.delenv("HANDOFF_AI_API_KEY", raising=False)
    yield state
    server.shutdown()
    server.server_close()
    thread.join()


def response(**changes):
    claim = {
        "text": "Inspect the captured diff",
        "status": "pending",
        "confidence": "inferred",
        "evidence_ids": ["git-diff"],
    }
    claim.update(changes)
    return json.dumps(
        {
            "summary": "Inspect session expiry",
            "claims": [claim],
            "next_steps": ["Inspect auth.py"],
            "source": "ai",
        }
    )


def test_provider_round_trip_uses_evidence_and_schema(repo, provider):
    provider["content"] = response()
    pack = create_pack(repo, "Fix expiry")
    result = ai_briefing(pack)
    assert result.briefing.source == "ai"
    assert result.parent_id == pack.id
    request = provider["requests"][0]
    prompt = json.loads(request["messages"][1]["content"])
    assert prompt["goal"] == "Fix expiry"
    assert "briefing_schema" in prompt


@pytest.mark.parametrize(
    "change",
    [
        {"confidence": "verified"},
        {"evidence_ids": []},
        {"evidence_ids": ["invented"]},
    ],
)
def test_ai_rejects_unsupported_claims(repo, provider, change):
    provider["content"] = response(**change)
    with pytest.raises(ValueError):
        ai_briefing(create_pack(repo, "Fix expiry"))


def test_ai_rejects_malformed_output_and_http_failure(repo, provider):
    pack = create_pack(repo, "Fix expiry")
    provider["content"] = "not JSON"
    with pytest.raises(ValueError, match="invalid structured"):
        ai_briefing(pack)
    provider["status"] = 401
    with pytest.raises(ValueError, match="HTTP 401"):
        ai_briefing(pack)
