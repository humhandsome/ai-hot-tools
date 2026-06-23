# Operational Intelligence Loop Tasks

These tasks implement the active plan in `PLAN.md`. The previous MVP is a frozen comparison and migration source; new functionality belongs in v2.

## Definition of Done

The following applies to every task:

- [x] New behavior has automated tests at the appropriate unit, integration, API contract, or React level.
- [x] Relevant Python and frontend test suites pass.
- [x] API and UI behavior use domain language from `CONTEXT.md` and do not expose raw database rows.
- [x] Commands, configuration, and operational behavior introduced by the task are documented.
- [x] Deterministic test suites do not require network access or real Provider credentials; explicitly marked real-source or real-Provider smoke tests run separately.

## Milestone 1: GitHub Changelog End-to-End Slice

### OIL-001: Bootstrap the Independent V2 Runtime and Contracts

**Depends on**: None

Create Python 3.12 and Node.js 22 project environments with FastAPI, React, TypeScript, Vite, React Query, Worker, and Scheduler entry points. Establish shared `/api/v1` validation, pagination, and error contracts. Configure npm to use project-accessible paths and keep the legacy MVP runnable.

**Acceptance criteria**

- [x] V2 Web, Worker, Scheduler, React development, React production build, and test commands are documented.
- [x] FastAPI exposes `/api/v1/health` using the shared response and error contracts.
- [x] React renders a v2 application shell and reaches the health endpoint.
- [x] FastAPI serves the built React application for local production-mode use.
- [x] Shared pagination, validation-error, and application-error shapes have API contract tests.
- [x] V2 entry points start without importing or calling legacy WSGI routes.

### OIL-002: Create Core V2 Persistence for the First Slice

**Depends on**: OIL-001

Create only the v2 persistence needed by the GitHub Changelog slice: configured sources and settings, stable Candidate Signals, Source Snapshots, Signal Developments, Intelligence Topics and proposed relationships, research runs and conclusions, Daily Briefs and items, Jobs, Operations Records, LLM calls, and embeddings. Deep Dive, Watchlist, User Feedback, and legacy migration persistence belong to their later tasks.

**Acceptance criteria**

- [x] Repeated observations can reference one stable Candidate Signal by source external ID or canonical URL.
- [x] Source Snapshots and referenced Signal Evidence are immutable after creation except for explicit retention deletion.
- [x] Source publication time, observation time, and development time are distinct UTC values.
- [x] Domain repositories round-trip the first-slice resources without exposing database rows to API serializers.
- [x] Schema creation and upgrade tests run against an empty database and a prior v2 schema fixture.
- [x] No migration command writes to legacy MVP tables in this task.

### OIL-003: Add the Persistent Job Queue and Process Contracts

**Depends on**: OIL-002

Implement SQLite-backed Jobs and enforce separate Web, Worker, and Scheduler responsibilities.

**Acceptance criteria**

- [x] Jobs record type, payload reference, status, stage, attempts, errors, timestamps, and idempotency key.
- [x] `/api/v1/jobs` and `/api/v1/jobs/{id}` expose persistent Job state using the shared API contracts.
- [x] A queue integration test proves that a Worker can claim, execute, retry, and complete a representative Job.
- [x] Two enqueue attempts with the same active idempotency key produce one active Job.
- [x] A Worker interruption and retry do not duplicate the representative Job's domain record.
- [x] The Scheduler entry point can enqueue Jobs but does not import or execute Worker handlers.

### OIL-004: Deliver the GitHub Changelog Collection Slice

**Depends on**: OIL-003

Implement configurable RSS/Atom collection and use GitHub Changelog RSS as the first real source. Deliver the Sources, Jobs, Operations, and initial Signal Library paths through React, `/api/v1`, Jobs, Worker execution, and v2 persistence.

**Acceptance criteria**

- [x] A source can be created, edited, enabled, disabled, and manually collected through React and `/api/v1/sources`.
- [x] Manual collection returns `202 Accepted` with a persistent `job_id`.
- [x] RSS entries normalize publication time, canonical URL, source external ID, title, excerpt, categories, and evidence URL.
- [x] Every successful source-item observation appends a Source Snapshot and never duplicates the Candidate Signal.
- [x] Unchanged observations are marked unchanged and do not create Signal Developments.
- [x] `/api/v1/candidate-signals` and `/api/v1/operations` expose collected signals and collection records; React shows source state, Job progress, counts, failures, and collected Candidate Signals.
- [x] Operations Records distinguish discovered, created, changed, and unchanged entries.
- [x] A fixture-backed collection integration test passes without network access.

