# MUST be at the very top of the file, before any other imports
import os
import sys

# Redirect stdout to stderr for anything that bypasses our controls
real_stdout = sys.stdout
sys.stdout = sys.stderr

# Now safe to import other modules
import logging
import shutil
import json
import base64
from pathlib import Path
from typing import Optional
from mcp.server.fastmcp import FastMCP, Context

# Configure logging to stderr
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger("windows-file-mcp")

# Restore stdout for MCP protocol messages only
sys.stdout = real_stdout
sys.stdout.reconfigure(line_buffering=True)

# Initialize MCP server
mcp = FastMCP("windows-file")

# Determine default allowed roots: project root and user's Documents
THIS_DIR = Path(__file__).resolve()
PROJECT_ROOT = THIS_DIR
for _ in range(6):
    if (PROJECT_ROOT / 'run_server.py').exists() or (PROJECT_ROOT / 'pyproject.toml').exists():
        break
    PROJECT_ROOT = PROJECT_ROOT.parent
DEFAULT_ROOTS = [PROJECT_ROOT, Path.home() / "Documents"]

# Allow overriding via environment variable WINDOWS_FILE_MCP_ROOTS (semicolon-separated)
env_roots = os.environ.get('WINDOWS_FILE_MCP_ROOTS')
if env_roots:
    allowed_roots = [Path(p).expanduser().resolve() for p in env_roots.split(';') if p]
else:
    allowed_roots = [r.resolve() for r in DEFAULT_ROOTS if r.exists()]
    if not allowed_roots:
        allowed_roots = [Path.cwd().resolve()]

logger.info(f"Allowed roots for windows-file-mcp: {allowed_roots}")

def _resolve_target(path_str: Optional[str]) -> Path:
    """Resolve a user-specified path to an absolute Path and validate it's within allowed roots.

    If path_str is None or empty, return the first allowed root.
    """
    if not path_str:
        return allowed_roots[0]

    p = Path(path_str)
    if not p.is_absolute():
        # Treat relative paths as relative to first allowed root
        p = allowed_roots[0] / p

    p = p.resolve()
    for root in allowed_roots:
        try:
            if str(p).startswith(str(root)):
                return p
        except Exception:
            continue
    raise PermissionError(f"Access to path is not allowed: {p}")

def _entry_info(p: Path) -> dict:
    st = p.stat()
    return {
        "name": p.name,
        "path": str(p),
        "is_dir": p.is_dir(),
        "size": st.st_size,
        "mtime": int(st.st_mtime)
    }

@mcp.resource("windows-file://roots")
def get_allowed_roots() -> str:
    return json.dumps([str(p) for p in allowed_roots])

@mcp.tool()
async def list_dir(path: Optional[str], ctx: Context) -> dict:
    """列出目录下的条目。path 可为相对或绝对路径（受限于 allowed_roots）。
    返回包含名称、路径、是否为目录、尺寸、修改时间的列表。
    """
    try:
        target = _resolve_target(path)
        if not target.exists():
            return {"status": "error", "message": "Path does not exist", "path": str(target)}

        if not target.is_dir():
            return {"status": "error", "message": "Path is not a directory", "path": str(target)}

        entries = [_entry_info(p) for p in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name))]
        ctx.info(f"Listed {len(entries)} entries in {target}")
        return {"status": "success", "path": str(target), "entries": entries}

    except PermissionError as e:
        ctx.error(str(e))
        raise
    except Exception as e:
        ctx.error(str(e))
        raise

@mcp.tool()
async def read_file(path: str, max_bytes: int = 200_000, ctx: Context = None) -> dict:
    """读取文件内容。如果为二进制则以 base64 编码返回（字段 `binary` 为 true）。
    注意：出于安全和性能考虑，默认最大读取 200KB。
    """
    try:
        target = _resolve_target(path)
        if not target.exists() or not target.is_file():
            return {"status": "error", "message": "File not found", "path": str(target)}

        size = target.stat().st_size
        if size > max_bytes:
            return {"status": "error", "message": "File too large", "size": size}

        data = target.read_bytes()
        try:
            text = data.decode('utf-8')
            return {"status": "success", "path": str(target), "binary": False, "content": text}
        except Exception:
            b64 = base64.b64encode(data).decode('ascii')
            return {"status": "success", "path": str(target), "binary": True, "content_base64": b64}

    except PermissionError as e:
        if ctx: ctx.error(str(e))
        raise
    except Exception as e:
        if ctx: ctx.error(str(e))
        raise

