import sys
from pathlib import Path
import asyncio

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
sys.path.insert(0, str(SRC))

from open_llm_vtuber.mcpp.server_registry import ServerRegistry
from open_llm_vtuber.mcpp.mcp_client import MCPClient


async def main():
    sr = ServerRegistry()
    async with MCPClient(sr) as client:
        try:
            tools = await client.list_tools('windows-file')
            print('TOOLS:', [t.name for t in tools])
            res = await client.call_tool('windows-file', 'list_dir', {'path': None})
            print('CALL RESULT:', res)
        except Exception as e:
            print('ERROR:', e)


if __name__ == '__main__':
    asyncio.run(main())