### OIL-005: Deliver First-Slice Developments and Briefing Eligibility

**Depends on**: OIL-004

Implement the deterministic Signal Development and Briefing Window rules that can be proven with the first official RSS source. Cross-source corroboration and Adoption Signal thresholds are deferred to OIL-012.

**Acceptance criteria**

- [x] Each development rule has a stable `rule_id`, explicit configured threshold or field-difference condition, and persisted reason.
- [x] Fixtures prove that a new official publication inside the configured Briefing Window is eligible.
- [x] Fixtures prove that stale content first collected today is ineligible.
- [x] Fixtures prove that a configured material content change can create a Signal Development while whitespace-only, recrawl, and ignored-field changes cannot.
- [x] An older Candidate Signal can re-enter through a Signal Development whose time is inside the Briefing Window.
- [x] Missing source publication time uses first observation time and persists a lower-confidence reason.
- [x] Candidate Signal API and React detail views show eligibility, time basis, and development reasons.

### OIL-006: Deliver Proposed Intelligence Topic Association

**Depends on**: OIL-005

Create persistent Intelligence Topics and proposed relationships using deterministic identity, entities, title similarity, and CPU-capable multilingual embeddings. This task proposes explainable relationships; DeepSeek confirmation belongs to OIL-007.

**Acceptance criteria**

- [x] A fixed fixture set proposes one topic relationship for related Candidate Signals and rejects an unrelated signal below configured thresholds.
- [x] Related Candidate Signals retain separate identities when associated with one Intelligence Topic.
- [x] Embeddings record model name, model version, and normalized-input hash, and regenerate only when the hash or model version changes.
- [x] Embedding failure degrades to deterministic matching without blocking topic proposal.
- [x] Proposed relationships persist method, reasons, similarity scores, threshold, and review status.
- [x] `/api/v1/intelligence-topics` and React Topics views expose topics and explainable proposed relationships.

### OIL-007: Deliver Evidence-Constrained DeepSeek Research

**Depends on**: OIL-006

Implement DeepSeek as the first real research and writing Provider with configurable model IDs, structured outputs, prompt versions, evidence references, topic-relationship confirmation, and research-status degradation.

**Acceptance criteria**

- [x] DeepSeek credentials load only through a secret reference; credential-related API fields expose only configured status, and credential values never appear in logs, Jobs, or LLM records.
- [x] Model IDs, prompt version, retry limit, and deterministic `needs_review_priority_threshold` are configurable without code changes.
- [x] The deterministic pre-research priority calculation persists its inputs, score, threshold, and decision before any DeepSeek call.
- [x] DeepSeek can confirm or reject a proposed topic relationship without altering Candidate Signal identity or retained evidence.
- [x] Research output passes a versioned schema before becoming AI Hotspot Intelligence.
- [x] Every factual claim and conclusion contains retained Signal Evidence IDs; validation rejects missing or unknown evidence IDs.
- [x] Invalid, empty, or failed output retries within the configured limit and persists `failed` or `needs_review` Research Status.
- [x] LLM calls record model, thinking mode, prompt version, evidence references, tokens, latency, retries, and estimated cost.
- [x] Fixture Provider supports deterministic tests without real API calls.
- [x] `/api/v1/research-runs`, Topic API, and React views show Research Status, validated conclusions, and deterministic facts for needs-review topics.

### OIL-008: Deliver the V2 Daily Brief Slice

**Depends on**: OIL-007

Implement evidence and impact eligibility gates, non-personalized multidimensional ranking, configurable diversity constraints, the new Brief structure, and React presentation. Actual Watchlist content and bounded personalization belong to OIL-014.

**Acceptance criteria**

- [x] Configured evidence and Practical Impact thresholds prevent ineligible items from entering the Brief.
- [x] Brief generation returns `202 Accepted`, and `/api/v1/daily-briefs` exposes the immutable generated result.
- [x] Ranking records Practical Impact, Evidence Strength, development importance, freshness, and Adoption Signal dimensions.
- [x] Configured source and category caps, plus the one-topic-per-Brief rule, are enforced by fixed fixtures.
- [x] Top Intelligence contains at most 8 eligible topics and Needs Review contains at most 3 topics meeting the deterministic threshold from OIL-007.
- [x] Watchlist Developments is present as an empty section with an explicit `"not configured"` state until OIL-014.
- [x] Coverage Note reports source coverage, research coverage, and material failures.
- [x] React displays conclusions, evidence, historical topic relationship, dimensions, confidence, Suggested Action, and Needs Review facts.
- [x] One fixture-backed end-to-end smoke test passes in the deterministic suite, and one explicitly invoked limited real GitHub Changelog plus DeepSeek smoke test passes before the milestone gate.

