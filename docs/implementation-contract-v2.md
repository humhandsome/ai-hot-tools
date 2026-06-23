# Operational Intelligence Loop V2 Implementation Contract

## Scope

V2 is a private local operational intelligence system. It replaces the MVP walking skeleton after a short-lived parallel migration period. Public deployment, multi-user permissions, notifications, and seven-day Local Validation execution remain outside this implementation contract.

## Runtime and Processes

- Python 3.12
- Node.js 22
- FastAPI Web/API process
- SQLite-backed Worker process
- Scheduler process that creates Jobs
- React + TypeScript + Vite frontend

The Web process does not execute long-running collection, research, Deep Dive, cleanup, or Brief generation work.

## API Contract

All v2 resources live under `/api/v1`.

Initial resources:

- `/health`
- `/sources`
- `/candidate-signals`
- `/intelligence-topics`
- `/research-runs`
- `/daily-briefs`
- `/deep-dives`
- `/jobs`
- `/operations`
- `/settings`
- `/watchlist`
- `/feedback`

Long-running actions return `202 Accepted` and a persistent `job_id`. API responses expose domain resources rather than raw database rows.

Candidate Signal detail is available at `/candidate-signals/{signal_id}`. The detail response includes the stable signal identity, current Briefing Window eligibility, eligibility time basis, confidence reason, and persisted Signal Development records with their `rule_id`, reason, and occurrence time.

Signal Development detail includes persisted metadata for compared observations and configured thresholds when a rule depends on cross-source corroboration, material change comparison, or adoption-signal growth.

Intelligence Topic listing is available at `/intelligence-topics`. Each topic includes persisted topic relationships with method, similarity score, threshold, review status, reason, and the related Candidate Signal identity needed to explain why the relationship was proposed.

Configured sources may use RSS/Atom, generic JSON/REST, or GitHub structured adapters. Collection persists the same Candidate Signal, Source Snapshot, evidence URL, and adoption-signals contract across adapters, while source responses expose only secret status rather than secret values.

Specialized adapters may extend the common contract where source semantics differ materially. Hacker News preserves story identifiers plus score and comment adoption semantics, while arXiv preserves entry identifiers and publication time without falling back to browser collection.

Research processing is available at `/research-runs`. Creating a run returns `202 Accepted` with a persistent `research_run_id` and `job_id`; listing runs exposes Research Status, pre-research priority inputs and decision, validated conclusions, deterministic facts for needs-review runs, and redacted provider credential status only.

Daily Briefs are available at `/daily-briefs`. Creating a brief returns `202 Accepted` with a persistent job identifier; listing briefs exposes immutable generated sections for Top Intelligence, Watchlist Developments, Needs Review, plus a coverage note with source and research coverage and material failures.

Deep Dives are available at `/deep-dives`. Creating a deep dive returns `202 Accepted` with a persistent job identifier and creates a new immutable version; supported adapters may retain additional evidence before citation, while unsupported source kinds fail visibly without creating an alternate collection path.

Watchlist and feedback workflow is available at `/watchlist` and `/feedback`. Watchlist and feedback affect only eligible-item ordering through bounded personalization, cannot bypass evidence or practical-impact gates, and may populate Watchlist Developments separately from Top Intelligence.

Settings are available at `/settings`. The resource manages editable non-secret scheduling and product configuration such as briefing window, model IDs, ranking thresholds, collection schedules, brief schedule, and secret-reference names, while the UI exposes only configured or missing status for required secrets.

Retention and governance are enforced through cleanup jobs. Unreferenced source snapshots expire by rule, raw model payloads and old operations records are scrubbed or deleted by age, replacement-version embeddings are only deleted after newer rebuilt versions exist, and `/operations` exposes collection changes, development totals, research coverage, retry counts, model cost, retention runs, and failures.

## Persistence Contract

V2 stores stable Candidate Signal identity separately from repeated Source Snapshots. Signal Developments, Intelligence Topics, research conclusions, Daily Brief Items, and Deep Dive versions remain distinct persisted concepts.

All time values are stored in UTC with source publication time, observation time, and development time kept separate.

## Research Contract

- DeepSeek is the first real research and writing Provider.
- Model identifiers are configurable and never hard-coded to deprecated aliases.
- Research output must pass a versioned structured schema.
- Research output may interpret retained Signal Evidence but cannot invent or alter it.
- Raw model calls record prompt version, evidence references, token usage, latency, retry state, and estimated cost.
- Fixture Provider remains available for deterministic tests.

## Embedding Contract

Local multilingual embeddings run on CPU by default. Stored vectors include model name and version. Embedding failure degrades to deterministic URL, entity, and title similarity without blocking the operational loop.

## Secret Contract

Secrets are loaded from environment or local secret references and never stored in SQLite or returned through the API. The UI may display only whether a required secret is configured.

## Migration Contract

V2 uses an independent schema. Migration supports dry-run reporting, preserves a read-only legacy backup, converts legacy Candidate Signals into stable signals with an initial snapshot, and treats legacy hotspots only as historical Brief presentations.

## Required Commands

The implementation must provide documented commands for:

- starting the FastAPI Web/API process;
- starting the Worker;
- starting the Scheduler;
- starting the React development server;
- building the React application;
- running Python tests;
- running frontend tests;
- running migration dry-run and execution;
- running a fixture end-to-end smoke test;
- running an explicitly invoked limited real-source and real-provider smoke test.
