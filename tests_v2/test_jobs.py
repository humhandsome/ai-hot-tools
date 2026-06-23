import tempfile
import unittest
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from hotspot_v2.jobs import JobQueue, WorkerRuntime
from hotspot_v2.persistence import V2Repository
from hotspot_v2.scheduler import SchedulerRuntime, run_scheduler_loop
from hotspot_v2.web import create_app
from hotspot_v2.worker import run_worker_loop


class JobQueueTests(unittest.TestCase):
    def test_worker_loop_keeps_polling_and_sleeps_when_idle(self):
        class FakeWorker:
            def __init__(self):
                self.calls = []

            def run_once(self, now):
                self.calls.append(now)
                return None

        worker = FakeWorker()
        sleeps = []
        now = datetime(2026, 6, 9, 4, 0, tzinfo=timezone.utc)

        run_worker_loop(
            worker,
            poll_seconds=0.25,
            now_factory=lambda: now,
            sleep=sleeps.append,
            max_iterations=2,
        )

        self.assertEqual(worker.calls, [now, now])
        self.assertEqual(sleeps, [0.25, 0.25])

    def test_scheduler_loop_ticks_repeatedly(self):
        class FakeScheduler:
            def __init__(self):
                self.calls = []

            def tick(self, now):
                self.calls.append(now)
                return []

        scheduler = FakeScheduler()
        sleeps = []
        now = datetime(2026, 6, 9, 4, 0, tzinfo=timezone.utc)

        run_scheduler_loop(
            scheduler,
            poll_seconds=30,
            now_factory=lambda: now,
            sleep=sleeps.append,
            max_iterations=2,
        )

        self.assertEqual(scheduler.calls, [now, now])
        self.assertEqual(sleeps, [30, 30])

    def test_duplicate_active_idempotency_key_returns_one_job(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            queue = JobQueue(Path(temp_dir) / "hotspot-v2.db")
            created_at = datetime(2026, 6, 9, 4, 0, tzinfo=timezone.utc)

            first = queue.enqueue(
                job_type="collect_source",
                payload_reference="github-changelog",
                idempotency_key="collect:github-changelog:2026-06-09T04",
                created_at=created_at,
            )
            second = queue.enqueue(
                job_type="collect_source",
                payload_reference="github-changelog",
                idempotency_key="collect:github-changelog:2026-06-09T04",
                created_at=created_at,
            )

            self.assertEqual(first.job_id, second.job_id)
            self.assertEqual(len(queue.list_jobs()), 1)

    def test_worker_claims_retries_and_completes_a_job(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            queue = JobQueue(Path(temp_dir) / "hotspot-v2.db")
            job = queue.enqueue(
                job_type="representative",
                payload_reference="signal-1",
                idempotency_key="representative:signal-1",
                created_at=datetime(2026, 6, 9, 4, 0, tzinfo=timezone.utc),
            )
            calls = []

            def flaky_handler(_job):
                calls.append("called")
                if len(calls) == 1:
                    raise RuntimeError("temporary failure")

            worker = WorkerRuntime(queue, {"representative": flaky_handler})

            first_result = worker.run_once(datetime(2026, 6, 9, 4, 1, tzinfo=timezone.utc))
            second_result = worker.run_once(datetime(2026, 6, 9, 4, 2, tzinfo=timezone.utc))

            self.assertEqual(first_result.status, "queued")
            self.assertEqual(first_result.attempts, 1)
            self.assertEqual(first_result.last_error, "temporary failure")
            self.assertEqual(second_result.status, "completed")
            self.assertEqual(queue.get_job(job.job_id).status, "completed")

    def test_permanently_failing_job_does_not_block_later_jobs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            queue = JobQueue(Path(temp_dir) / "hotspot-v2.db")
            created_at = datetime(2026, 6, 9, 4, 0, tzinfo=timezone.utc)
            first = queue.enqueue(
                job_type="failing",
                payload_reference="broken-source",
                idempotency_key="failing:broken-source",
                created_at=created_at,
            )
            second = queue.enqueue(
                job_type="working",
                payload_reference="healthy-source",
                idempotency_key="working:healthy-source",
                created_at=created_at,
            )
            completed = []
            worker = WorkerRuntime(
                queue,
                {
                    "failing": lambda _job: (_ for _ in ()).throw(RuntimeError("permanent")),
                    "working": lambda job: completed.append(job.payload_reference),
                },
                max_attempts=2,
            )

            worker.run_once(datetime(2026, 6, 9, 4, 1, tzinfo=timezone.utc))
            failed = worker.run_once(datetime(2026, 6, 9, 4, 2, tzinfo=timezone.utc))
            succeeded = worker.run_once(datetime(2026, 6, 9, 4, 3, tzinfo=timezone.utc))

            self.assertEqual(failed.status, "failed")
            self.assertEqual(succeeded.status, "completed")
            self.assertEqual(queue.get_job(first.job_id).status, "failed")
            self.assertEqual(queue.get_job(second.job_id).status, "completed")
            self.assertEqual(completed, ["healthy-source"])

    def test_worker_startup_recovers_interrupted_running_job(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            queue = JobQueue(Path(temp_dir) / "hotspot-v2.db")
            queued = queue.enqueue(
                job_type="representative",
                payload_reference="signal-1",
                idempotency_key="representative:signal-1",
                created_at=datetime(2026, 6, 9, 4, 0, tzinfo=timezone.utc),
            )
            queue.claim_next(datetime(2026, 6, 9, 4, 1, tzinfo=timezone.utc))

            recovered = queue.recover_running("Worker restarted before completion.")

            self.assertEqual(recovered, 1)
            job = queue.get_job(queued.job_id)
            self.assertEqual(job.status, "queued")
            self.assertEqual(job.stage, "retry")
            self.assertEqual(job.last_error, "Worker restarted before completion.")

    def test_retry_does_not_duplicate_a_representative_domain_record(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            queue = JobQueue(db_path)
            repository = V2Repository(db_path)
            queue.enqueue(
                job_type="representative",
                payload_reference="signal-1",
                idempotency_key="representative:signal-1",
                created_at=datetime(2026, 6, 9, 4, 0, tzinfo=timezone.utc),
            )
            calls = []

            def interrupted_handler(job):
                repository.record_operation_once(
                    idempotency_key=job.idempotency_key,
                    operation_type="representative",
                    status="completed",
                    occurred_at=datetime(2026, 6, 9, 4, 1, tzinfo=timezone.utc),
                    details={"payload_reference": job.payload_reference},
                )
                calls.append("called")
                if len(calls) == 1:
                    raise RuntimeError("worker interrupted")

            worker = WorkerRuntime(queue, {"representative": interrupted_handler})
            worker.run_once(datetime(2026, 6, 9, 4, 1, tzinfo=timezone.utc))
            worker.run_once(datetime(2026, 6, 9, 4, 2, tzinfo=timezone.utc))

            self.assertEqual(len(repository.list_operations()), 1)

    def test_job_api_enqueues_and_exposes_persistent_job_state(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            client = TestClient(create_app(Path(temp_dir) / "hotspot-v2.db"))

            enqueue_response = client.post(
                "/api/v1/jobs",
                json={
                    "job_type": "collect_source",
                    "payload_reference": "github-changelog",
                    "idempotency_key": "collect:github-changelog:manual-1",
                },
            )
            job_id = enqueue_response.json()["data"]["job_id"]
            detail_response = client.get(f"/api/v1/jobs/{job_id}")
            list_response = client.get("/api/v1/jobs")

            self.assertEqual(enqueue_response.status_code, 202)
            self.assertEqual(detail_response.json()["data"]["status"], "queued")
            self.assertEqual(list_response.json()["meta"]["pagination"]["total_items"], 1)

    def test_scheduler_enqueues_without_loading_worker_handlers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            queue = JobQueue(Path(temp_dir) / "hotspot-v2.db")
            scheduler = SchedulerRuntime(queue)

            job = scheduler.enqueue(
                job_type="collect_source",
                payload_reference="github-changelog",
                idempotency_key="schedule:github-changelog:2026-06-09T04",
                now=datetime(2026, 6, 9, 4, 0, tzinfo=timezone.utc),
            )
            import_check = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    (
                        "import sys; import hotspot_v2.scheduler; "
                        "raise SystemExit(1 if 'hotspot_v2.worker' in sys.modules else 0)"
                    ),
                ],
                capture_output=True,
                text=True,
            )

            self.assertEqual(job.status, "queued")
            self.assertEqual(import_check.returncode, 0, import_check.stderr)

    def test_scheduler_tick_enqueues_collection_and_brief_jobs_once_per_occurrence(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            queue = JobQueue(db_path)
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )
            repository.set_setting(
                "collection_schedules",
                [
                    {
                        "source_id": "github-changelog",
                        "enabled": True,
                        "run_at": "09:30",
                    }
                ],
            )
            repository.set_setting(
                "brief_schedule",
                {"enabled": True, "run_at": "10:00"},
            )
            scheduler = SchedulerRuntime(queue, repository)

            first_tick = scheduler.tick(datetime(2026, 6, 9, 9, 30, tzinfo=timezone.utc))
            repeated_tick = scheduler.tick(datetime(2026, 6, 9, 9, 30, 45, tzinfo=timezone.utc))
            brief_tick = scheduler.tick(datetime(2026, 6, 9, 10, 0, tzinfo=timezone.utc))
            jobs = queue.list_jobs()

            self.assertEqual(len(first_tick), 1)
            self.assertEqual(len(repeated_tick), 1)
            self.assertEqual(len(brief_tick), 1)
            self.assertEqual(len(jobs), 2)
            self.assertEqual(jobs[0].job_type, "collect_source")
            self.assertEqual(jobs[1].job_type, "generate_daily_brief")
            self.assertEqual(jobs[0].payload_reference, "github-changelog")
            self.assertEqual(jobs[1].payload_reference, "2026-06-09")

    def test_scheduler_uses_updated_settings_without_restart(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            queue = JobQueue(db_path)
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )
            repository.create_source(
                source_id="docs-json",
                name="Docs JSON",
                kind="json",
                url="https://example.com/docs.json",
            )
            repository.set_setting(
                "collection_schedules",
                [
                    {
                        "source_id": "github-changelog",
                        "enabled": True,
                        "run_at": "09:30",
                    }
                ],
            )
            scheduler = SchedulerRuntime(queue, repository)

            scheduler.tick(datetime(2026, 6, 9, 9, 30, tzinfo=timezone.utc))
            repository.set_setting(
                "collection_schedules",
                [
                    {
                        "source_id": "docs-json",
                        "enabled": True,
                        "run_at": "11:00",
                    }
                ],
            )
            scheduler.tick(datetime(2026, 6, 9, 11, 0, tzinfo=timezone.utc))
            jobs = queue.list_jobs()

            self.assertEqual([job.payload_reference for job in jobs], ["github-changelog", "docs-json"])


if __name__ == "__main__":
    unittest.main()
