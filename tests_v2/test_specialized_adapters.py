import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from hotspot_v2.jobs import JobQueue
from hotspot_v2.persistence import V2Repository
from hotspot_v2.worker import create_worker


ARXIV_FIXTURE = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2606.00001v1</id>
    <updated>2026-06-09T01:00:00Z</updated>
    <published>2026-06-09T01:00:00Z</published>
    <title>Agent Workflow Reliability</title>
    <summary>Evaluating agent workflow reliability with tool execution traces.</summary>
    <author><name>Jane Doe</name></author>
    <author><name>John Roe</name></author>
  </entry>
</feed>
"""


class SpecializedAdapterTests(unittest.TestCase):
    def test_hackernews_adapter_preserves_story_identity_and_adoption_semantics(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="hackernews-top",
                name="Hacker News Top",
                kind="hackernews",
                url="https://news.ycombinator.com/",
            )
            fetcher_state = {
                "stories": [
                    {
                        "id": 1001,
                        "title": "Tool execution traces for agents",
                        "url": "https://example.com/hn-1001",
                        "score": 42,
                        "descendants": 17,
                        "time": 1781053200,
                    },
                    {
                        "id": 1002,
                        "title": "Another story",
                        "url": "https://example.com/hn-1002",
                        "score": 35,
                        "descendants": 11,
                        "time": 1781056800,
                    },
                ]
            }
            worker = create_worker(
                db_path,
                hackernews_fetchers={
                    "hackernews-top": lambda _url: fetcher_state["stories"],
                },
            )
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="collect_source",
                payload_reference="hackernews-top",
                idempotency_key="hn:first",
                created_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )
            first = worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))
            queue.enqueue(
                job_type="collect_source",
                payload_reference="hackernews-top",
                idempotency_key="hn:second",
                created_at=datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc),
            )
            second = worker.run_once(datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc))

            signals = repository.list_candidate_signals()
            first_snapshots = repository.list_source_snapshots(signals[0].signal_id)

            self.assertEqual(first.status, "completed")
            self.assertEqual(second.status, "completed")
            self.assertEqual(len(signals), 2)
            self.assertEqual(signals[0].external_id, "1001")
            self.assertEqual(
                signals[0].published_at,
                datetime.fromtimestamp(1781053200, tz=timezone.utc),
            )
            self.assertEqual(first_snapshots[0].adoption_signals, {"score": 42, "comments": 17})
            self.assertEqual(len(first_snapshots), 2)

    def test_hackernews_rate_limit_failure_updates_source_reliability(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="hackernews-top",
                name="Hacker News Top",
                kind="hackernews",
                url="https://news.ycombinator.com/",
            )
            worker = create_worker(
                db_path,
                hackernews_fetchers={
                    "hackernews-top": lambda _url: (_ for _ in ()).throw(RuntimeError("429 rate limit")),
                },
            )
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="collect_source",
                payload_reference="hackernews-top",
                idempotency_key="hn:rate-limit",
                created_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )

            job = worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))
            source = repository.get_source("hackernews-top")

            self.assertEqual(job.status, "queued")
            self.assertIn("429 rate limit", job.last_error)
            self.assertEqual(source.failure_count, 1)
            self.assertEqual(repository.list_candidate_signals(), [])

    def test_arxiv_adapter_preserves_entry_identity_and_unchanged_observation_behavior(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="arxiv-ai",
                name="arXiv AI",
                kind="arxiv",
                url="http://export.arxiv.org/api/query?search_query=cat:cs.AI",
            )
            worker = create_worker(
                db_path,
                arxiv_fetchers={"arxiv-ai": lambda _url: ARXIV_FIXTURE},
            )
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="collect_source",
                payload_reference="arxiv-ai",
                idempotency_key="arxiv:first",
                created_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )
            first = worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))
            queue.enqueue(
                job_type="collect_source",
                payload_reference="arxiv-ai",
                idempotency_key="arxiv:second",
                created_at=datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc),
            )
            second = worker.run_once(datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc))

            signals = repository.list_candidate_signals()
            snapshots = repository.list_source_snapshots(signals[0].signal_id)
            operations = repository.list_operations()

            self.assertEqual(first.status, "completed")
            self.assertEqual(second.status, "completed")
            self.assertEqual(len(signals), 1)
            self.assertEqual(signals[0].external_id, "http://arxiv.org/abs/2606.00001v1")
            self.assertEqual(signals[0].published_at, datetime(2026, 6, 9, 1, 0, tzinfo=timezone.utc))
            self.assertEqual(snapshots[0].adoption_signals, {"authors": 2})
            self.assertEqual([operation.details["unchanged"] for operation in operations], [0, 1])


if __name__ == "__main__":
    unittest.main()
