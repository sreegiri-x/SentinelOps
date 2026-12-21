"""Manual/CI SDK transport smoke check against a running synthetic-only API."""
import asyncio
import sys
import os
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    server = StdioServerParameters(command=sys.executable, args=['-m', 'sentinelops.mcp_server'], env={'SENTINELOPS_VIEWER_TOKEN': os.getenv('SENTINELOPS_VIEWER_TOKEN', '')})
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            listed = await session.list_tools()
            assert {tool.name for tool in listed.tools} == {'list_alerts', 'list_incidents', 'get_incident', 'list_assets'}
            for name in ('list_alerts', 'list_incidents', 'list_assets'):
                result = await session.call_tool(name, {'limit': 2})
                assert not result.isError, name
                page = result.structuredContent
                assert page and 0 < len(page["items"]) <= 2, name
                if name == "list_incidents":
                    ident = page["items"][0]["id"]
                    detail = await session.call_tool("get_incident", {"id": ident})
                    assert not detail.isError and detail.structuredContent["events"]
                    assert detail.structuredContent["incident"]["id"] == ident
            oversized = await session.call_tool("list_alerts", {"limit": 51})
            assert oversized.isError
            invalid = await session.call_tool('get_incident', {'id': '../not-an-id'})
            assert invalid.isError
            print('MCP stdio smoke check passed')


if __name__ == '__main__':
    asyncio.run(main())
