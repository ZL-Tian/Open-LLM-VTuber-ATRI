import sys
from pathlib import Path
import asyncio

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src'
sys.path.insert(0, str(SRC))

from open_llm_vtuber.mcpp.server_registry import ServerRegistry
from open_llm_vtuber.mcpp.mcp_client import MCPClient
from open_llm_vtuber.mcpp.tool_manager import ToolManager
from open_llm_vtuber.mcpp.tool_executor import ToolExecutor
from open_llm_vtuber.mcpp.types import FormattedTool


async def main():
    sr = ServerRegistry()
    mc = MCPClient(sr)

    # Create a minimal ToolManager with a single tool
    formatted = {
        'list_dir': FormattedTool(input_schema={'properties': {'path': {}}, 'required': []}, related_server='windows-file', description='List directory')
    }
    tm = ToolManager(initial_tools_dict=formatted)
    te = ToolExecutor(mc, tm)

    is_error, text_content, metadata, content_items = await te.run_single_tool('list_dir', 'testid', {'path': None})
    print('RESULT', is_error, text_content, metadata, content_items)


if __name__ == '__main__':
    asyncio.run(main())
