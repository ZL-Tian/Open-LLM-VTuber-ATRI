# windows-file-mcp

一个用于在受限根目录下对 Windows 文件系统进行基本操作的 MCP 工具（列出、读写、拷贝、移动、删除、在资源管理器中打开）。

配置:
- 通过环境变量 `WINDOWS_FILE_MCP_ROOTS` 设置允许访问的根目录，使用分号分隔。
  例如: `D:\atri-helper\Open-LLM-VTuber-ATRI;C:\Users\You\Documents`

示例用法 (MCP 调用):
- `list_dir(path)`
- `read_file(path)`
- `write_file(path, content)`
- `copy(src, dst)`
- `move(src, dst)`
- `delete(path, recursive=True)`
- `open_path(path)`

注意: 默认只允许访问项目根和用户的 `Documents` 目录以减少风险。