### OIL-009: Make the First V2 Slice the Default Local Path

**Depends on**: OIL-008

After the first vertical slice passes its gate, make v2 the documented default local path while retaining the legacy MVP only for comparison and migration rehearsal.

**Acceptance criteria**

- [x] The OIL-001 through OIL-008 acceptance checks and smoke tests pass before the default changes.
- [x] Default start and development commands launch v2 Web, Worker, and React paths.
- [x] The legacy MVP remains separately runnable against its legacy database for comparison and migration rehearsal.
- [x] Documentation marks the legacy MVP frozen for new features and points normal use to v2.
- [x] Switching the default does not delete or migrate legacy data.

## Milestone 2: Complete the Operational Product

### OIL-010: Add Generic Structured Source Adapters

**Depends on**: OIL-004

Add database-configured JSON/REST and GitHub structured adapters using the existing collection Job and Source Adapter contracts.

**Acceptance criteria**

- [x] JSON/REST and GitHub adapters emit the same Candidate Signal, Source Snapshot, Signal Evidence, and Adoption Signal contract as RSS/Atom.
- [x] Adapter contract tests prove stable identity, one snapshot per successful observation, changed and unchanged classification, UTC-time, and failure behavior.
- [x] Credentials use secret references and never persist or appear as plaintext.
- [x] Source reliability and collection counts appear in the existing Sources and Operations views.
- [x] Unsupported payloads fail with persisted, redacted errors instead of partial domain writes.

### OIL-011: Add Specialized Source Adapters

**Depends on**: OIL-010

Add specialized Hacker News and arXiv adapters without changing the common Source Adapter contract.

**Acceptance criteria**

- [x] Hacker News and arXiv adapters preserve source-specific identifiers, times, and adoption semantics while emitting the common adapter contract.
- [x] Adapter fixtures cover pagination, rate-limit or unavailable-source failure, stable identity, and unchanged observation behavior.
- [x] Browser collection remains disabled for these sources and is not introduced as a fallback.
- [x] Source reliability, collection counts, and redacted failures appear in the existing Sources and Operations views.

### OIL-012: Add Cross-Source and Adoption Development Rules

**Depends on**: OIL-007, OIL-010

Add deterministic cross-source corroboration and Adoption Signal development rules using retained observations and confirmed Intelligence Topic relationships.

**Acceptance criteria**

- [x] A fixed cross-source fixture creates one new-corroboration Signal Development only when an independent configured source first supports a confirmed Intelligence Topic relationship.
- [x] Fixed Adoption Signal fixtures create developments only when both configured relative and absolute growth thresholds are met.
- [x] Small metric changes, repeated corroboration, and same-source mentions do not create developments.
- [x] React development details show the rule ID, compared observations, configured thresholds, and persisted reason.

### OIL-013: Add Versioned Deep Dive Research

**Depends on**: OIL-008, OIL-010

Implement on-demand Deep Dive Jobs that may collect additional evidence through the supported Source Adapter contracts. Unsupported source types must fail visibly rather than create a second collection path.

**Acceptance criteria**

- [x] `/api/v1/deep-dives` creates a Job and returns `202 Accepted` with `job_id`.
- [x] New Deep Dive evidence is retained as Candidate Signals and Source Snapshots before citation.
- [x] Reports distinguish confirmed facts, inference, engineering judgment, risks, and unresolved questions.
- [x] Existing versions remain immutable and viewable; regeneration creates a new version only when requested.
- [x] React shows generation status, immutable versions, evidence, and unsupported-source failures.
- [x] Tests prove that Deep Dive collection uses Source Adapter contracts rather than a Deep-Dive-specific fetch path.

### OIL-014: Add Personal Ranking and Review Workflow

**Depends on**: OIL-008

Implement Interest Profile, Watchlist, User Feedback, read state, and bounded personalization on the v2 model, then populate Watchlist Developments.

**Acceptance criteria**

- [x] Watchlist and feedback adjust only eligible-item ordering within configured maximum effects.
- [x] Fixed fixtures prove that personalization cannot bypass evidence or Practical Impact gates.
- [x] A fixed fixture proves that configured exploration capacity retains an out-of-profile item above the configured base-ranking threshold.
- [x] Feedback attaches to the presented Daily Brief Item and underlying Intelligence Topic.
- [x] Watchlist Developments contains at most 3 eligible developments not already selected for Top Intelligence.
- [x] `/api/v1/watchlist` and `/api/v1/feedback` expose the workflow using shared validation and error contracts.
- [x] React supports useful, not useful, read, read later, and watchlist actions.

