import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from collections.abc import Iterator
from collections.abc import Callable

from pydantic import BaseModel

from hotspot_v2.persistence import V2Repository, require_utc


class Job(BaseModel):
    job_id: int
    job_type: str
    payload_reference: str
    status: str
    stage: str
    attempts: int
    last_error: str | None
    idempotency_key: str
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class JobQueue:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        self.repository = V2Repository(self.db_path)
        with self._connection() as connection:
            connection.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS v2_jobs_active_idempotency
                ON v2_jobs(idempotency_key)
                WHERE status IN ('queued', 'running')
                """
            )

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def enqueue(
        self,
        *,
        job_type: str,
        payload_reference: str,
        idempotency_key: str,
        created_at: datetime,
    ) -> Job:
        require_utc(created_at, "created_at")
        with self._connection() as connection:
            existing = connection.execute(
                """
                SELECT *
                FROM v2_jobs
                WHERE idempotency_key = ?
                  AND status IN ('queued', 'running')
                LIMIT 1
                """,
                (idempotency_key,),
            ).fetchone()
            if existing is not None:
                return Job.model_validate(dict(existing))
            cursor = connection.execute(
                """
                INSERT INTO v2_jobs (
                    job_type, payload_reference, status, stage, attempts,
                    idempotency_key, created_at
                )
                VALUES (?, ?, 'queued', 'queued', 0, ?, ?)
                """,
                (job_type, payload_reference, idempotency_key, created_at.isoformat()),
            )
            row = connection.execute(
                "SELECT * FROM v2_jobs WHERE job_id = ?",
                (cursor.lastrowid,),
            ).fetchone()
            return Job.model_validate(dict(row))

    def list_jobs(self) -> list[Job]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT * FROM v2_jobs ORDER BY job_id"
            ).fetchall()
        return [Job.model_validate(dict(row)) for row in rows]

    def get_job(self, job_id: int) -> Job:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT * FROM v2_jobs WHERE job_id = ?",
                (job_id,),
            ).fetchone()
        if row is None:
            raise KeyError(job_id)
        return Job.model_validate(dict(row))

    def claim_next(self, started_at: datetime) -> Job | None:
        require_utc(started_at, "started_at")
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT job_id
                FROM v2_jobs
                WHERE status = 'queued'
                ORDER BY job_id
                LIMIT 1
                """
            ).fetchone()
            if row is None:
                return None
            connection.execute(
                """
                UPDATE v2_jobs
                SET status = 'running',
                    stage = 'executing',
                    attempts = attempts + 1,
                    started_at = ?,
                    last_error = NULL
                WHERE job_id = ?
                """,
                (started_at.isoformat(), row["job_id"]),
            )
            claimed = connection.execute(
                "SELECT * FROM v2_jobs WHERE job_id = ?",
                (row["job_id"],),
            ).fetchone()
            job = Job.model_validate(dict(claimed))
        self.repository.record_job_attempt_input(
            job_id=job.job_id,
            attempt_number=job.attempts,
            payload_reference=job.payload_reference,
            created_at=started_at,
        )
        return job

    def retry(self, job_id: int, error: str) -> Job:
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE v2_jobs
                SET status = 'queued', stage = 'retry', last_error = ?
                WHERE job_id = ?
                """,
                (error, job_id),
            )
        return self.get_job(job_id)

    def fail(self, job_id: int, error: str, failed_at: datetime) -> Job:
        require_utc(failed_at, "failed_at")
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE v2_jobs
                SET status = 'failed',
                    stage = 'failed',
                    last_error = ?,
                    completed_at = ?
                WHERE job_id = ?
                """,
                (error, failed_at.isoformat(), job_id),
            )
        return self.get_job(job_id)

    def recover_running(self, error: str) -> int:
        with self._connection() as connection:
            cursor = connection.execute(
                """
                UPDATE v2_jobs
                SET status = 'queued',
                    stage = 'retry',
                    last_error = ?,
                    started_at = NULL
                WHERE status = 'running'
                """,
                (error,),
            )
        return cursor.rowcount

    def complete(self, job_id: int, completed_at: datetime) -> Job:
        require_utc(completed_at, "completed_at")
        with self._connection() as connection:
            connection.execute(
                """
                UPDATE v2_jobs
                SET status = 'completed', stage = 'completed', completed_at = ?
                WHERE job_id = ?
                """,
                (completed_at.isoformat(), job_id),
            )
        return self.get_job(job_id)


JobHandler = Callable[[Job], None]


class WorkerRuntime:
    def __init__(
        self,
        queue: JobQueue,
        handlers: dict[str, JobHandler],
        *,
        max_attempts: int = 3,
    ):
        self.queue = queue
        self.handlers = handlers
        self.max_attempts = max_attempts

    def run_once(self, now: datetime) -> Job | None:
        job = self.queue.claim_next(now)
        if job is None:
            return None
        try:
            self.handlers[job.job_type](job)
        except Exception as exc:
            if job.attempts >= self.max_attempts:
                return self.queue.fail(job.job_id, str(exc), now)
            return self.queue.retry(job.job_id, str(exc))
        return self.queue.complete(job.job_id, now)
