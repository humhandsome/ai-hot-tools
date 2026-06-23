# AI Hot Tools

当前项目已经收敛成一个单用途应用：搜索 GitHub 上最近创建的热门 AI 工具仓库，并用 DeepSeek 将英文简介翻译成中文。

## Current Scope

- 前端：一个 React 单页，展示热门工具卡片、搜索配置、搜索缓存。
- 后端：FastAPI 提供 `trending-tools/search` 实时搜索接口。
- 翻译：对英文仓库简介调用 DeepSeek，失败时回退原文。

## Local Development

启动 Python 环境：

```powershell
uv python install 3.12
uv venv .venv-v2 --python 3.12
uv pip install --python .venv-v2\Scripts\python.exe fastapi uvicorn httpx
```

安装并运行前端：

```powershell
.\scripts\npm-v2.ps1 --prefix frontend install
.\scripts\npm-v2.ps1 --prefix frontend run dev
.\scripts\npm-v2.ps1 --prefix frontend run build
.\scripts\npm-v2.ps1 --prefix frontend test
```

启动本地服务：

```powershell
.\scripts\dev-web.ps1
.\scripts\dev-frontend.ps1
```

## Testing

运行 Python 测试：

```powershell
.\.venv-v2\Scripts\python.exe -m unittest discover -s tests_v2 -v
```

运行前端测试和构建：

```powershell
.\scripts\npm-v2.ps1 --prefix frontend test
.\scripts\npm-v2.ps1 --prefix frontend run build
```
