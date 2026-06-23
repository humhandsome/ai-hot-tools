import sqlite3
import json
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from collections.abc import Iterator

from pydantic import BaseModel, Field


UNSET = object()


class CandidateSignal(BaseModel):
    signal_id: int
    source_id: str
    external_id: str | None
    canonical_url: str
    title: str
    published_at: datetime | None
    first_observed_at: datetime
    categories: list[str] = Field(default_factory=list)
    evidence_url: str


class SourceSnapshot(BaseModel):
    snapshot_id: int
    signal_id: int
    title: str
    excerpt: str
    observed_at: datetime
    adoption_signals: dict = Field(default_factory=dict)


class ObservationResult(BaseModel):
    candidate_signal: CandidateSignal
    source_snapshot: SourceSnapshot
    change_type: str


class SourceConfig(BaseModel):
    source_id: str
    name: str
    kind: str
    url: str
    enabled: bool
    secret_reference: str | None = None
    collection_count: int = 0
    failure_count: int = 0
    last_success_at: datetime | None = None
    last_error: str | None = None


class SignalDevelopment(BaseModel):
    development_id: int
    signal_id: int
    rule_id: str
    reason: str
    occurred_at: datetime
    metadata: dict = Field(default_factory=dict)


class IntelligenceTopic(BaseModel):
    topic_id: int
    title: str


class TopicRelationship(BaseModel):
    relationship_id: int
    topic_id: int
    signal_id: int
    method: str
    reason: str
    score: float
    threshold: float
    review_status: str


class ResearchRun(BaseModel):
    research_run_id: int
    topic_id: int
    status: str
    started_at: datetime
    job_id: int | None = None
    provider: str | None = None
    model_id: str | None = None
    prompt_version: str | None = None
    priority_score: float | None = None
    priority_threshold: float | None = None
    priority_decision: str | None = None
    priority_inputs: dict = Field(default_factory=dict)
    retry_limit: int = 0
    llm_attempts: int = 0
    last_error: str | None = None
    deterministic_facts: list[dict] = Field(default_factory=list)
    completed_at: datetime | None = None


class ResearchConclusion(BaseModel):
    conclusion_id: int
    research_run_id: int
    title: str
    summary: str
    evidence_snapshot_ids: list[int]
    schema_version: str = "v1"
    facts: list[dict] = Field(default_factory=list)
    confidence_level: str | None = None
    suggested_action: str | None = None


class DailyBrief(BaseModel):
    brief_id: int
    briefing_date: str
    created_at: datetime
    coverage_note: dict = Field(default_factory=dict)
    watchlist_state: str = "not_configured"


class DailyBriefItem(BaseModel):
    brief_item_id: int
    brief_id: int
    topic_id: int
    conclusion_id: int | None
    section: str
    rank_order: int
    title: str = ""
    summary: str = ""
    confidence_level: str | None = None
    suggested_action: str | None = None
    evidence_snapshot_ids: list[int] = Field(default_factory=list)
    dimensions: dict = Field(default_factory=dict)
    historical_relationships: list[dict] = Field(default_factory=list)
    facts: list[dict] = Field(default_factory=list)


class WatchlistEntry(BaseModel):
    entry_id: int
    term: str
    kind: str
    created_at: datetime
    topic_id: int | None = None


class FeedbackRecord(BaseModel):
    feedback_id: int
    brief_item_id: int | None = None
    topic_id: int
    feedback_type: str
    created_at: datetime


class DeepDiveReport(BaseModel):
    deep_dive_id: int
    topic_id: int
    version: int
    status: str
    query: str
    provider: str | None = None
    model_id: str | None = None
    prompt_version: str | None = None
    evidence_snapshot_ids: list[int] = Field(default_factory=list)
    report: dict = Field(default_factory=dict)
    created_at: datetime
    completed_at: datetime | None = None
    last_error: str | None = None


class JobAttemptInput(BaseModel):
    attempt_input_id: int
    job_id: int
    attempt_number: int
    payload_reference: str
    created_at: datetime


class RetentionDecision(BaseModel):
    decision_id: int
    owner_type: str
    owner_id: int
    action: str
    rule_id: str
    reference_check: str
    decided_at: datetime


class OperationRecord(BaseModel):
    operation_id: int
    operation_type: str
    status: str
    occurred_at: datetime
    details: dict
    idempotency_key: str | None = None


class LlmCallRecord(BaseModel):
    llm_call_id: int
    provider: str
    model_id: str
    prompt_version: str
    occurred_at: datetime
    research_run_id: int | None = None
    thinking_mode: str | None = None
    evidence_snapshot_ids: list[int] = Field(default_factory=list)
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: int | None = None
    retry_index: int = 0
    estimated_cost_usd: float | None = None
    request_payload: dict = Field(default_factory=dict)
    response_payload: dict = Field(default_factory=dict)


class EmbeddingRecord(BaseModel):
    embedding_id: int
    owner_type: str
    owner_id: int
    model_name: str
    model_version: str
    input_hash: str
    vector: list[float]
    created_at: datetime | None = None


