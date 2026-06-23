# AI Hotspot Intelligence Platform

## Active Development Direction

The default local path is now the v2 Operational Intelligence Loop. The legacy MVP has been retired as a runtime and survives only through migration backups and restore rehearsal:

- [Active plan](PLAN.md)
- [Active tasks](TASKS.md)
- [V2 implementation contract](docs/implementation-contract-v2.md)
- [Domain language](CONTEXT.md)
- [Architecture decisions](docs/adr/)

V2 uses Python 3.12, FastAPI, separate Worker and Scheduler processes, React with TypeScript, DeepSeek API, local embeddings, and a v2 SQLite schema. The default local commands below all target v2 and do not delete or migrate legacy data.

## Default Local Path

Create or refresh the Python 3.12 environment:

```powershell
uv python install 3.12
uv venv .venv-v2 --python 3.12
uv pip install --python .venv-v2\Scripts\python.exe fastapi uvicorn httpx
```

Install and run the React application through the project wrapper, which keeps npm cache access inside the workspace:

```powershell
.\scripts\npm-v2.ps1 --prefix frontend install
.\scripts\npm-v2.ps1 --prefix frontend run dev
.\scripts\npm-v2.ps1 --prefix frontend run build
.\scripts\npm-v2.ps1 --prefix frontend test
```

Start the default local development processes:

```powershell
.\scripts\dev-web.ps1
.\scripts\dev-worker.ps1
.\scripts\dev-scheduler.ps1
.\scripts\dev-frontend.ps1
```

Run the v2 Python tests:

```powershell
.\.venv-v2\Scripts\python.exe -m unittest discover -s tests_v2 -v
```

Run the migration dry-run, execution, and restore rehearsal commands:

```powershell
.\.venv-v2\Scripts\python.exe -m hotspot_v2.migration dry-run --legacy-db var\hotspot.db --v2-db var\hotspot-v2.db
.\.venv-v2\Scripts\python.exe -m hotspot_v2.migration execute --legacy-db var\hotspot.db --v2-db var\hotspot-v2.db --backup-dir var\migration-backups
.\.venv-v2\Scripts\python.exe -m hotspot_v2.migration restore --backup-path var\migration-backups\hotspot-backup.db --restore-path var\restored-hotspot.db
```

Run the current final gate locally:

```powershell
.\scripts\run-final-gate.ps1
```

Include the limited real-call smoke test in the same gate run:

```powershell
.\scripts\run-final-gate.ps1 -IncludeRealSmoke -EnvFile ".env" -EnvVarName "api_key" -ModelId "deepseek-v4-flash"
```

Run the deterministic brief smoke test through the full v2 path:

```powershell
.\.venv-v2\Scripts\python.exe -m unittest tests_v2.test_briefs -v
```

Run the limited real GitHub Changelog + DeepSeek smoke test only when you intentionally want a real-source, real-provider check:

```powershell
.\scripts\run-real-brief-smoke.ps1 -ApiKey "<deepseek-api-key>"
```

Or use a local secret file without placing the key in the current shell environment:

```powershell
.\scripts\run-real-brief-smoke.ps1 -SecretFile "C:\path\to\deepseek.key"
```

Or read the key directly from a local `.env` file:

```powershell
.\scripts\run-real-brief-smoke.ps1 -EnvFile ".env" -EnvVarName "api_key" -ModelId "deepseek-v4-flash"
```

## Legacy Runtime Retired

The legacy WSGI MVP runtime has been retired after migration audit and backup confirmation. Legacy backups are still produced by the migration workflow, and restore rehearsal is covered by the v2 migration tests rather than a separately runnable legacy server.