### OIL-015: Add Real Scheduling and Settings Control

**Depends on**: OIL-003, OIL-008

Complete Scheduler orchestration and the React Settings path for editable non-secret product configuration.

**Acceptance criteria**

- [x] Scheduler creates idempotent collection and Brief Jobs without executing Worker handlers.
- [x] Collection and Brief schedules can be enabled, disabled, edited, and inspected through React and `/api/v1/settings`.
- [x] Settings manage Briefing Window, model IDs, ranking thresholds, schedules, and secret-reference names.
- [x] React shows only configured or missing status for required secrets.
- [x] A scheduler integration test proves that two ticks for the same schedule occurrence create one active Job.
- [x] Updated settings affect the next applicable Job without restarting Web or editing code.

### OIL-016: Add Retention and Operations Governance

**Depends on**: OIL-007, OIL-013, OIL-014, OIL-015

Implement cleanup Jobs, retention decisions, retry visibility, cost visibility, and the completed Operations UI.

**Acceptance criteria**

- [x] Referenced snapshots are retained while unreferenced snapshots expire after 180 days by default.
- [x] Raw DeepSeek inputs and outputs, failed-Job inputs after successful retry, and Operations Records expire after 30 days by default.
- [x] Candidate Signal identity, Intelligence Topics, Signal Developments, Daily Brief history, Watchlist, User Feedback, and published Deep Dive versions are retained.
- [x] Old embedding versions are deleted only after a replacement-version rebuild completes.
- [x] Cleanup can be disabled and records each retain or delete decision with its rule and reference check.
- [x] Operations shows collection changes, developments, research coverage, Job retries, model usage, estimated cost, retention runs, and failures.

## Milestone 3: Replace the MVP

### OIL-017: Implement and Rehearse Conservative V2 Migration

**Depends on**: OIL-008

Implement dry-run, execution, audit, backup, and restore rehearsal for the conservative v2 migration without switching the default runtime.

**Acceptance criteria**

- [x] Dry-run reports every legacy Candidate Signal, hotspot, source, and incomplete evidence record without writing v2 or legacy data.
- [x] Execution converts legacy Candidate Signals into stable signals with one initial Source Snapshot.
- [x] Legacy hotspots migrate only as historical Daily Brief Items with incomplete evidence visibly marked.
- [x] Fixture-only sources are excluded outside development and test modes.
- [x] Migration never writes legacy tables and creates a separately retained read-only legacy database backup.
- [x] Dry-run and execution audited counts match for the same input fixture.
- [x] A restore rehearsal proves the legacy backup can be opened by the legacy MVP.

### OIL-018: Pass the Final Gate and Retire the Legacy Runtime

**Depends on**: OIL-009, OIL-010, OIL-011, OIL-012, OIL-013, OIL-014, OIL-015, OIL-016, OIL-017

Run the complete evaluation gate and retire legacy writes and runtime files only after it passes.

**Acceptance criteria**

- [x] Unit tests cover identity, developments, eligibility, topic proposals, evidence validation, ranking, personalization, and retention.
- [x] Integration tests cover Jobs, all adapters, DeepSeek fixtures, Deep Dive evidence retention, scheduling, migration, and partial failure.
- [x] API contract tests cover all resources listed in `docs/implementation-contract-v2.md`, including pagination, validation, errors, and secret redaction.
- [x] Automated React tests cover Briefs, Library, Topics, Sources, Jobs, Deep Dives, Settings, and Operations.
- [x] Fixed research fixtures detect prompt and schema regressions.
- [x] One fixture-backed and one limited real-call end-to-end smoke test pass.
- [x] The v2 default path established by OIL-009 still passes all gate checks after operational expansion and migration rehearsal.
- [x] Legacy WSGI receives no further writes; legacy runtime files are removed only after migration audit and backup confirmation.

## Dependency Summary

- OIL-001 through OIL-003 are the minimum enabling foundation; OIL-004 through OIL-008 incrementally deliver one complete GitHub Changelog vertical slice with API- and React-visible, tested behavior.
- OIL-009 makes the accepted first slice the default local path while preserving the legacy MVP for comparison and migration.
- OIL-010 through OIL-012 expand source families and development rules without changing the first-slice collection contract.
- OIL-013 through OIL-016 complete Deep Dive, personalization, scheduling, settings, retention, and Operations capabilities.
- OIL-017 builds and rehearses migration without removing the legacy runtime.
- OIL-018 is the only task that may retire legacy writes and runtime files.
