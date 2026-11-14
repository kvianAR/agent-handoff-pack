import asyncio

from handoff.mcp_server import create_server
from handoff.service import create_pack
from handoff.store import save


def test_mcp_tools_are_scoped_read_only_and_flag_drift(repo):
    pack = create_pack(repo, "Fix expiry")
    save(repo, pack)
    server = create_server(repo)

    async def exercise():
        tools = await server.list_tools()
        assert {t.name for t in tools} == {
            "list_handoffs",
            "get_handoff",
            "validate_handoff",
            "get_evidence",
            "get_context",
        }
        assert all(t.annotations.readOnlyHint for t in tools)
        # SDK returns both text and structured content for dictionary tools.
        result = await server.call_tool("get_handoff", {"pack_id": pack.id})
        structured = result[1]
        assert structured["goal"] == "Fix expiry"
        assert not structured["validation"]["stale"]
        (repo / "auth.py").write_text("changed")
        drift = await server.call_tool("validate_handoff", {"pack_id": pack.id})
        assert drift[1]["stale"]
        evidence = await server.call_tool("get_evidence", {"evidence_id": "file-0"})
        assert evidence[1]["stale"]

    asyncio.run(exercise())
