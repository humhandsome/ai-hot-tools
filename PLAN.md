# Operational Intelligence Loop Plan

## Current State

The existing MVP proves the main product vocabulary and walking-skeleton workflow with fixture-oriented tests. It remains available as a comparison and migration-validation path, but it has not completed local validation and is not the default architecture for further feature development.

The next phase builds an **Operational Intelligence Loop**: a private, real-source system that retains signal history, detects meaningful developments, produces evidence-backed research with DeepSeek, and exposes the workflow through a React application.

## Phase Objective

Turn real high-signal source activity into:

1. persistent Candidate Signals and Source Snapshots;
2. rule-detected Signal Developments;
3. cross-source Intelligence Topics;
4. evidence-constrained AI Hotspot Intelligence;
5. limited-capacity Daily Briefs;
6. versioned on-demand Deep Dive Reports;
7. visible jobs, failures, coverage, and model cost.

This phase improves functionality before the deferred seven-day Local Validation period.

## First Milestone

Build one complete vertical slice using the official GitHub Changelog RSS feed:

1. Configure and view the source in React.
2. Create a collection Job through `/api/v1`.
3. Execute the Job in a Worker.
4. Incrementally retain Candidate Signals and Source Snapshots.
5. Apply source publication time and detect Signal Developments.
6. Create or associate Intelligence Topics using deterministic matching and local embeddings.
7. Use DeepSeek API to produce schema-validated, evidence-backed research conclusions.
8. Generate the new Daily Brief structure.
9. Display the Brief, evidence, Job status, and Operations Records in React.

The milestone is complete only when the full path works without depending on legacy WSGI routes or fixture-only processing. After this milestone passes its gate, v2 becomes the default local path while the legacy MVP remains separately runnable for comparison and migration rehearsal.

## Architecture

- **Runtime**: Python 3.12 and Node.js 22.
- **Web/API**: FastAPI JSON API under `/api/v1`.
- **Frontend**: React, TypeScript, Vite, and React Query.
- **Processes**: separate Web, Worker, and Scheduler processes.
- **Persistence**: SQLite v2 schema plus a persistent SQLite Job Queue.
- **Research Provider**: DeepSeek API with configurable model identifiers.
- **Similarity**: CPU-capable local multilingual embeddings with deterministic fallback.
- **Secrets**: environment or local secret references; never returned by the API.
- **Migration**: short-lived parallel v2 path, then explicit replacement without long-term dual writes.

## Core Processing Flow

1. Scheduler or user creates an idempotent collection Job.
2. Source Adapter fetches structured source data.
3. Collection resolves stable Candidate Signal identity.
4. Collection appends a Source Snapshot instead of overwriting history.
5. Deterministic rules identify meaningful Signal Developments.
6. Briefing Window eligibility uses source publication time or Signal Development time.
7. Deterministic and embedding similarity propose Intelligence Topic relationships.
8. DeepSeek confirms topic relationships and produces evidence-constrained research.
9. Eligibility gates reject weak-evidence or low-impact conclusions.
10. Multidimensional ranking and diversity constraints build the Daily Brief.
11. Failed high-priority research appears separately as Needs Review.

## Delivery Sequence

### Phase A: V2 Foundation

- Establish Python 3.12 and Node.js 22 project environments.
- Create FastAPI, React, Worker, and Scheduler entry points.
- Create only the first-slice v2 persistence, Job Queue, and Operations Record foundations; defer legacy migration implementation until the replacement phase.
- Keep the legacy MVP runnable but frozen for new features.

### Phase B: GitHub Changelog Vertical Slice

- Implement configurable generic RSS/Atom collection.
- Retain stable Candidate Signals and append Source Snapshots.
- Detect publication-time eligibility and Signal Developments.
- Add Intelligence Topics, local embeddings, and deterministic fallback.
- Integrate DeepSeek structured research and Needs Review degradation.
- Generate and display the new Daily Brief.
- Make v2 the default local path after the complete first-slice gate passes.

### Phase C: Complete Operational Product

- Add versioned Deep Dive Reports with retained additional evidence.
- Add generic JSON/REST and GitHub adapters plus specialized source adapters.
- Restore Watchlist, Interest Profile, and User Feedback on the v2 model.
- Add real Scheduler orchestration, retries, retention cleanup, and Operations UI.

### Phase D: Retire MVP

- Dry-run and validate conservative v2 data migration.
- Confirm the expanded v2 default path passes the complete evaluation gate.
- Stop legacy writes and remove legacy WSGI routes after migration validation and backup confirmation.
- Begin the deferred seven-day Local Validation only after the user chooses to do so.

## Daily Brief Contract

- **Top Intelligence**: up to 8 complete AI Hotspot Intelligence conclusions.
- **Watchlist Developments**: up to 3 eligible developments not selected for Top Intelligence.
- **Needs Review**: up to 3 high-priority topics without a valid research conclusion.
- **Coverage Note**: source coverage, research coverage, and material source failures.

The Brief does not fill unused capacity with ineligible content. One Intelligence Topic may appear at most once in a Brief, with source and category diversity limits.

## Phase Completion Criteria

1. Repeated collection preserves history and detects meaningful developments.
2. Related source items retain individual identity while associating with one Intelligence Topic.
3. Briefing Window behavior excludes stale first discoveries and includes new developments.
4. DeepSeek produces schema-valid conclusions that cite retained evidence.
5. Failed high-priority research retries and degrades into Needs Review.
6. Daily Brief generation obeys eligibility, capacity, ranking, and diversity rules.
7. Deep Dives retain additional evidence and version history.
8. Web, Worker, and Scheduler run separately with recoverable idempotent Jobs.
9. React covers Briefs, Library, Topics, Sources, Jobs, Deep Dives, Settings, and Operations.
10. V2 migration supports dry-run validation and preserves a read-only legacy backup.
11. Unit, integration, API contract, and critical React flow tests pass.
12. One fixture-backed and one limited real-call end-to-end smoke test pass.

## Deferred

- Seven-day Local Validation execution
- Public deployment
- Multi-user accounts and permissions
- Notifications and subscriptions
- Broad web crawling
- Long-term dual writes
- Redis, Celery, or an external vector database before local scale requires them
