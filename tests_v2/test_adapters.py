import os
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from hotspot_v2.jobs import JobQueue
from hotspot_v2.persistence import V2Repository
from hotspot_v2.web import create_app
from hotspot_v2.worker import create_worker


class StructuredAdapterTests(unittest.TestCase):
    def test_github_search_source_requests_ten_repositories(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-ai-tools",
                name="GitHub AI Tools",
                kind="github_search",
                url=(
                    "https://api.github.com/search/repositories?"
                    "q=AI+tool&sort=stars&order=desc&per_page=10"
                ),
            )
            requested_urls: list[str] = []

            worker = create_worker(
                db_path,
                github_fetchers={
                    "github-ai-tools": lambda url, _headers=None: (
                        requested_urls.append(url)
                        or {"total_count": 0, "items": []}
                    )
                },
            )
            JobQueue(db_path).enqueue(
                job_type="collect_source",
                payload_reference="github-ai-tools",
                idempotency_key="github-search:ten",
                created_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )

            worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))

            self.assertEqual(len(requested_urls), 1)
            self.assertIn("per_page=10", requested_urls[0])

    def test_github_search_source_can_add_recent_days_filter_dynamically(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-ai-tools",
                name="GitHub AI Tools",
                kind="github_search",
                url=(
                    "https://api.github.com/search/repositories?"
                    "q=AI+tool&sort=updated&order=desc&per_page=10&recent_days=1&time_field=pushed"
                ),
            )
            requested_urls: list[str] = []

            worker = create_worker(
                db_path,
                github_fetchers={
                    "github-ai-tools": lambda url, _headers=None: (
                        requested_urls.append(url)
                        or {"total_count": 0, "items": []}
                    )
                },
            )
            JobQueue(db_path).enqueue(
                job_type="collect_source",
                payload_reference="github-ai-tools",
                idempotency_key="github-search:recent-days",
                created_at=datetime(2026, 6, 17, 2, 0, tzinfo=timezone.utc),
            )

            worker.run_once(datetime(2026, 6, 17, 2, 0, tzinfo=timezone.utc))

            self.assertEqual(len(requested_urls), 1)
            query = parse_qs(urlsplit(requested_urls[0]).query)
            self.assertEqual(query["sort"][0], "updated")
            self.assertEqual(query["per_page"][0], "10")
            self.assertNotIn("recent_days", query)
            self.assertNotIn("time_field", query)
            self.assertIn("pushed:>=2026-06-17", query["q"][0])

    def test_github_search_auto_research_queues_one_run_per_changed_repository(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-ai-tools",
                name="GitHub AI Tools",
                kind="github_search",
                url="https://api.github.com/search/repositories?q=AI+tool",
            )
            repository.set_setting("github_search_auto_research", True)
            repositories = [
                {
                    "id": index,
                    "full_name": name,
                    "html_url": f"https://github.com/{name}",
                    "description": "AI agent tools and workflows.",
                    "created_at": "2026-05-01T00:00:00Z",
                    "updated_at": "2026-06-09T01:00:00Z",
                    "language": "Python",
                    "topics": ["ai", "agents"],
                    "stargazers_count": 100 - index,
                    "forks_count": 10,
                    "watchers_count": 20,
                    "open_issues_count": 1,
                }
                for index, name in enumerate(
                    ("example/ai-agent", "example/ai-agent-tools"),
                    start=1,
                )
            ]
            worker = create_worker(
                db_path,
                github_fetchers={
                    "github-ai-tools": lambda _url, _headers=None: {
                        "total_count": len(repositories),
                        "items": repositories,
                    }
                },
            )
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="collect_source",
                payload_reference="github-ai-tools",
                idempotency_key="github-search:auto-research",
                created_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )

            worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))

            topics = repository.list_intelligence_topics()
            runs = repository.list_research_runs()
            self.assertEqual(len(topics), 2)
            self.assertEqual(len(runs), 2)
            self.assertEqual({run.topic_id for run in runs}, {topic.topic_id for topic in topics})
            self.assertEqual({run.status for run in runs}, {"queued"})

    def test_github_repository_search_tracks_heat_metrics_growth_and_rank_changes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-ai-tools",
                name="GitHub AI Tools",
                kind="github_search",
                url="https://api.github.com/search/repositories?q=AI+tool+topic%3Aai&sort=stars&order=desc",
            )
            repositories = [
                {
                    "id": 101,
                    "full_name": "example/ai-tool",
                    "html_url": "https://github.com/example/ai-tool",
                    "description": "An AI tool.",
                    "created_at": "2026-05-01T00:00:00Z",
                    "updated_at": "2026-06-09T01:00:00Z",
                    "language": "Python",
                    "topics": ["ai", "agents"],
                    "stargazers_count": 100,
                    "forks_count": 20,
                    "watchers_count": 100,
                    "open_issues_count": 4,
                },
                {
                    "id": 102,
                    "full_name": "example/other-tool",
                    "html_url": "https://github.com/example/other-tool",
                    "description": "Another tool.",
                    "created_at": "2026-05-02T00:00:00Z",
                    "updated_at": "2026-06-09T01:00:00Z",
                    "language": "TypeScript",
                    "topics": ["ai"],
                    "stargazers_count": 90,
                    "forks_count": 10,
                    "watchers_count": 90,
                    "open_issues_count": 2,
                },
            ]
            worker = create_worker(
                db_path,
                github_fetchers={
                    "github-ai-tools": lambda _url, _headers=None: {
                        "total_count": len(repositories),
                        "items": repositories,
                    }
                },
            )
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="collect_source",
                payload_reference="github-ai-tools",
                idempotency_key="github-search:first",
                created_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )
            worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))
            repositories[0]["stargazers_count"] = 130
            repositories.reverse()
            queue.enqueue(
                job_type="collect_source",
                payload_reference="github-ai-tools",
                idempotency_key="github-search:second",
                created_at=datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc),
            )
            worker.run_once(datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc))

            signal = next(
                signal
                for signal in repository.list_candidate_signals()
                if signal.external_id == "101"
            )
            snapshots = repository.list_source_snapshots(signal.signal_id)
            developments = repository.list_signal_developments(signal.signal_id)

            self.assertEqual(len(repository.list_candidate_signals()), 2)
            self.assertEqual(
                snapshots[0].adoption_signals,
                {
                    "stars": 100,
                    "forks": 20,
                    "watchers": 100,
                    "open_issues": 4,
                    "updated_at": "2026-06-09T01:00:00Z",
                    "rank": 1,
                },
            )
            self.assertEqual(snapshots[1].adoption_signals["stars"], 130)
            self.assertEqual(snapshots[1].adoption_signals["rank"], 2)
            self.assertEqual(
                {development.rule_id for development in developments},
                {"adoption-signal-growth", "ranking-change"},
            )

    def test_json_adapter_keeps_one_signal_and_tracks_changed_and_unchanged_observations(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="json-feed",
                name="JSON Feed",
                kind="json",
                url="https://example.com/feed.json",
            )
            payload_holder = {
                "items": [
                    {
                        "id": "item-1",
                        "url": "https://example.com/items/1",
                        "title": "Structured signal",
                        "summary": "Initial summary.",
                        "published_at": "2026-06-09T01:00:00Z",
                        "categories": ["Agents"],
                        "evidence_url": "https://example.com/items/1",
                        "adoption_signals": {"stars": 42},
                    }
                ]
            }
            worker = create_worker(
                db_path,
                json_fetchers={"json-feed": lambda _url, _headers=None: payload_holder["items"]},
            )
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="collect_source",
                payload_reference="json-feed",
                idempotency_key="json-feed:first",
                created_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )
            first = worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))
            queue.enqueue(
                job_type="collect_source",
                payload_reference="json-feed",
                idempotency_key="json-feed:second",
                created_at=datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc),
            )
            second = worker.run_once(datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc))
            payload_holder["items"][0]["summary"] = "Changed summary with more detail."
            queue.enqueue(
                job_type="collect_source",
                payload_reference="json-feed",
                idempotency_key="json-feed:third",
                created_at=datetime(2026, 6, 9, 4, 0, tzinfo=timezone.utc),
            )
            third = worker.run_once(datetime(2026, 6, 9, 4, 0, tzinfo=timezone.utc))

            signals = repository.list_candidate_signals()
            snapshots = repository.list_source_snapshots(signals[0].signal_id)
            operations = repository.list_operations()
            source = repository.get_source("json-feed")

            self.assertEqual(first.status, "completed")
            self.assertEqual(second.status, "completed")
            self.assertEqual(third.status, "completed")
            self.assertEqual(len(signals), 1)
            self.assertEqual(signals[0].external_id, "item-1")
            self.assertEqual(signals[0].published_at, datetime(2026, 6, 9, 1, 0, tzinfo=timezone.utc))
            self.assertEqual(signals[0].categories, ["Agents"])
            self.assertEqual(signals[0].evidence_url, "https://example.com/items/1")
            self.assertEqual(len(snapshots), 3)
            self.assertEqual(snapshots[0].adoption_signals, {"stars": 42})
            self.assertEqual([operation.details["created"] for operation in operations], [1, 0, 0])
            self.assertEqual([operation.details["unchanged"] for operation in operations], [0, 1, 0])
            self.assertEqual([operation.details["changed"] for operation in operations], [0, 0, 1])
            self.assertEqual(source.collection_count, 3)
            self.assertEqual(source.failure_count, 0)

    def test_github_adapter_normalizes_release_payload_and_source_stats(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-releases",
                name="GitHub Releases",
                kind="github",
                url="https://api.github.com/repos/openai/openai-cookbook/releases?per_page=3",
            )
            client = TestClient(create_app(db_path))
            worker = create_worker(
                db_path,
                github_fetchers={
                    "github-releases": lambda _url, _headers=None: [
                        {
                            "tag_name": "v1.0.0",
                            "name": "OpenAI Cookbook v1.0.0",
                            "html_url": "https://github.com/openai/openai-cookbook/releases/tag/v1.0.0",
                            "body": "Production cookbook updates.",
                            "published_at": "2026-06-09T01:00:00Z",
                        }
                    ]
                },
            )

            collect_response = client.post("/api/v1/sources/github-releases/collect")
            worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))
            signals_response = client.get("/api/v1/candidate-signals")
            sources_response = client.get("/api/v1/sources")

            self.assertEqual(collect_response.status_code, 202)
            self.assertEqual(signals_response.json()["data"][0]["external_id"], "v1.0.0")
            self.assertEqual(
                signals_response.json()["data"][0]["canonical_url"],
                "https://github.com/openai/openai-cookbook/releases/tag/v1.0.0",
            )
            snapshot = repository.list_source_snapshots(repository.list_candidate_signals()[0].signal_id)[0]
            self.assertEqual(snapshot.adoption_signals, {})
            source = sources_response.json()["data"][0]
            self.assertEqual(source["collection_count"], 1)
            self.assertEqual(source["failure_count"], 0)
            self.assertIsNone(source["last_error"])

    def test_structured_adapter_failure_redacts_secret_and_writes_no_partial_domain_records(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-private",
                name="GitHub Private Releases",
                kind="github",
                url="https://api.github.com/repos/example/private/releases?per_page=3",
                secret_reference="env:GITHUB_TOKEN",
            )
            os.environ["GITHUB_TOKEN"] = "very-secret-token"
            client = TestClient(create_app(db_path))
            worker = create_worker(
                db_path,
                github_fetchers={
                    "github-private": lambda _url, _headers=None: (_ for _ in ()).throw(
                        RuntimeError("403 denied for token very-secret-token")
                    )
                },
            )

            collect_response = client.post("/api/v1/sources/github-private/collect")
            job = worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))
            jobs_response = client.get("/api/v1/jobs")
            sources_response = client.get("/api/v1/sources")
            signals_response = client.get("/api/v1/candidate-signals")

            self.assertEqual(collect_response.status_code, 202)
            self.assertEqual(job.status, "queued")
            self.assertNotIn("very-secret-token", job.last_error)
            self.assertIn("[redacted]", job.last_error)
            self.assertEqual(signals_response.json()["data"], [])
            source = sources_response.json()["data"][0]
            self.assertEqual(source["collection_count"], 0)
            self.assertEqual(source["failure_count"], 1)
            self.assertNotIn("secret_reference", source)
            self.assertNotIn("very-secret-token", source["last_error"])
            self.assertIn("[redacted]", source["last_error"])
            self.assertNotIn("very-secret-token", str(jobs_response.json()))

            os.environ.pop("GITHUB_TOKEN", None)

    def test_unsupported_json_payload_fails_without_partial_writes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="json-bad-shape",
                name="JSON Bad Shape",
                kind="json",
                url="https://example.com/bad.json",
            )
            worker = create_worker(
                db_path,
                json_fetchers={"json-bad-shape": lambda _url, _headers=None: {"unexpected": "shape"}},
            )
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="collect_source",
                payload_reference="json-bad-shape",
                idempotency_key="json-bad-shape:first",
                created_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )

            job = worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))
            source = repository.get_source("json-bad-shape")
            operations = repository.list_operations()

            self.assertEqual(job.status, "queued")
            self.assertIn("Unsupported JSON payload shape", job.last_error)
            self.assertEqual(repository.list_candidate_signals(), [])
            self.assertEqual(source.collection_count, 0)
            self.assertEqual(source.failure_count, 1)
            self.assertEqual(operations[0].status, "failed")

    def test_json_adapter_creates_adoption_growth_development_only_after_thresholds(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="json-adoption",
                name="JSON Adoption",
                kind="json",
                url="https://example.com/adoption.json",
            )
            repository.set_setting("adoption_signal_metric_keys", ["stars"])
            repository.set_setting("adoption_signal_min_absolute_growth", 20)
            repository.set_setting("adoption_signal_min_relative_growth", 0.2)
            payload_holder = {
                "items": [
                    {
                        "id": "item-1",
                        "url": "https://example.com/items/1",
                        "title": "Structured signal",
                        "summary": "Stable summary.",
                        "published_at": "2026-06-09T01:00:00Z",
                        "categories": ["Agents"],
                        "evidence_url": "https://example.com/items/1",
                        "adoption_signals": {"stars": 100},
                    }
                ]
            }
            worker = create_worker(
                db_path,
                json_fetchers={"json-adoption": lambda _url, _headers=None: payload_holder["items"]},
            )
            queue = JobQueue(db_path)
            for index, stars in enumerate([100, 110, 130, 160], start=1):
                payload_holder["items"][0]["adoption_signals"] = {"stars": stars}
                queue.enqueue(
                    job_type="collect_source",
                    payload_reference="json-adoption",
                    idempotency_key=f"json-adoption:{index}",
                    created_at=datetime(2026, 6, 9, index + 1, 0, tzinfo=timezone.utc),
                )
                worker.run_once(datetime(2026, 6, 9, index + 1, 0, tzinfo=timezone.utc))

            signal = repository.list_candidate_signals()[0]
            developments = repository.list_signal_developments(signal.signal_id)

            self.assertEqual(len(developments), 1)
            self.assertEqual(developments[0].rule_id, "adoption-signal-growth")
            self.assertEqual(developments[0].metadata["previous_value"], 130)
            self.assertEqual(developments[0].metadata["current_value"], 160)


if __name__ == "__main__":
    unittest.main()