@mcp.tool()
async def write_file(path: str, content: str, encoding: str = 'utf-8', overwrite: bool = True, ctx: Context = None) -> dict:
    """写入文本文件。路径受限。content 为字符串（如果要写入二进制，请先用 base64 编码并解码后写入）。"""
    try:
        target = _resolve_target(path)
        if target.exists() and target.is_dir():
            return {"status": "error", "message": "Target is a directory", "path": str(target)}

        if target.exists() and not overwrite:
            return {"status": "error", "message": "Target exists and overwrite is False", "path": str(target)}

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding=encoding)
        if ctx: ctx.info(f"Wrote file: {target}")
        return {"status": "success", "path": str(target)}

    except PermissionError as e:
        if ctx: ctx.error(str(e))
        raise
    except Exception as e:
        if ctx: ctx.error(str(e))
        raise

@mcp.tool()
async def make_dir(path: str, ctx: Context = None) -> dict:
    try:
        target = _resolve_target(path)
        if target.exists():
            return {"status": "exists", "path": str(target)}
        target.mkdir(parents=True, exist_ok=True)
        if ctx: ctx.info(f"Created directory: {target}")
        return {"status": "success", "path": str(target)}
    except Exception as e:
        if ctx: ctx.error(str(e))
        raise

@mcp.tool()
async def delete(path: str, recursive: bool = False, ctx: Context = None) -> dict:
    try:
        target = _resolve_target(path)
        if not target.exists():
            return {"status": "error", "message": "Path does not exist", "path": str(target)}
        if target.is_dir():
            if recursive:
                shutil.rmtree(target)
            else:
                target.rmdir()
        else:
            target.unlink()
        if ctx: ctx.info(f"Deleted: {target}")
        return {"status": "success", "path": str(target)}
    except Exception as e:
        if ctx: ctx.error(str(e))
        raise

@mcp.tool()
async def move(src: str, dst: str, overwrite: bool = False, ctx: Context = None) -> dict:
    try:
        s = _resolve_target(src)
        d = _resolve_target(dst)
        if d.exists():
            if overwrite:
                if d.is_dir():
                    shutil.rmtree(d)
                else:
                    d.unlink()
            else:
                return {"status": "error", "message": "Destination exists", "path": str(d)}
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(s), str(d))
        if ctx: ctx.info(f"Moved {s} -> {d}")
        return {"status": "success", "src": str(s), "dst": str(d)}
    except Exception as e:
        if ctx: ctx.error(str(e))
        raise

@mcp.tool()
async def copy(src: str, dst: str, overwrite: bool = False, ctx: Context = None) -> dict:
    try:
        s = _resolve_target(src)
        d = _resolve_target(dst)
        if not s.exists():
            return {"status": "error", "message": "Source not found", "path": str(s)}
        if d.exists() and not overwrite:
            return {"status": "error", "message": "Destination exists", "path": str(d)}
        d.parent.mkdir(parents=True, exist_ok=True)
        if s.is_dir():
            shutil.copytree(s, d, dirs_exist_ok=overwrite)
        else:
            shutil.copy2(s, d)
        if ctx: ctx.info(f"Copied {s} -> {d}")
        return {"status": "success", "src": str(s), "dst": str(d)}
    except Exception as e:
        if ctx: ctx.error(str(e))
        raise

@mcp.tool()
async def open_path(path: Optional[str], ctx: Context = None) -> dict:
    """在系统资源管理器中打开路径（Windows 使用 os.startfile）。"""
    try:
        target = _resolve_target(path)
        if not target.exists():
            return {"status": "error", "message": "Path does not exist", "path": str(target)}
        if os.name == 'nt':
            os.startfile(str(target))
            if ctx: ctx.info(f"Opened in explorer: {target}")
            return {"status": "success", "path": str(target)}
        else:
            return {"status": "error", "message": "open_path only supported on Windows"}
    except Exception as e:
        if ctx: ctx.error(str(e))
        raise

if __name__ == "__main__":
    logger.info("Starting windows-file MCP server")
    mcp.run()
