import os
import sys
import asyncio
import importlib
from pathlib import Path
import tempfile


def run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


def test_basic_file_ops(tmp_path, monkeypatch):
    # Ensure MCP package source is importable
    pkg_src = Path('mcp_tools/windows-file-mcp/src').resolve()
    sys.path.insert(0, str(pkg_src))

    # Limit allowed roots to the temporary path for safety
    monkeypatch.setenv('WINDOWS_FILE_MCP_ROOTS', str(tmp_path))

    fm = importlib.import_module('windows_file_mcp.file_manager')

    # Create a directory
    sub = tmp_path / 'subdir'
    res = run(fm.make_dir(str(sub)))
    assert res['status'] in ('success', 'exists')

    # Write a file
    f = sub / 'hello.txt'
    res = run(fm.write_file(str(f), 'hello world'))
    assert res['status'] == 'success'

    # Read the file
    res = run(fm.read_file(str(f)))
    assert res['status'] == 'success'
    assert res.get('binary') is False
    assert 'hello world' in res.get('content', '')

    # Copy file
    copy_to = sub / 'copy.txt'
    res = run(fm.copy(str(f), str(copy_to), overwrite=True))
    assert res['status'] == 'success'

    # Move file
    moved = sub / 'moved.txt'
    res = run(fm.move(str(copy_to), str(moved), overwrite=True))
    assert res['status'] == 'success'

    # List directory
    res = run(fm.list_dir(str(sub)))
    assert res['status'] == 'success'
    names = [e['name'] for e in res['entries']]
    assert 'hello.txt' in names and 'moved.txt' in names

    # Delete files
    res = run(fm.delete(str(moved)))
    assert res['status'] == 'success'
    res = run(fm.delete(str(f)))
    assert res['status'] == 'success'

    # open_path may be platform-specific; skip on non-Windows
    if os.name == 'nt':
        res = run(fm.open_path(str(sub)))
        assert res['status'] == 'success'