SCHEMA = """
CREATE TABLE IF NOT EXISTS v2_sources (
    source_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    url TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    secret_reference TEXT,
    collection_count INTEGER NOT NULL DEFAULT 0,
    failure_count INTEGER NOT NULL DEFAULT 0,
    last_success_at TEXT,
    last_error TEXT
);

CREATE TABLE IF NOT EXISTS v2_candidate_signals (
    signal_id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id TEXT NOT NULL,
    external_id TEXT,
    canonical_url TEXT NOT NULL,
    title TEXT NOT NULL,
    published_at TEXT,
    first_observed_at TEXT NOT NULL,
    categories TEXT NOT NULL DEFAULT '[]',
    evidence_url TEXT NOT NULL DEFAULT '',
    UNIQUE(source_id, external_id),
    UNIQUE(source_id, canonical_url),
    FOREIGN KEY(source_id) REFERENCES v2_sources(source_id)
);

CREATE TABLE IF NOT EXISTS v2_source_snapshots (
    snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    excerpt TEXT NOT NULL,
    observed_at TEXT NOT NULL,
    adoption_signals TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY(signal_id) REFERENCES v2_candidate_signals(signal_id)
);

CREATE TABLE IF NOT EXISTS v2_signal_developments (
    development_id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id INTEGER NOT NULL,
    rule_id TEXT NOT NULL,
    reason TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    metadata TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY(signal_id) REFERENCES v2_candidate_signals(signal_id)
);

CREATE TABLE IF NOT EXISTS v2_intelligence_topics (
    topic_id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS v2_topic_relationships (
    relationship_id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL,
    signal_id INTEGER NOT NULL,
    method TEXT NOT NULL,
    reason TEXT NOT NULL,
    score REAL NOT NULL,
    threshold REAL NOT NULL,
    review_status TEXT NOT NULL,
    FOREIGN KEY(topic_id) REFERENCES v2_intelligence_topics(topic_id),
    FOREIGN KEY(signal_id) REFERENCES v2_candidate_signals(signal_id)
);

CREATE TABLE IF NOT EXISTS v2_research_runs (
    research_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL,
    status TEXT NOT NULL,
    started_at TEXT NOT NULL,
    job_id INTEGER,
    provider TEXT,
    model_id TEXT,
    prompt_version TEXT,
    priority_score REAL,
    priority_threshold REAL,
    priority_decision TEXT,
    priority_inputs TEXT NOT NULL DEFAULT '{}',
    retry_limit INTEGER NOT NULL DEFAULT 0,
    llm_attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    deterministic_facts TEXT NOT NULL DEFAULT '[]',
    completed_at TEXT,
    FOREIGN KEY(topic_id) REFERENCES v2_intelligence_topics(topic_id)
);

CREATE TABLE IF NOT EXISTS v2_research_conclusions (
    conclusion_id INTEGER PRIMARY KEY AUTOINCREMENT,
    research_run_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    summary TEXT NOT NULL,
    evidence_snapshot_ids TEXT NOT NULL,
    schema_version TEXT NOT NULL DEFAULT 'v1',
    facts TEXT NOT NULL DEFAULT '[]',
    confidence_level TEXT,
    suggested_action TEXT,
    FOREIGN KEY(research_run_id) REFERENCES v2_research_runs(research_run_id)
);

CREATE TABLE IF NOT EXISTS v2_daily_briefs (
    brief_id INTEGER PRIMARY KEY AUTOINCREMENT,
    briefing_date TEXT NOT NULL,
    created_at TEXT NOT NULL,
    coverage_note TEXT NOT NULL DEFAULT '{}',
    watchlist_state TEXT NOT NULL DEFAULT 'not_configured'
);

CREATE TABLE IF NOT EXISTS v2_daily_brief_items (
    brief_item_id INTEGER PRIMARY KEY AUTOINCREMENT,
    brief_id INTEGER NOT NULL,
    topic_id INTEGER NOT NULL,
    conclusion_id INTEGER,
    section TEXT NOT NULL,
    rank_order INTEGER NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    confidence_level TEXT,
    suggested_action TEXT,
    evidence_snapshot_ids TEXT NOT NULL DEFAULT '[]',
    dimensions TEXT NOT NULL DEFAULT '{}',
    historical_relationships TEXT NOT NULL DEFAULT '[]',
    facts TEXT NOT NULL DEFAULT '[]',
    FOREIGN KEY(brief_id) REFERENCES v2_daily_briefs(brief_id),
    FOREIGN KEY(topic_id) REFERENCES v2_intelligence_topics(topic_id),
    FOREIGN KEY(conclusion_id) REFERENCES v2_research_conclusions(conclusion_id)
);

CREATE TABLE IF NOT EXISTS v2_watchlist_entries (
    entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
    term TEXT NOT NULL,
    kind TEXT NOT NULL,
    created_at TEXT NOT NULL,
    topic_id INTEGER,
    FOREIGN KEY(topic_id) REFERENCES v2_intelligence_topics(topic_id)
);

CREATE TABLE IF NOT EXISTS v2_feedback (
    feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
    brief_item_id INTEGER,
    topic_id INTEGER NOT NULL,
    feedback_type TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(brief_item_id) REFERENCES v2_daily_brief_items(brief_item_id),
    FOREIGN KEY(topic_id) REFERENCES v2_intelligence_topics(topic_id)
);

CREATE TABLE IF NOT EXISTS v2_deep_dives (
    deep_dive_id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL,
    version INTEGER NOT NULL,
    status TEXT NOT NULL,
    query TEXT NOT NULL,
    provider TEXT,
    model_id TEXT,
    prompt_version TEXT,
    evidence_snapshot_ids TEXT NOT NULL DEFAULT '[]',
    report TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    completed_at TEXT,
    last_error TEXT,
    FOREIGN KEY(topic_id) REFERENCES v2_intelligence_topics(topic_id)
);

CREATE TABLE IF NOT EXISTS v2_jobs (
    job_id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_type TEXT NOT NULL,
    payload_reference TEXT NOT NULL,
    status TEXT NOT NULL,
    stage TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    idempotency_key TEXT NOT NULL,
    created_at TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT
);

CREATE TABLE IF NOT EXISTS v2_job_attempt_inputs (
    attempt_input_id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    attempt_number INTEGER NOT NULL,
    payload_reference TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY(job_id) REFERENCES v2_jobs(job_id)
);

CREATE TABLE IF NOT EXISTS v2_operations (
    operation_id INTEGER PRIMARY KEY AUTOINCREMENT,
    operation_type TEXT NOT NULL,
    status TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    details TEXT NOT NULL,
    idempotency_key TEXT UNIQUE
);

CREATE TABLE IF NOT EXISTS v2_retention_decisions (
    decision_id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_type TEXT NOT NULL,
    owner_id INTEGER NOT NULL,
    action TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    reference_check TEXT NOT NULL,
    decided_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS v2_llm_calls (
    llm_call_id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    model_id TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    research_run_id INTEGER,
    thinking_mode TEXT,
    evidence_snapshot_ids TEXT NOT NULL DEFAULT '[]',
    input_tokens INTEGER,
    output_tokens INTEGER,
    latency_ms INTEGER,
    retry_index INTEGER NOT NULL DEFAULT 0,
    estimated_cost_usd REAL,
    request_payload TEXT NOT NULL DEFAULT '{}',
    response_payload TEXT NOT NULL DEFAULT '{}',
    occurred_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS v2_embeddings (
    embedding_id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_type TEXT NOT NULL,
    owner_id INTEGER NOT NULL,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    input_hash TEXT NOT NULL,
    vector TEXT NOT NULL,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS v2_settings (
    setting_key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class V2Repository:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.executescript(SCHEMA)
            ensure_column(
                connection,
                table_name="v2_sources",
                column_name="enabled",
                column_sql="INTEGER NOT NULL DEFAULT 1",
            )
            ensure_column(
                connection,
                table_name="v2_sources",
                column_name="secret_reference",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_sources",
                column_name="collection_count",
                column_sql="INTEGER NOT NULL DEFAULT 0",
            )
            ensure_column(
                connection,
                table_name="v2_sources",
                column_name="failure_count",
                column_sql="INTEGER NOT NULL DEFAULT 0",
            )
            ensure_column(
                connection,
                table_name="v2_sources",
                column_name="last_success_at",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_sources",
                column_name="last_error",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_operations",
                column_name="idempotency_key",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_candidate_signals",
                column_name="categories",
                column_sql="TEXT NOT NULL DEFAULT '[]'",
            )
            ensure_column(
                connection,
                table_name="v2_candidate_signals",
                column_name="evidence_url",
                column_sql="TEXT NOT NULL DEFAULT ''",
            )
            ensure_column(
                connection,
                table_name="v2_source_snapshots",
                column_name="adoption_signals",
                column_sql="TEXT NOT NULL DEFAULT '{}'",
            )
            ensure_column(
                connection,
                table_name="v2_signal_developments",
                column_name="metadata",
                column_sql="TEXT NOT NULL DEFAULT '{}'",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="job_id",
                column_sql="INTEGER",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="provider",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="model_id",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="prompt_version",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="priority_score",
                column_sql="REAL",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="priority_threshold",
                column_sql="REAL",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="priority_decision",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="priority_inputs",
                column_sql="TEXT NOT NULL DEFAULT '{}'",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="retry_limit",
                column_sql="INTEGER NOT NULL DEFAULT 0",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="llm_attempts",
                column_sql="INTEGER NOT NULL DEFAULT 0",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="last_error",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="deterministic_facts",
                column_sql="TEXT NOT NULL DEFAULT '[]'",
            )
            ensure_column(
                connection,
                table_name="v2_research_runs",
                column_name="completed_at",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_research_conclusions",
                column_name="schema_version",
                column_sql="TEXT NOT NULL DEFAULT 'v1'",
            )
            ensure_column(
                connection,
                table_name="v2_research_conclusions",
                column_name="facts",
                column_sql="TEXT NOT NULL DEFAULT '[]'",
            )
            ensure_column(
                connection,
                table_name="v2_research_conclusions",
                column_name="confidence_level",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_research_conclusions",
                column_name="suggested_action",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_daily_briefs",
                column_name="coverage_note",
                column_sql="TEXT NOT NULL DEFAULT '{}'",
            )
            ensure_column(
                connection,
                table_name="v2_daily_briefs",
                column_name="watchlist_state",
                column_sql="TEXT NOT NULL DEFAULT 'not_configured'",
            )
            ensure_column(
                connection,
                table_name="v2_daily_brief_items",
                column_name="title",
                column_sql="TEXT NOT NULL DEFAULT ''",
            )
            ensure_column(
                connection,
                table_name="v2_daily_brief_items",
                column_name="summary",
                column_sql="TEXT NOT NULL DEFAULT ''",
            )
            ensure_column(
                connection,
                table_name="v2_daily_brief_items",
                column_name="confidence_level",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_daily_brief_items",
                column_name="suggested_action",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_daily_brief_items",
                column_name="evidence_snapshot_ids",
                column_sql="TEXT NOT NULL DEFAULT '[]'",
            )
            ensure_column(
                connection,
                table_name="v2_daily_brief_items",
                column_name="dimensions",
                column_sql="TEXT NOT NULL DEFAULT '{}'",
            )
            ensure_column(
                connection,
                table_name="v2_daily_brief_items",
                column_name="historical_relationships",
                column_sql="TEXT NOT NULL DEFAULT '[]'",
            )
            ensure_column(
                connection,
                table_name="v2_daily_brief_items",
                column_name="facts",
                column_sql="TEXT NOT NULL DEFAULT '[]'",
            )
            ensure_column(
                connection,
                table_name="v2_watchlist_entries",
                column_name="topic_id",
                column_sql="INTEGER",
            )
            ensure_column(
                connection,
                table_name="v2_deep_dives",
                column_name="provider",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_deep_dives",
                column_name="model_id",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_deep_dives",
                column_name="prompt_version",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_deep_dives",
                column_name="evidence_snapshot_ids",
                column_sql="TEXT NOT NULL DEFAULT '[]'",
            )
            ensure_column(
                connection,
                table_name="v2_deep_dives",
                column_name="report",
                column_sql="TEXT NOT NULL DEFAULT '{}'",
            )
            ensure_column(
                connection,
                table_name="v2_deep_dives",
                column_name="completed_at",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_deep_dives",
                column_name="last_error",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_llm_calls",
                column_name="research_run_id",
                column_sql="INTEGER",
            )
            ensure_column(
                connection,
                table_name="v2_llm_calls",
                column_name="thinking_mode",
                column_sql="TEXT",
            )
            ensure_column(
                connection,
                table_name="v2_llm_calls",
                column_name="evidence_snapshot_ids",
                column_sql="TEXT NOT NULL DEFAULT '[]'",
            )
            ensure_column(
                connection,
                table_name="v2_llm_calls",
                column_name="input_tokens",
                column_sql="INTEGER",
            )
            ensure_column(
                connection,
                table_name="v2_llm_calls",
                column_name="output_tokens",
                column_sql="INTEGER",
            )
            ensure_column(
                connection,
                table_name="v2_llm_calls",
                column_name="latency_ms",
                column_sql="INTEGER",
            )
            ensure_column(
                connection,
                table_name="v2_llm_calls",
                column_name="retry_index",
                column_sql="INTEGER NOT NULL DEFAULT 0",
            )
            ensure_column(
                connection,
                table_name="v2_llm_calls",
                column_name="estimated_cost_usd",
                column_sql="REAL",
            )
            ensure_column(
                connection,
                table_name="v2_llm_calls",
                column_name="request_payload",
                column_sql="TEXT NOT NULL DEFAULT '{}'",
            )
            ensure_column(
                connection,
                table_name="v2_llm_calls",
                column_name="response_payload",
                column_sql="TEXT NOT NULL DEFAULT '{}'",
            )
            ensure_column(
                connection,
                table_name="v2_embeddings",
                column_name="created_at",
                column_sql="TEXT",
            )
            connection.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS v2_operations_idempotency
                ON v2_operations(idempotency_key)
                WHERE idempotency_key IS NOT NULL
                """
            )

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def create_source(
        self,
        source_id: str,
        name: str,
        kind: str,
        url: str,
        secret_reference: str | None = None,
    ) -> SourceConfig:
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO v2_sources (source_id, name, kind, url, secret_reference)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(source_id) DO UPDATE SET
                    name = excluded.name,
                    kind = excluded.kind,
                    url = excluded.url,
                    secret_reference = excluded.secret_reference
                """,
                (source_id, name, kind, url, secret_reference),
            )
        return self.get_source(source_id)

    def get_source(self, source_id: str) -> SourceConfig:
        with self._connection() as connection:
            row = connection.execute(
                """
                SELECT source_id, name, kind, url, enabled, secret_reference,
                       collection_count, failure_count, last_success_at, last_error
                FROM v2_sources
                WHERE source_id = ?
                """,
                (source_id,),
            ).fetchone()
        if row is None:
            raise KeyError(source_id)
        return SourceConfig.model_validate(dict(row))

    def list_sources(self) -> list[SourceConfig]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT source_id, name, kind, url, enabled, secret_reference,
                       collection_count, failure_count, last_success_at, last_error
                FROM v2_sources
                ORDER BY source_id
                """
            ).fetchall()
        return [SourceConfig.model_validate(dict(row)) for row in rows]

    def update_source(
        self,
        source_id: str,
        *,
        name: str | None = None,
        url: str | None = None,
        enabled: bool | None = None,
        secret_reference: str | None = None,
    ) -> SourceConfig:
        source = self.get_source(source_id)
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE v2_sources
                SET name = ?, url = ?, enabled = ?, secret_reference = ?
                WHERE source_id = ?
                """,
                (
                    name if name is not None else source.name,
                    url if url is not None else source.url,
                    int(enabled if enabled is not None else source.enabled),
                    (
                        secret_reference
                        if secret_reference is not None
                        else source.secret_reference
                    ),
                    source_id,
                ),
            )
        return self.get_source(source_id)

    def delete_source(self, source_id: str) -> None:
        source = self.get_source(source_id)
        if source.enabled:
            raise ValueError("Enabled sources must be disabled before deletion.")
        with self._connection() as connection:
            linked_signal = connection.execute(
                """
                SELECT signal_id
                FROM v2_candidate_signals
                WHERE source_id = ?
                LIMIT 1
                """,
                (source_id,),
            ).fetchone()
            if linked_signal is not None:
                raise ValueError(
                    "Sources with collected candidate signals cannot be deleted."
                )
            connection.execute(
                "DELETE FROM v2_sources WHERE source_id = ?",
                (source_id,),
            )

    def force_delete_source(self, source_id: str) -> dict[str, int]:
        source = self.get_source(source_id)
        if source.enabled:
            raise ValueError("Enabled sources must be disabled before force deletion.")
        counts = {
            "signals": 0,
            "snapshots": 0,
            "developments": 0,
            "topic_relationships": 0,
            "jobs": 0,
        }
        with self._connection() as connection:
            signal_ids = [
                row["signal_id"]
                for row in connection.execute(
                    "SELECT signal_id FROM v2_candidate_signals WHERE source_id = ?",
                    (source_id,),
                ).fetchall()
            ]
            job_ids = [
                row["job_id"]
                for row in connection.execute(
                    """
                    SELECT job_id
                    FROM v2_jobs
                    WHERE job_type = 'collect_source' AND payload_reference = ?
                    """,
                    (source_id,),
                ).fetchall()
            ]
            if signal_ids:
                placeholders = ", ".join("?" for _ in signal_ids)
                snapshot_ids = [
                    row["snapshot_id"]
                    for row in connection.execute(
                        f"SELECT snapshot_id FROM v2_source_snapshots WHERE signal_id IN ({placeholders})",
                        signal_ids,
                    ).fetchall()
                ]
                embedding_ids = [
                    row["embedding_id"]
                    for row in connection.execute(
                        f"""
                        SELECT embedding_id
                        FROM v2_embeddings
                        WHERE owner_type = 'candidate_signal' AND owner_id IN ({placeholders})
                        """,
                        signal_ids,
                    ).fetchall()
                ]
                if snapshot_ids:
                    snapshot_placeholders = ", ".join("?" for _ in snapshot_ids)
                    connection.execute(
                        f"""
                        DELETE FROM v2_retention_decisions
                        WHERE owner_type = 'source_snapshot'
                          AND owner_id IN ({snapshot_placeholders})
                        """,
                        snapshot_ids,
                    )
                if embedding_ids:
                    embedding_placeholders = ", ".join("?" for _ in embedding_ids)
                    connection.execute(
                        f"""
                        DELETE FROM v2_retention_decisions
                        WHERE owner_type = 'embedding'
                          AND owner_id IN ({embedding_placeholders})
                        """,
                        embedding_ids,
                    )
                connection.execute(
                    f"""
                    DELETE FROM v2_retention_decisions
                    WHERE owner_type = 'candidate_signal'
                      AND owner_id IN ({placeholders})
                    """,
                    signal_ids,
                )
                counts["topic_relationships"] = connection.execute(
                    f"DELETE FROM v2_topic_relationships WHERE signal_id IN ({placeholders})",
                    signal_ids,
                ).rowcount
                counts["developments"] = connection.execute(
                    f"DELETE FROM v2_signal_developments WHERE signal_id IN ({placeholders})",
                    signal_ids,
                ).rowcount
                counts["snapshots"] = connection.execute(
                    f"DELETE FROM v2_source_snapshots WHERE signal_id IN ({placeholders})",
                    signal_ids,
                ).rowcount
                connection.execute(
                    f"""
                    DELETE FROM v2_embeddings
                    WHERE owner_type = 'candidate_signal' AND owner_id IN ({placeholders})
                    """,
                    signal_ids,
                )
                counts["signals"] = connection.execute(
                    f"DELETE FROM v2_candidate_signals WHERE signal_id IN ({placeholders})",
                    signal_ids,
                ).rowcount
            if job_ids:
                job_placeholders = ", ".join("?" for _ in job_ids)
                attempt_ids = [
                    row["attempt_input_id"]
                    for row in connection.execute(
                        f"""
                        SELECT attempt_input_id
                        FROM v2_job_attempt_inputs
                        WHERE job_id IN ({job_placeholders})
                        """,
                        job_ids,
                    ).fetchall()
                ]
                if attempt_ids:
                    attempt_placeholders = ", ".join("?" for _ in attempt_ids)
                    connection.execute(
                        f"""
                        DELETE FROM v2_retention_decisions
                        WHERE owner_type = 'job_attempt_input'
                          AND owner_id IN ({attempt_placeholders})
                        """,
                        attempt_ids,
                    )
                connection.execute(
                    f"DELETE FROM v2_job_attempt_inputs WHERE job_id IN ({job_placeholders})",
                    job_ids,
                )
                counts["jobs"] = connection.execute(
                    f"DELETE FROM v2_jobs WHERE job_id IN ({job_placeholders})",
                    job_ids,
                ).rowcount
            connection.execute("DELETE FROM v2_sources WHERE source_id = ?", (source_id,))
        return counts

    def record_source_collection_success(
        self, source_id: str, *, occurred_at: datetime
    ) -> SourceConfig:
        require_utc(occurred_at, "occurred_at")
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE v2_sources
                SET collection_count = collection_count + 1,
                    last_success_at = ?,
                    last_error = NULL
                WHERE source_id = ?
                """,
                (occurred_at.isoformat(), source_id),
            )
        return self.get_source(source_id)

    def record_source_collection_failure(
        self, source_id: str, *, error: str
    ) -> SourceConfig:
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE v2_sources
                SET failure_count = failure_count + 1,
                    last_error = ?
                WHERE source_id = ?
                """,
                (error, source_id),
            )
        return self.get_source(source_id)

    def observe_candidate_signal(
        self,
        *,
        source_id: str,
        external_id: str | None,
        canonical_url: str,
        title: str,
        excerpt: str,
        published_at: datetime | None,
        observed_at: datetime,
        categories: list[str] | None = None,
        evidence_url: str | None = None,
        adoption_signals: dict | None = None,
    ) -> ObservationResult:
        require_utc(observed_at, "observed_at")
        if published_at is not None:
            require_utc(published_at, "published_at")
        with self._connection() as connection:
            signal = connection.execute(
                """
                SELECT *
                FROM v2_candidate_signals
                WHERE source_id = ?
                  AND (external_id = ? OR canonical_url = ?)
                ORDER BY signal_id
                LIMIT 1
                """,
                (source_id, external_id, canonical_url),
            ).fetchone()
            if signal is None:
                change_type = "created"
                cursor = connection.execute(
                    """
                    INSERT INTO v2_candidate_signals (
                        source_id, external_id, canonical_url, title,
                        published_at, first_observed_at, categories, evidence_url
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        source_id,
                        external_id,
                        canonical_url,
                        title,
                        published_at.isoformat() if published_at else None,
                        observed_at.isoformat(),
                        json.dumps(categories or []),
                        evidence_url or canonical_url,
                    ),
                )
                signal_id = cursor.lastrowid
            else:
                signal_id = signal["signal_id"]
                previous = connection.execute(
                    """
                    SELECT title, excerpt
                    FROM v2_source_snapshots
                    WHERE signal_id = ?
                    ORDER BY snapshot_id DESC
                    LIMIT 1
                    """,
                    (signal_id,),
                ).fetchone()
                change_type = (
                    "unchanged"
                    if previous is not None
                    and previous["title"] == title
                    and previous["excerpt"] == excerpt
                    else "changed"
                )

            cursor = connection.execute(
                    """
                    INSERT INTO v2_source_snapshots (
                    signal_id, title, excerpt, observed_at, adoption_signals
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    signal_id,
                    title,
                    excerpt,
                    observed_at.isoformat(),
                    json.dumps(adoption_signals or {}),
                ),
            )
            snapshot_id = cursor.lastrowid
            candidate_signal = self._get_candidate_signal(connection, signal_id)
            source_snapshot = self._get_source_snapshot(connection, snapshot_id)
            return ObservationResult(
                candidate_signal=candidate_signal,
                source_snapshot=source_snapshot,
                change_type=change_type,
            )

    def list_candidate_signals(self) -> list[CandidateSignal]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM v2_candidate_signals ORDER BY signal_id"
            ).fetchall()
        return [candidate_signal_from_row(row) for row in rows]

    def get_candidate_signal(self, signal_id: int) -> CandidateSignal:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM v2_candidate_signals WHERE signal_id = ?",
                (signal_id,),
            ).fetchone()
        if row is None:
            raise KeyError(signal_id)
        return candidate_signal_from_row(row)

    def list_signal_developments(self, signal_id: int) -> list[SignalDevelopment]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM v2_signal_developments
                WHERE signal_id = ?
                ORDER BY occurred_at, development_id
                """,
                (signal_id,),
            ).fetchall()
        return [signal_development_from_row(row) for row in rows]

    def list_source_snapshots(self, signal_id: int) -> list[SourceSnapshot]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM v2_source_snapshots
                WHERE signal_id = ?
                ORDER BY snapshot_id
                """,
                (signal_id,),
            ).fetchall()
        return [source_snapshot_from_row(row) for row in rows]

    def create_signal_development(
        self,
        *,
        signal_id: int,
        rule_id: str,
        reason: str,
        occurred_at: datetime,
        metadata: dict | None = None,
    ) -> SignalDevelopment:
        require_utc(occurred_at, "occurred_at")
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_signal_developments (
                    signal_id, rule_id, reason, occurred_at, metadata
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    signal_id,
                    rule_id,
                    reason,
                    occurred_at.isoformat(),
                    json.dumps(metadata or {}),
                ),
            )
            return SignalDevelopment(
                development_id=cursor.lastrowid,
                signal_id=signal_id,
                rule_id=rule_id,
                reason=reason,
                occurred_at=occurred_at,
                metadata=metadata or {},
            )

    def create_intelligence_topic(self, title: str) -> IntelligenceTopic:
        with self._connection() as connection:
            cursor = connection.execute(
                "INSERT INTO v2_intelligence_topics (title) VALUES (?)",
                (title,),
            )
            return IntelligenceTopic(topic_id=cursor.lastrowid, title=title)

    def list_intelligence_topics(self) -> list[IntelligenceTopic]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM v2_intelligence_topics ORDER BY topic_id"
            ).fetchall()
        return [IntelligenceTopic.model_validate(dict(row)) for row in rows]

    def delete_intelligence_topic(self, topic_id: int) -> dict[str, int]:
        counts = {
            "topic_relationships": 0,
            "research_runs": 0,
            "research_conclusions": 0,
            "daily_brief_items": 0,
            "feedback": 0,
            "deep_dives": 0,
            "jobs": 0,
        }
        with self._connection() as connection:
            topic = connection.execute(
                "SELECT topic_id FROM v2_intelligence_topics WHERE topic_id = ?",
                (topic_id,),
            ).fetchone()
            if topic is None:
                raise KeyError(topic_id)

            research_run_ids = [
                row["research_run_id"]
                for row in connection.execute(
                    "SELECT research_run_id FROM v2_research_runs WHERE topic_id = ?",
                    (topic_id,),
                ).fetchall()
            ]
            deep_dive_ids = [
                row["deep_dive_id"]
                for row in connection.execute(
                    "SELECT deep_dive_id FROM v2_deep_dives WHERE topic_id = ?",
                    (topic_id,),
                ).fetchall()
            ]
            brief_item_ids = [
                row["brief_item_id"]
                for row in connection.execute(
                    "SELECT brief_item_id FROM v2_daily_brief_items WHERE topic_id = ?",
                    (topic_id,),
                ).fetchall()
            ]
            job_ids: list[int] = []
            for job_type, payload_ids in (
                ("research_topic", research_run_ids),
                ("generate_deep_dive", deep_dive_ids),
            ):
                if not payload_ids:
                    continue
                placeholders = ", ".join("?" for _ in payload_ids)
                rows = connection.execute(
                    f"""
                    SELECT job_id, status
                    FROM v2_jobs
                    WHERE job_type = ?
                      AND payload_reference IN ({placeholders})
                    """,
                    (job_type, *(str(payload_id) for payload_id in payload_ids)),
                ).fetchall()
                if any(row["status"] in {"queued", "running"} for row in rows):
                    raise ValueError(
                        "Topics with queued or running jobs cannot be deleted."
                    )
                job_ids.extend(row["job_id"] for row in rows)

            counts["feedback"] = connection.execute(
                "DELETE FROM v2_feedback WHERE topic_id = ?",
                (topic_id,),
            ).rowcount
            counts["daily_brief_items"] = connection.execute(
                "DELETE FROM v2_daily_brief_items WHERE topic_id = ?",
                (topic_id,),
            ).rowcount
            connection.execute(
                "UPDATE v2_watchlist_entries SET topic_id = NULL WHERE topic_id = ?",
                (topic_id,),
            )
            counts["deep_dives"] = connection.execute(
                "DELETE FROM v2_deep_dives WHERE topic_id = ?",
                (topic_id,),
            ).rowcount
            counts["topic_relationships"] = connection.execute(
                "DELETE FROM v2_topic_relationships WHERE topic_id = ?",
                (topic_id,),
            ).rowcount

            if research_run_ids:
                placeholders = ", ".join("?" for _ in research_run_ids)
                llm_call_ids = [
                    row["llm_call_id"]
                    for row in connection.execute(
                        f"""
                        SELECT llm_call_id
                        FROM v2_llm_calls
                        WHERE research_run_id IN ({placeholders})
                        """,
                        research_run_ids,
                    ).fetchall()
                ]
                if llm_call_ids:
                    llm_placeholders = ", ".join("?" for _ in llm_call_ids)
                    connection.execute(
                        f"""
                        DELETE FROM v2_retention_decisions
                        WHERE owner_type = 'llm_call_payload'
                          AND owner_id IN ({llm_placeholders})
                        """,
                        llm_call_ids,
                    )
                counts["research_conclusions"] = connection.execute(
                    f"""
                    DELETE FROM v2_research_conclusions
                    WHERE research_run_id IN ({placeholders})
                    """,
                    research_run_ids,
                ).rowcount
                connection.execute(
                    f"DELETE FROM v2_llm_calls WHERE research_run_id IN ({placeholders})",
                    research_run_ids,
                )
                counts["research_runs"] = connection.execute(
                    f"DELETE FROM v2_research_runs WHERE research_run_id IN ({placeholders})",
                    research_run_ids,
                ).rowcount

            if job_ids:
                placeholders = ", ".join("?" for _ in job_ids)
                attempt_ids = [
                    row["attempt_input_id"]
                    for row in connection.execute(
                        f"""
                        SELECT attempt_input_id
                        FROM v2_job_attempt_inputs
                        WHERE job_id IN ({placeholders})
                        """,
                        job_ids,
                    ).fetchall()
                ]
                if attempt_ids:
                    attempt_placeholders = ", ".join("?" for _ in attempt_ids)
                    connection.execute(
                        f"""
                        DELETE FROM v2_retention_decisions
                        WHERE owner_type = 'job_attempt_input'
                          AND owner_id IN ({attempt_placeholders})
                        """,
                        attempt_ids,
                    )
                connection.execute(
                    f"DELETE FROM v2_job_attempt_inputs WHERE job_id IN ({placeholders})",
                    job_ids,
                )
                counts["jobs"] = connection.execute(
                    f"DELETE FROM v2_jobs WHERE job_id IN ({placeholders})",
                    job_ids,
                ).rowcount

            connection.execute(
                "DELETE FROM v2_intelligence_topics WHERE topic_id = ?",
                (topic_id,),
            )
        return counts

    def propose_topic_relationship(
        self,
        *,
        topic_id: int,
        signal_id: int,
        method: str,
        reason: str,
        score: float,
        threshold: float,
        review_status: str = "proposed",
    ) -> TopicRelationship:
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_topic_relationships (
                    topic_id, signal_id, method, reason, score, threshold, review_status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (topic_id, signal_id, method, reason, score, threshold, review_status),
            )
            return TopicRelationship(
                relationship_id=cursor.lastrowid,
                topic_id=topic_id,
                signal_id=signal_id,
                method=method,
                reason=reason,
                score=score,
                threshold=threshold,
                review_status=review_status,
            )

    def list_topic_relationships(
        self,
        *,
        topic_id: int | None = None,
        signal_id: int | None = None,
    ) -> list[TopicRelationship]:
        clauses: list[str] = []
        parameters: list[object] = []
        if topic_id is not None:
            clauses.append("topic_id = ?")
            parameters.append(topic_id)
        if signal_id is not None:
            clauses.append("signal_id = ?")
            parameters.append(signal_id)
        where_clause = ""
        if clauses:
            where_clause = "WHERE " + " AND ".join(clauses)
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM v2_topic_relationships
                {where_clause}
                ORDER BY relationship_id
                """,
                tuple(parameters),
            ).fetchall()
        return [TopicRelationship.model_validate(dict(row)) for row in rows]

    def get_topic_relationship(self, relationship_id: int) -> TopicRelationship:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM v2_topic_relationships WHERE relationship_id = ?",
                (relationship_id,),
            ).fetchone()
        if row is None:
            raise KeyError(relationship_id)
        return TopicRelationship.model_validate(dict(row))

    def assign_topic_relationship(
        self,
        relationship_id: int,
        *,
        topic_id: int,
        method: str,
        reason: str,
        score: float,
        threshold: float,
        review_status: str,
    ) -> TopicRelationship:
        with self._connection() as connection:
            cursor = connection.execute(
                """
                UPDATE v2_topic_relationships
                SET topic_id = ?, method = ?, reason = ?, score = ?,
                    threshold = ?, review_status = ?
                WHERE relationship_id = ?
                """,
                (
                    topic_id,
                    method,
                    reason,
                    score,
                    threshold,
                    review_status,
                    relationship_id,
                ),
            )
            if cursor.rowcount == 0:
                raise KeyError(relationship_id)
        return self.get_topic_relationship(relationship_id)

    def update_topic_relationship(
        self,
        relationship_id: int,
        *,
        review_status: str | None = None,
        reason: str | None = None,
    ) -> TopicRelationship:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM v2_topic_relationships WHERE relationship_id = ?",
                (relationship_id,),
            ).fetchone()
            if row is None:
                raise KeyError(relationship_id)
            current = TopicRelationship.model_validate(dict(row))
            connection.execute(
                """
                UPDATE v2_topic_relationships
                SET review_status = ?, reason = ?
                WHERE relationship_id = ?
                """,
                (
                    review_status if review_status is not None else current.review_status,
                    reason if reason is not None else current.reason,
                    relationship_id,
                ),
            )
            updated = connection.execute(
                "SELECT * FROM v2_topic_relationships WHERE relationship_id = ?",
                (relationship_id,),
            ).fetchone()
        return TopicRelationship.model_validate(dict(updated))

    def create_research_run(
        self,
        *,
        topic_id: int,
        status: str,
        started_at: datetime,
        job_id: int | None = None,
        provider: str | None = None,
        model_id: str | None = None,
        prompt_version: str | None = None,
        priority_score: float | None = None,
        priority_threshold: float | None = None,
        priority_decision: str | None = None,
        priority_inputs: dict | None = None,
        retry_limit: int = 0,
        llm_attempts: int = 0,
        last_error: str | None = None,
        deterministic_facts: list[dict] | None = None,
        completed_at: datetime | None = None,
    ) -> ResearchRun:
        require_utc(started_at, "started_at")
        if completed_at is not None:
            require_utc(completed_at, "completed_at")
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_research_runs (
                    topic_id, status, started_at, job_id, provider, model_id, prompt_version,
                    priority_score, priority_threshold, priority_decision, priority_inputs,
                    retry_limit, llm_attempts, last_error, deterministic_facts, completed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    topic_id,
                    status,
                    started_at.isoformat(),
                    job_id,
                    provider,
                    model_id,
                    prompt_version,
                    priority_score,
                    priority_threshold,
                    priority_decision,
                    json.dumps(priority_inputs or {}),
                    retry_limit,
                    llm_attempts,
                    last_error,
                    json.dumps(deterministic_facts or []),
                    completed_at.isoformat() if completed_at else None,
                ),
            )
        return self.get_research_run(cursor.lastrowid)

    def get_research_run(self, research_run_id: int) -> ResearchRun:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM v2_research_runs WHERE research_run_id = ?",
                (research_run_id,),
            ).fetchone()
        if row is None:
            raise KeyError(research_run_id)
        return research_run_from_row(row)

    def list_research_runs(self, *, topic_id: int | None = None) -> list[ResearchRun]:
        where_clause = ""
        parameters: tuple[object, ...] = ()
        if topic_id is not None:
            where_clause = "WHERE topic_id = ?"
            parameters = (topic_id,)
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM v2_research_runs
                {where_clause}
                ORDER BY research_run_id
                """,
                parameters,
            ).fetchall()
        return [research_run_from_row(row) for row in rows]

    def update_research_run(
        self,
        research_run_id: int,
        *,
        status: str | None = None,
        job_id: int | None = None,
        provider: str | None = None,
        model_id: str | None = None,
        prompt_version: str | None = None,
        priority_score: float | None = None,
        priority_threshold: float | None = None,
        priority_decision: str | None = None,
        priority_inputs: dict | None = None,
        retry_limit: int | None = None,
        llm_attempts: int | None = None,
        last_error: str | None | object = UNSET,
        deterministic_facts: list[dict] | None = None,
        completed_at: datetime | None = None,
    ) -> ResearchRun:
        if completed_at is not None:
            require_utc(completed_at, "completed_at")
        current = self.get_research_run(research_run_id)
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE v2_research_runs
                SET status = ?, job_id = ?, provider = ?, model_id = ?, prompt_version = ?,
                    priority_score = ?, priority_threshold = ?, priority_decision = ?,
                    priority_inputs = ?, retry_limit = ?, llm_attempts = ?, last_error = ?,
                    deterministic_facts = ?, completed_at = ?
                WHERE research_run_id = ?
                """,
                (
                    status if status is not None else current.status,
                    job_id if job_id is not None else current.job_id,
                    provider if provider is not None else current.provider,
                    model_id if model_id is not None else current.model_id,
                    prompt_version if prompt_version is not None else current.prompt_version,
                    priority_score if priority_score is not None else current.priority_score,
                    priority_threshold if priority_threshold is not None else current.priority_threshold,
                    priority_decision if priority_decision is not None else current.priority_decision,
                    json.dumps(priority_inputs if priority_inputs is not None else current.priority_inputs),
                    retry_limit if retry_limit is not None else current.retry_limit,
                    llm_attempts if llm_attempts is not None else current.llm_attempts,
                    current.last_error if last_error is UNSET else last_error,
                    json.dumps(
                        deterministic_facts
                        if deterministic_facts is not None
                        else current.deterministic_facts
                    ),
                    completed_at.isoformat() if completed_at else (
                        current.completed_at.isoformat() if current.completed_at else None
                    ),
                    research_run_id,
                ),
            )
        return self.get_research_run(research_run_id)

    def create_research_conclusion(
        self,
        *,
        research_run_id: int,
        title: str,
        summary: str,
        evidence_snapshot_ids: list[int],
        schema_version: str = "v1",
        facts: list[dict] | None = None,
        confidence_level: str | None = None,
        suggested_action: str | None = None,
    ) -> ResearchConclusion:
        evidence_json = json.dumps(evidence_snapshot_ids)
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_research_conclusions (
                    research_run_id, title, summary, evidence_snapshot_ids,
                    schema_version, facts, confidence_level, suggested_action
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    research_run_id,
                    title,
                    summary,
                    evidence_json,
                    schema_version,
                    json.dumps(facts or []),
                    confidence_level,
                    suggested_action,
                ),
            )
        return self.get_research_conclusion(cursor.lastrowid)

    def get_research_conclusion(self, conclusion_id: int) -> ResearchConclusion:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM v2_research_conclusions WHERE conclusion_id = ?",
                (conclusion_id,),
            ).fetchone()
        if row is None:
            raise KeyError(conclusion_id)
        return research_conclusion_from_row(row)

    def list_research_conclusions(
        self, *, research_run_id: int | None = None
    ) -> list[ResearchConclusion]:
        where_clause = ""
        parameters: tuple[object, ...] = ()
        if research_run_id is not None:
            where_clause = "WHERE research_run_id = ?"
            parameters = (research_run_id,)
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM v2_research_conclusions
                {where_clause}
                ORDER BY conclusion_id
                """,
                parameters,
            ).fetchall()
        return [research_conclusion_from_row(row) for row in rows]

    def create_daily_brief(
        self,
        *,
        briefing_date: str,
        created_at: datetime,
        coverage_note: dict | None = None,
        watchlist_state: str = "not_configured",
    ) -> DailyBrief:
        require_utc(created_at, "created_at")
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_daily_briefs (
                    briefing_date, created_at, coverage_note, watchlist_state
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    briefing_date,
                    created_at.isoformat(),
                    json.dumps(coverage_note or {}),
                    watchlist_state,
                ),
            )
        return self.get_daily_brief(cursor.lastrowid)

    def get_daily_brief(self, brief_id: int) -> DailyBrief:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM v2_daily_briefs WHERE brief_id = ?",
                (brief_id,),
            ).fetchone()
        if row is None:
            raise KeyError(brief_id)
        return daily_brief_from_row(row)

    def list_daily_briefs(self) -> list[DailyBrief]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM v2_daily_briefs ORDER BY brief_id"
            ).fetchall()
        return [daily_brief_from_row(row) for row in rows]

    def delete_daily_brief(self, brief_id: int) -> dict[str, int]:
        counts = {"brief_items": 0, "feedback": 0}
        with self._connection() as connection:
            brief = connection.execute(
                "SELECT brief_id FROM v2_daily_briefs WHERE brief_id = ?",
                (brief_id,),
            ).fetchone()
            if brief is None:
                raise KeyError(brief_id)
            brief_item_ids = [
                row["brief_item_id"]
                for row in connection.execute(
                    "SELECT brief_item_id FROM v2_daily_brief_items WHERE brief_id = ?",
                    (brief_id,),
                ).fetchall()
            ]
            if brief_item_ids:
                placeholders = ", ".join("?" for _ in brief_item_ids)
                counts["feedback"] = connection.execute(
                    f"DELETE FROM v2_feedback WHERE brief_item_id IN ({placeholders})",
                    brief_item_ids,
                ).rowcount
            counts["brief_items"] = connection.execute(
                "DELETE FROM v2_daily_brief_items WHERE brief_id = ?",
                (brief_id,),
            ).rowcount
            connection.execute(
                "DELETE FROM v2_daily_briefs WHERE brief_id = ?",
                (brief_id,),
            )
        return counts

    def add_daily_brief_item(
        self,
        *,
        brief_id: int,
        topic_id: int,
        conclusion_id: int | None,
        section: str,
        rank_order: int,
        title: str = "",
        summary: str = "",
        confidence_level: str | None = None,
        suggested_action: str | None = None,
        evidence_snapshot_ids: list[int] | None = None,
        dimensions: dict | None = None,
        historical_relationships: list[dict] | None = None,
        facts: list[dict] | None = None,
    ) -> DailyBriefItem:
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_daily_brief_items (
                    brief_id, topic_id, conclusion_id, section, rank_order,
                    title, summary, confidence_level, suggested_action,
                    evidence_snapshot_ids, dimensions, historical_relationships, facts
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    brief_id,
                    topic_id,
                    conclusion_id,
                    section,
                    rank_order,
                    title,
                    summary,
                    confidence_level,
                    suggested_action,
                    json.dumps(evidence_snapshot_ids or []),
                    json.dumps(dimensions or {}),
                    json.dumps(historical_relationships or []),
                    json.dumps(facts or []),
                ),
            )
        return self.list_daily_brief_items(brief_id)[-1]

    def list_daily_brief_items(self, brief_id: int) -> list[DailyBriefItem]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM v2_daily_brief_items
                WHERE brief_id = ?
                ORDER BY section, rank_order, brief_item_id
                """,
                (brief_id,),
            ).fetchall()
        return [daily_brief_item_from_row(row) for row in rows]

    def add_watchlist_entry(
        self,
        term: str,
        kind: str,
        created_at: datetime,
        topic_id: int | None = None,
    ) -> WatchlistEntry:
        require_utc(created_at, "created_at")
        with self._connection() as connection:
            existing = connection.execute(
                """
                SELECT *
                FROM v2_watchlist_entries
                WHERE lower(term) = lower(?) AND lower(kind) = lower(?)
                LIMIT 1
                """,
                (term, kind),
            ).fetchone()
            if existing is not None:
                return watchlist_entry_from_row(existing)
            cursor = connection.execute(
                """
                INSERT INTO v2_watchlist_entries (term, kind, created_at, topic_id)
                VALUES (?, ?, ?, ?)
                """,
                (term, kind, created_at.isoformat(), topic_id),
            )
        return self.list_watchlist_entries()[-1]

    def list_watchlist_entries(self) -> list[WatchlistEntry]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM v2_watchlist_entries
                ORDER BY entry_id DESC
                """
            ).fetchall()
        return [watchlist_entry_from_row(row) for row in rows]

    def record_feedback(
        self,
        *,
        brief_item_id: int | None,
        topic_id: int,
        feedback_type: str,
        created_at: datetime,
    ) -> FeedbackRecord:
        require_utc(created_at, "created_at")
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_feedback (brief_item_id, topic_id, feedback_type, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (brief_item_id, topic_id, feedback_type, created_at.isoformat()),
            )
        return self.list_feedback()[-1]

    def list_feedback(self, *, topic_id: int | None = None) -> list[FeedbackRecord]:
        where_clause = ""
        parameters: tuple[object, ...] = ()
        if topic_id is not None:
            where_clause = "WHERE topic_id = ?"
            parameters = (topic_id,)
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM v2_feedback
                {where_clause}
                ORDER BY feedback_id DESC
                """,
                parameters,
            ).fetchall()
        return [feedback_record_from_row(row) for row in rows]

    def create_deep_dive(
        self,
        *,
        topic_id: int,
        query: str,
        status: str,
        created_at: datetime,
        provider: str | None = None,
        model_id: str | None = None,
        prompt_version: str | None = None,
        evidence_snapshot_ids: list[int] | None = None,
        report: dict | None = None,
        completed_at: datetime | None = None,
        last_error: str | None = None,
    ) -> DeepDiveReport:
        require_utc(created_at, "created_at")
        if completed_at is not None:
            require_utc(completed_at, "completed_at")
        existing_versions = self.list_deep_dives(topic_id=topic_id)
        next_version = len(existing_versions) + 1
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_deep_dives (
                    topic_id, version, status, query, provider, model_id, prompt_version,
                    evidence_snapshot_ids, report, created_at, completed_at, last_error
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    topic_id,
                    next_version,
                    status,
                    query,
                    provider,
                    model_id,
                    prompt_version,
                    json.dumps(evidence_snapshot_ids or []),
                    json.dumps(report or {}),
                    created_at.isoformat(),
                    completed_at.isoformat() if completed_at else None,
                    last_error,
                ),
            )
        return self.get_deep_dive(cursor.lastrowid)

    def record_retention_decision(
        self,
        *,
        owner_type: str,
        owner_id: int,
        action: str,
        rule_id: str,
        reference_check: str,
        decided_at: datetime,
    ) -> RetentionDecision:
        require_utc(decided_at, "decided_at")
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_retention_decisions (
                    owner_type, owner_id, action, rule_id, reference_check, decided_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    owner_type,
                    owner_id,
                    action,
                    rule_id,
                    reference_check,
                    decided_at.isoformat(),
                ),
            )
        return self.list_retention_decisions()[-1]

    def list_retention_decisions(self) -> list[RetentionDecision]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM v2_retention_decisions
                ORDER BY decision_id
                """
            ).fetchall()
        return [retention_decision_from_row(row) for row in rows]

    def delete_source_snapshot(self, snapshot_id: int) -> None:
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM v2_source_snapshots WHERE snapshot_id = ?",
                (snapshot_id,),
            )

    def scrub_llm_call_payloads(self, llm_call_id: int) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE v2_llm_calls
                SET request_payload = '{}', response_payload = '{}'
                WHERE llm_call_id = ?
                """,
                (llm_call_id,),
            )

    def delete_operation(self, operation_id: int) -> None:
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM v2_operations WHERE operation_id = ?",
                (operation_id,),
            )

    def record_job_attempt_input(
        self,
        *,
        job_id: int,
        attempt_number: int,
        payload_reference: str,
        created_at: datetime,
    ) -> JobAttemptInput:
        require_utc(created_at, "created_at")
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_job_attempt_inputs (
                    job_id, attempt_number, payload_reference, created_at
                )
                VALUES (?, ?, ?, ?)
                """,
                (job_id, attempt_number, payload_reference, created_at.isoformat()),
            )
        return self.list_job_attempt_inputs()[-1]

    def list_job_attempt_inputs(self) -> list[JobAttemptInput]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM v2_job_attempt_inputs
                ORDER BY attempt_input_id
                """
            ).fetchall()
        return [job_attempt_input_from_row(row) for row in rows]

    def delete_job_attempt_input(self, attempt_input_id: int) -> None:
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM v2_job_attempt_inputs WHERE attempt_input_id = ?",
                (attempt_input_id,),
            )

    def get_deep_dive(self, deep_dive_id: int) -> DeepDiveReport:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM v2_deep_dives WHERE deep_dive_id = ?",
                (deep_dive_id,),
            ).fetchone()
        if row is None:
            raise KeyError(deep_dive_id)
        return deep_dive_from_row(row)

    def list_deep_dives(self, *, topic_id: int | None = None) -> list[DeepDiveReport]:
        where_clause = ""
        parameters: tuple[object, ...] = ()
        if topic_id is not None:
            where_clause = "WHERE topic_id = ?"
            parameters = (topic_id,)
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM v2_deep_dives
                {where_clause}
                ORDER BY deep_dive_id
                """,
                parameters,
            ).fetchall()
        return [deep_dive_from_row(row) for row in rows]

    def update_deep_dive(
        self,
        deep_dive_id: int,
        *,
        status: str | None = None,
        evidence_snapshot_ids: list[int] | None = None,
        report: dict | None = None,
        completed_at: datetime | None = None,
        last_error: str | None = None,
    ) -> DeepDiveReport:
        if completed_at is not None:
            require_utc(completed_at, "completed_at")
        current = self.get_deep_dive(deep_dive_id)
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE v2_deep_dives
                SET status = ?, evidence_snapshot_ids = ?, report = ?, completed_at = ?, last_error = ?
                WHERE deep_dive_id = ?
                """,
                (
                    status if status is not None else current.status,
                    json.dumps(evidence_snapshot_ids if evidence_snapshot_ids is not None else current.evidence_snapshot_ids),
                    json.dumps(report if report is not None else current.report),
                    completed_at.isoformat() if completed_at else (
                        current.completed_at.isoformat() if current.completed_at else None
                    ),
                    last_error if last_error is not None else current.last_error,
                    deep_dive_id,
                ),
            )
        return self.get_deep_dive(deep_dive_id)

    def record_operation(
        self,
        *,
        operation_type: str,
        status: str,
        occurred_at: datetime,
        details: dict,
    ) -> OperationRecord:
        require_utc(occurred_at, "occurred_at")
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_operations (operation_type, status, occurred_at, details)
                VALUES (?, ?, ?, ?)
                """,
                (operation_type, status, occurred_at.isoformat(), json.dumps(details)),
            )
            return OperationRecord(
                operation_id=cursor.lastrowid,
                operation_type=operation_type,
                status=status,
                occurred_at=occurred_at,
                details=details,
            )

    def record_operation_once(
        self,
        *,
        idempotency_key: str,
        operation_type: str,
        status: str,
        occurred_at: datetime,
        details: dict,
    ) -> OperationRecord:
        require_utc(occurred_at, "occurred_at")
        with self._connection() as connection:
            existing = connection.execute(
                "SELECT * FROM v2_operations WHERE idempotency_key = ?",
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                return operation_from_row(existing)
            cursor = connection.execute(
                """
                INSERT INTO v2_operations (
                    operation_type, status, occurred_at, details, idempotency_key
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    operation_type,
                    status,
                    occurred_at.isoformat(),
                    json.dumps(details),
                    idempotency_key,
                ),
            )
            return OperationRecord(
                operation_id=cursor.lastrowid,
                operation_type=operation_type,
                status=status,
                occurred_at=occurred_at,
                details=details,
                idempotency_key=idempotency_key,
            )

    def list_operations(self) -> list[OperationRecord]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM v2_operations ORDER BY operation_id"
            ).fetchall()
        return [operation_from_row(row) for row in rows]

    def record_llm_call(
        self,
        *,
        provider: str,
        model_id: str,
        prompt_version: str,
        occurred_at: datetime,
        research_run_id: int | None = None,
        thinking_mode: str | None = None,
        evidence_snapshot_ids: list[int] | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        latency_ms: int | None = None,
        retry_index: int = 0,
        estimated_cost_usd: float | None = None,
        request_payload: dict | None = None,
        response_payload: dict | None = None,
    ) -> LlmCallRecord:
        require_utc(occurred_at, "occurred_at")
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_llm_calls (
                    provider, model_id, prompt_version, research_run_id, thinking_mode,
                    evidence_snapshot_ids, input_tokens, output_tokens, latency_ms,
                    retry_index, estimated_cost_usd, request_payload, response_payload,
                    occurred_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    provider,
                    model_id,
                    prompt_version,
                    research_run_id,
                    thinking_mode,
                    json.dumps(evidence_snapshot_ids or []),
                    input_tokens,
                    output_tokens,
                    latency_ms,
                    retry_index,
                    estimated_cost_usd,
                    json.dumps(request_payload or {}),
                    json.dumps(response_payload or {}),
                    occurred_at.isoformat(),
                ),
            )
        return self.list_llm_calls(research_run_id=research_run_id)[-1]

    def list_llm_calls(
        self, *, research_run_id: int | None = None
    ) -> list[LlmCallRecord]:
        where_clause = ""
        parameters: tuple[object, ...] = ()
        if research_run_id is not None:
            where_clause = "WHERE research_run_id = ?"
            parameters = (research_run_id,)
        with self._connection() as connection:
            rows = connection.execute(
                f"""
                SELECT *
                FROM v2_llm_calls
                {where_clause}
                ORDER BY llm_call_id
                """,
                parameters,
            ).fetchall()
        return [llm_call_from_row(row) for row in rows]

    def save_embedding(
        self,
        *,
        owner_type: str,
        owner_id: int,
        model_name: str,
        model_version: str,
        input_hash: str,
        vector: list[float],
        created_at: datetime | None = None,
    ) -> EmbeddingRecord:
        if created_at is not None:
            require_utc(created_at, "created_at")
        with self._connection() as connection:
            cursor = connection.execute(
                """
                INSERT INTO v2_embeddings (
                    owner_type, owner_id, model_name, model_version, input_hash, vector, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    owner_type,
                    owner_id,
                    model_name,
                    model_version,
                    input_hash,
                    json.dumps(vector),
                    created_at.isoformat() if created_at else None,
                ),
            )
            return EmbeddingRecord(
                embedding_id=cursor.lastrowid,
                owner_type=owner_type,
                owner_id=owner_id,
                model_name=model_name,
                model_version=model_version,
                input_hash=input_hash,
                vector=vector,
                created_at=created_at,
            )

    def list_embeddings(self, *, owner_type: str, owner_id: int) -> list[EmbeddingRecord]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM v2_embeddings
                WHERE owner_type = ? AND owner_id = ?
                ORDER BY embedding_id
                """,
                (owner_type, owner_id),
            ).fetchall()
        return [embedding_from_row(row) for row in rows]

    def list_embeddings_for_cleanup(self) -> list[EmbeddingRecord]:
        with self._connection() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM v2_embeddings
                ORDER BY embedding_id
                """
            ).fetchall()
        return [embedding_from_row(row) for row in rows]

    def delete_embedding(self, embedding_id: int) -> None:
        with self._connection() as connection:
            connection.execute(
                "DELETE FROM v2_embeddings WHERE embedding_id = ?",
                (embedding_id,),
            )

    def set_setting(self, key: str, value: object) -> None:
        with self._connection() as connection:
            connection.execute(
                """
                INSERT INTO v2_settings (setting_key, value)
                VALUES (?, ?)
                ON CONFLICT(setting_key) DO UPDATE SET value = excluded.value
                """,
                (key, json.dumps(value)),
            )

    def get_setting(self, key: str) -> object:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT value FROM v2_settings WHERE setting_key = ?",
                (key,),
            ).fetchone()
        if row is None:
            raise KeyError(key)
        return json.loads(row["value"])

    def _get_candidate_signal(
        self, connection: sqlite3.Connection, signal_id: int
    ) -> CandidateSignal:
        row = connection.execute(
            "SELECT * FROM v2_candidate_signals WHERE signal_id = ?",
            (signal_id,),
        ).fetchone()
        return candidate_signal_from_row(row)

    def _get_source_snapshot(
        self, connection: sqlite3.Connection, snapshot_id: int
    ) -> SourceSnapshot:
        row = connection.execute(
            "SELECT * FROM v2_source_snapshots WHERE snapshot_id = ?",
            (snapshot_id,),
        ).fetchone()
        return source_snapshot_from_row(row)

    def get_source_snapshot(self, snapshot_id: int) -> SourceSnapshot:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM v2_source_snapshots WHERE snapshot_id = ?",
                (snapshot_id,),
            ).fetchone()
        if row is None:
            raise KeyError(snapshot_id)
        return source_snapshot_from_row(row)


def require_utc(value: datetime, field_name: str) -> None:
    if value.tzinfo is None or value.utcoffset() != timezone.utc.utcoffset(value):
        raise ValueError(f"{field_name} must be a timezone-aware UTC value")


def ensure_column(
    connection: sqlite3.Connection,
    *,
    table_name: str,
    column_name: str,
    column_sql: str,
) -> None:
    columns = connection.execute(f"PRAGMA table_info({table_name})").fetchall()
    if not any(column["name"] == column_name for column in columns):
        connection.execute(
            f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_sql}"
        )


def operation_from_row(row: sqlite3.Row) -> OperationRecord:
    values = dict(row)
    values["details"] = json.loads(values["details"])
    return OperationRecord.model_validate(values)


def candidate_signal_from_row(row: sqlite3.Row) -> CandidateSignal:
    values = dict(row)
    values["categories"] = json.loads(values.get("categories") or "[]")
    values["evidence_url"] = values.get("evidence_url") or values["canonical_url"]
    return CandidateSignal.model_validate(values)


def embedding_from_row(row: sqlite3.Row) -> EmbeddingRecord:
    values = dict(row)
    values["vector"] = json.loads(values["vector"])
    return EmbeddingRecord.model_validate(values)


def research_run_from_row(row: sqlite3.Row) -> ResearchRun:
    values = dict(row)
    values["priority_inputs"] = json.loads(values.get("priority_inputs") or "{}")
    values["deterministic_facts"] = json.loads(values.get("deterministic_facts") or "[]")
    return ResearchRun.model_validate(values)


def research_conclusion_from_row(row: sqlite3.Row) -> ResearchConclusion:
    values = dict(row)
    values["evidence_snapshot_ids"] = json.loads(values["evidence_snapshot_ids"])
    values["facts"] = json.loads(values.get("facts") or "[]")
    return ResearchConclusion.model_validate(values)


def llm_call_from_row(row: sqlite3.Row) -> LlmCallRecord:
    values = dict(row)
    values["evidence_snapshot_ids"] = json.loads(values.get("evidence_snapshot_ids") or "[]")
    values["request_payload"] = json.loads(values.get("request_payload") or "{}")
    values["response_payload"] = json.loads(values.get("response_payload") or "{}")
    return LlmCallRecord.model_validate(values)


def daily_brief_from_row(row: sqlite3.Row) -> DailyBrief:
    values = dict(row)
    values["coverage_note"] = json.loads(values.get("coverage_note") or "{}")
    return DailyBrief.model_validate(values)


def daily_brief_item_from_row(row: sqlite3.Row) -> DailyBriefItem:
    values = dict(row)
    values["evidence_snapshot_ids"] = json.loads(values.get("evidence_snapshot_ids") or "[]")
    values["dimensions"] = json.loads(values.get("dimensions") or "{}")
    values["historical_relationships"] = json.loads(values.get("historical_relationships") or "[]")
    values["facts"] = json.loads(values.get("facts") or "[]")
    return DailyBriefItem.model_validate(values)


def source_snapshot_from_row(row: sqlite3.Row) -> SourceSnapshot:
    values = dict(row)
    values["adoption_signals"] = json.loads(values.get("adoption_signals") or "{}")
    return SourceSnapshot.model_validate(values)


def deep_dive_from_row(row: sqlite3.Row) -> DeepDiveReport:
    values = dict(row)
    values["evidence_snapshot_ids"] = json.loads(values.get("evidence_snapshot_ids") or "[]")
    values["report"] = json.loads(values.get("report") or "{}")
    return DeepDiveReport.model_validate(values)


def watchlist_entry_from_row(row: sqlite3.Row) -> WatchlistEntry:
    return WatchlistEntry.model_validate(dict(row))


def feedback_record_from_row(row: sqlite3.Row) -> FeedbackRecord:
    return FeedbackRecord.model_validate(dict(row))


def signal_development_from_row(row: sqlite3.Row) -> SignalDevelopment:
    values = dict(row)
    values["metadata"] = json.loads(values.get("metadata") or "{}")
    return SignalDevelopment.model_validate(values)


def job_attempt_input_from_row(row: sqlite3.Row) -> JobAttemptInput:
    return JobAttemptInput.model_validate(dict(row))


def retention_decision_from_row(row: sqlite3.Row) -> RetentionDecision:
    return RetentionDecision.model_validate(dict(row))
