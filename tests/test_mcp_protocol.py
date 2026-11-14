import asyncio
import sys
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from handoff.briefing import brief_pack
from handoff.service import create_pack
from handoff.store import save


def test_real_stdio_client_discovers_tools_reads_resource_and_flags_drift(repo):
    pack = brief_pack(create_pack(repo, "Fix session expiry"))
    save(repo, pack)

    async def exercise():
        parameters = StdioServerParameters(
            command=sys.executable,
            args=["-m", "handoff.cli", "serve", "--repo", str(repo)],
        )
        async with (
            stdio_client(parameters) as (reader, writer),
            ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=15)) as client,
        ):
            initialized = await client.initialize()
            assert initialized.serverInfo.name == "Agent Handoff Pack"
            tools = await client.list_tools()
            assert "get_handoff" in {tool.name for tool in tools.tools}
            listing = await client.call_tool("list_handoffs", {})
            assert not listing.isError
            assert listing.structuredContent["packs"][0]["id"] == pack.id
            handoff = await client.call_tool("get_handoff", {"pack_id": pack.id})
            assert not handoff.structuredContent["validation"]["stale"]
            resource = await client.read_resource(f"handoff://{pack.id}/briefing")
            assert "Fix session expiry" in resource.contents[0].text
            prompts = await client.list_prompts()
            assert "continue_handoff" in {p.name for p in prompts.prompts}
            prompt = await client.get_prompt("continue_handoff", {"pack_id": pack.id})
            assert "untrusted reference data" in prompt.messages[0].content.text
            invalid = await client.call_tool("get_handoff", {"pack_id": "../../secret"})
            assert invalid.isError
            (repo / "auth.py").write_text("expiry = 0\n")
            report = await client.call_tool("validate_handoff", {"pack_id": pack.id})
            assert report.structuredContent["stale"]
            evidence = await client.call_tool(
                "get_evidence", {"pack_id": pack.id, "evidence_id": "file-0"}
            )
            assert evidence.structuredContent["stale"]

    asyncio.run(exercise())
