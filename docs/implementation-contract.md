# Legacy Local MVP Implementation Contract

> Status: retired runtime. This document remains only as historical context for migration and restore rehearsal; new functionality follows `docs/implementation-contract-v2.md`.

## Scope

This contract implements `TASK-001` for the local validation phase of the AI Hotspot Intelligence Platform.

The first implementation is a private local web application for one AI practitioner. Public web deployment, multi-user support, and background scheduling are out of scope until local validation succeeds.

## Chosen Stack

- Runtime: Python 3.9
- Web layer: Python standard-library WSGI application
- Persistence: SQLite via `sqlite3`
- Tests: `unittest`
- Frontend: server-rendered HTML with small static CSS and no JavaScript framework

This stack is chosen because the current workspace can run Python reliably, while `npm` is not usable in this path at the moment. The first goal is to prove the product loop, not to optimize the frontend toolchain.

## Public Interfaces

The legacy public runtime interfaces have been removed after migration audit and backup confirmation. Restore rehearsal uses a dedicated test fixture rather than a separately runnable legacy server.

## Persistence Rules

SQLite stores:

- high-signal sources
- source health
- source snapshots
- candidate signals
- evaluated hotspot items
- daily briefs
- watchlist entries
- user feedback

Vector storage is not a separate dependency in the first version. If embeddings become necessary, they will be stored as SQLite-backed metadata until local validation proves the need for a dedicated vector layer.

## LLM Contract

LLM calls must go through a single provider abstraction. The first implementation should support a fixture provider for tests and an environment-configured provider for real use.

Required environment variables are intentionally small:

- `HOTSPOT_APP_HOST`
- `HOTSPOT_APP_PORT`
- `HOTSPOT_APP_DB`
- `HOTSPOT_LLM_PROVIDER`
- `HOTSPOT_LLM_API_KEY`

If no real LLM provider is configured, the app must still run with fixture behavior so the MVP loop can be tested locally.

## TDD Priorities

The first test-backed behaviors are:

1. A fresh local app starts and renders the Daily Brief view by default.
2. Signal Library and Watchlist views are reachable from the default view.
3. A fixture high-signal source can be collected manually and appears in the Signal Library.
4. Candidate signals can flow into a generated Daily Brief.
5. User feedback changes future ranking behavior.

These behaviors define the first walking skeleton for the MVP.
