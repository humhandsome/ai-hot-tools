import os
import time
from collections.abc import Callable
from datetime import datetime, timezone

from hotspot_v2.jobs import Job, JobQueue
from hotspot_v2.persistence import V2Repository, require_utc


class SchedulerRuntime:
    def __init__(self, queue: JobQueue, repository: V2Repository | None = None):
        self.queue = queue
        self.repository = repository

    def enqueue(
        self,
        *,
        job_type: str,
        payload_reference: str,
        idempotency_key: str,
        now: datetime,
    ) -> Job:
        return self.queue.enqueue(
            job_type=job_type,
            payload_reference=payload_reference,
            idempotency_key=idempotency_key,
            created_at=now,
        )

    def tick(self, now: datetime) -> list[Job]:
        require_utc(now, "now")
        if self.repository is None:
            return []
        created: list[Job] = []
        occurrence = now.strftime("%Y-%m-%dT%H:%M")
        collection_schedules = self._get_setting("collection_schedules", [])
        for schedule in collection_schedules:
            if not schedule.get("enabled"):
                continue
            if schedule.get("run_at") != now.strftime("%H:%M"):
                continue
            source_id = schedule["source_id"]
            created.append(
                self.enqueue(
                    job_type="collect_source",
                    payload_reference=source_id,
                    idempotency_key=f"schedule:collect_source:{source_id}:{occurrence}",
                    now=now,
                )
            )
        brief_schedule = self._get_setting(
            "brief_schedule",
            {"enabled": False, "run_at": "09:30"},
        )
        if brief_schedule.get("enabled") and brief_schedule.get("run_at") == now.strftime("%H:%M"):
            created.append(
                self.enqueue(
                    job_type="generate_daily_brief",
                    payload_reference=now.date().isoformat(),
                    idempotency_key=f"schedule:generate_daily_brief:{occurrence}",
                    now=now,
                )
            )
        return created

    def _get_setting(self, key: str, default: object) -> object:
        try:
            return self.repository.get_setting(key) if self.repository is not None else default
        except KeyError:
            return default


def run_scheduler_loop(
    scheduler: SchedulerRuntime,
    *,
    poll_seconds: float = 30.0,
    now_factory: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    sleep: Callable[[float], None] = time.sleep,
    max_iterations: int | None = None,
) -> None:
    iterations = 0
    while max_iterations is None or iterations < max_iterations:
        scheduler.tick(now_factory())
        iterations += 1
        sleep(poll_seconds)


def main() -> None:
    db_path = os.getenv("HOTSPOT_DB_PATH", "var/hotspot-v2.db")
    poll_seconds = float(os.getenv("HOTSPOT_SCHEDULER_POLL_SECONDS", "30"))
    scheduler = SchedulerRuntime(JobQueue(db_path), V2Repository(db_path))
    print("Operational Intelligence Loop scheduler is ready.", flush=True)
    try:
        run_scheduler_loop(scheduler, poll_seconds=poll_seconds)
    except KeyboardInterrupt:
        print("Operational Intelligence Loop scheduler stopped.", flush=True)


if __name__ == "__main__":
    main()
