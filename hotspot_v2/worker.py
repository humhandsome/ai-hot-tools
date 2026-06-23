import os
import time
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path

from hotspot_v2.collection import collect_source as collect_configured_source
from hotspot_v2.briefs import generate_daily_brief
from hotspot_v2.deep_dives import run_deep_dive_job
from hotspot_v2.jobs import JobQueue, WorkerRuntime
from hotspot_v2.persistence import V2Repository
from hotspot_v2.retention import run_cleanup_retention
from hotspot_v2.research import enqueue_research_run, run_research_job


def create_worker(
    db_path: str | Path,
    *,
    rss_fetchers: dict[str, object] | None = None,
    json_fetchers: dict[str, object] | None = None,
    github_fetchers: dict[str, object] | None = None,
    hackernews_fetchers: dict[str, object] | None = None,
    arxiv_fetchers: dict[str, object] | None = None,
    research_providers: dict[str, object] | None = None,
    deep_dive_providers: dict[str, object] | None = None,
) -> WorkerRuntime:
    repository = V2Repository(db_path)
    queue = JobQueue(db_path)
    queue.recover_running("Worker restarted before completion.")
    rss_fetchers = rss_fetchers or {}
    json_fetchers = json_fetchers or {}
    github_fetchers = github_fetchers or {}
    hackernews_fetchers = hackernews_fetchers or {}
    arxiv_fetchers = arxiv_fetchers or {}
    research_providers = research_providers or {}
    deep_dive_providers = deep_dive_providers or {}

    def collect_source(job):
        result = collect_configured_source(
            repository,
            job.payload_reference,
            rss_fetch_text=rss_fetchers.get(job.payload_reference),
            json_fetch=json_fetchers.get(job.payload_reference),
            github_fetch=github_fetchers.get(job.payload_reference),
            hackernews_fetch=hackernews_fetchers.get(job.payload_reference),
            arxiv_fetch=arxiv_fetchers.get(job.payload_reference),
            observed_at=job.started_at,
        )
        source = repository.get_source(job.payload_reference)
        try:
            auto_research = bool(repository.get_setting("github_search_auto_research"))
        except KeyError:
            auto_research = False
        if source.kind == "github_search" and auto_research:
            for topic_id in result.affected_topic_ids:
                active_runs = [
                    run
                    for run in repository.list_research_runs(topic_id=topic_id)
                    if run.status in {"queued", "running"}
                ]
                if not active_runs:
                    enqueue_research_run(
                        repository,
                        queue,
                        topic_id=topic_id,
                        now=job.started_at,
                    )

    def research_topic(job):
        run_research_job(
            repository,
            research_run_id=int(job.payload_reference),
            job_attempt=job.attempts,
            now=job.started_at,
            research_providers=research_providers,
        )

    def generate_brief(job):
        generate_daily_brief(
            repository,
            briefing_date=job.payload_reference,
            now=job.started_at,
        )

    def generate_deep_dive(job):
        run_deep_dive_job(
            repository,
            deep_dive_id=int(job.payload_reference),
            now=job.started_at,
            deep_dive_providers=deep_dive_providers,
            rss_fetchers=rss_fetchers,
            json_fetchers=json_fetchers,
            github_fetchers=github_fetchers,
            hackernews_fetchers=hackernews_fetchers,
            arxiv_fetchers=arxiv_fetchers,
        )

    def cleanup_retention(job):
        run_cleanup_retention(repository, now=job.started_at)

    return WorkerRuntime(
        queue,
        {
            "collect_source": collect_source,
            "research_topic": research_topic,
            "generate_daily_brief": generate_brief,
            "generate_deep_dive": generate_deep_dive,
            "cleanup_retention": cleanup_retention,
        },
    )


def run_worker_loop(
    worker: WorkerRuntime,
    *,
    poll_seconds: float = 1.0,
    now_factory: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    sleep: Callable[[float], None] = time.sleep,
    max_iterations: int | None = None,
) -> None:
    iterations = 0
    while max_iterations is None or iterations < max_iterations:
        result = worker.run_once(now_factory())
        iterations += 1
        if result is None or result.status == "queued":
            sleep(poll_seconds)


def main() -> None:
    db_path = os.getenv("HOTSPOT_DB_PATH", "var/hotspot-v2.db")
    poll_seconds = float(os.getenv("HOTSPOT_WORKER_POLL_SECONDS", "1"))
    print("Operational Intelligence Loop worker is ready.", flush=True)
    try:
        run_worker_loop(create_worker(db_path), poll_seconds=poll_seconds)
    except KeyboardInterrupt:
        print("Operational Intelligence Loop worker stopped.", flush=True)


if __name__ == "__main__":
    main()
