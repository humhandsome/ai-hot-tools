import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from hotspot_v2.collection import collect_rss_source
from hotspot_v2.persistence import V2Repository
from hotspot_v2.web import create_app
from hotspot_v2.worker import create_worker


RSS_FIXTURE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>GitHub Changelog</title>
    <item>
      <guid>entry-1</guid>
      <title>Copilot adds agent capability</title>
      <link>https://github.blog/changelog/entry-1/</link>
      <description>Agent workflow update.</description>
      <pubDate>Tue, 09 Jun 2026 01:00:00 GMT</pubDate>
      <category>Copilot</category>
    </item>
  </channel>
</rss>
"""

RSS_TOPIC_FIXTURE = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>GitHub Changelog</title>
    <item>
      <guid>entry-1</guid>
      <title>GitHub Copilot coding agent arrives in VS Code</title>
      <link>https://github.blog/changelog/entry-1/</link>
      <description>Copilot coding agent support arrives in VS Code.</description>
      <pubDate>Tue, 09 Jun 2026 01:00:00 GMT</pubDate>
      <category>Copilot</category>
    </item>
    <item>
      <guid>entry-2</guid>
      <title>VS Code adds GitHub Copilot coding agent edit loop</title>
      <link>https://github.blog/changelog/entry-2/</link>
      <description>The GitHub Copilot coding agent now supports an edit loop in VS Code.</description>
      <pubDate>Tue, 09 Jun 2026 01:30:00 GMT</pubDate>
      <category>Copilot</category>
    </item>
    <item>
      <guid>entry-3</guid>
      <title>Claude API expands context window</title>
      <link>https://github.blog/changelog/entry-3/</link>
      <description>Anthropic expands Claude API context window limits.</description>
      <pubDate>Tue, 09 Jun 2026 02:00:00 GMT</pubDate>
      <category>API</category>
    </item>
  </channel>
</rss>
"""


class RssCollectionTests(unittest.TestCase):
    def test_fixture_collection_normalizes_and_classifies_observations(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )

            first = collect_rss_source(
                repository,
                "github-changelog",
                fetch_text=lambda _url: RSS_FIXTURE,
                observed_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )
            second = collect_rss_source(
                repository,
                "github-changelog",
                fetch_text=lambda _url: RSS_FIXTURE,
                observed_at=datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc),
            )

            signals = repository.list_candidate_signals()
            snapshots = repository.list_source_snapshots(signals[0].signal_id)
            self.assertEqual(first.counts, {"discovered": 1, "created": 1, "changed": 0, "unchanged": 0})
            self.assertEqual(second.counts, {"discovered": 1, "created": 0, "changed": 0, "unchanged": 1})
            self.assertEqual(len(signals), 1)
            self.assertEqual(len(snapshots), 2)
            self.assertEqual(signals[0].published_at, datetime(2026, 6, 9, 1, 0, tzinfo=timezone.utc))
            self.assertEqual(signals[0].categories, ["Copilot"])
            self.assertEqual(signals[0].evidence_url, "https://github.blog/changelog/entry-1/")

    def test_source_api_enqueues_collection_and_worker_exposes_results(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            client = TestClient(create_app(db_path))

            create_response = client.post(
                "/api/v1/sources",
                json={
                    "source_id": "github-changelog",
                    "name": "GitHub Changelog",
                    "kind": "rss",
                    "url": "https://github.blog/changelog/feed/",
                },
            )
            collect_response = client.post("/api/v1/sources/github-changelog/collect")
            worker = create_worker(
                db_path,
                rss_fetchers={"github-changelog": lambda _url: RSS_FIXTURE},
            )
            worker.run_once(datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc))
            signals_response = client.get("/api/v1/candidate-signals")
            operations_response = client.get("/api/v1/operations")

            self.assertEqual(create_response.status_code, 201)
            self.assertEqual(collect_response.status_code, 202)
            self.assertEqual(signals_response.json()["data"][0]["external_id"], "entry-1")
            self.assertEqual(operations_response.json()["data"][0]["details"]["created"], 1)

    def test_source_api_edits_and_disables_collection(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            client = TestClient(create_app(Path(temp_dir) / "hotspot-v2.db"))
            client.post(
                "/api/v1/sources",
                json={
                    "source_id": "github-changelog",
                    "name": "GitHub Changelog",
                    "kind": "rss",
                    "url": "https://github.blog/changelog/feed/",
                },
            )

            update_response = client.patch(
                "/api/v1/sources/github-changelog",
                json={"name": "GitHub Product Changelog", "enabled": False},
            )
            collect_response = client.post("/api/v1/sources/github-changelog/collect")

            self.assertEqual(update_response.status_code, 200)
            self.assertEqual(update_response.json()["data"]["name"], "GitHub Product Changelog")
            self.assertFalse(update_response.json()["data"]["enabled"])
            self.assertEqual(collect_response.status_code, 409)

    def test_source_api_deletes_disabled_source_without_collected_signals(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )
            repository.update_source("github-changelog", enabled=False)
            repository.set_setting(
                "collection_schedules",
                [{"source_id": "github-changelog", "enabled": True, "run_at": "09:30"}],
            )
            repository.set_setting(
                "deep_dive_sources",
                {"1": [{"source_id": "github-changelog", "query": "docs"}]},
            )
            client = TestClient(create_app(db_path))

            delete_response = client.delete("/api/v1/sources/github-changelog")
            sources_response = client.get("/api/v1/sources")
            settings_response = client.get("/api/v1/settings")

            self.assertEqual(delete_response.status_code, 200)
            self.assertEqual(sources_response.json()["data"], [])
            self.assertEqual(
                settings_response.json()["data"]["collection_schedules"],
                [],
            )

    def test_source_api_rejects_delete_when_source_is_enabled_or_has_signals(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )
            client = TestClient(create_app(db_path))

            enabled_delete = client.delete("/api/v1/sources/github-changelog")
            repository.update_source("github-changelog", enabled=False)
            collect_rss_source(
                repository,
                "github-changelog",
                fetch_text=lambda _url: RSS_FIXTURE,
                observed_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )
            collected_delete = client.delete("/api/v1/sources/github-changelog")

            self.assertEqual(enabled_delete.status_code, 409)
            self.assertEqual(collected_delete.status_code, 409)

    def test_source_api_force_deletes_collected_source_without_affecting_other_sources(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            for source_id in ("delete-me", "keep-me"):
                repository.create_source(
                    source_id=source_id,
                    name=source_id,
                    kind="rss",
                    url=f"https://example.com/{source_id}.xml",
                )
                collect_rss_source(
                    repository,
                    source_id,
                    fetch_text=lambda _url: RSS_FIXTURE,
                    observed_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
                )
            repository.update_source("delete-me", enabled=False)
            client = TestClient(create_app(db_path))

            delete_response = client.delete("/api/v1/sources/delete-me?force=true")

            self.assertEqual(delete_response.status_code, 200)
            self.assertTrue(delete_response.json()["data"]["forced"])
            self.assertEqual(delete_response.json()["data"]["deleted_counts"]["signals"], 1)
            self.assertEqual(
                [source.source_id for source in repository.list_sources()],
                ["keep-me"],
            )
            self.assertEqual(
                [signal.source_id for signal in repository.list_candidate_signals()],
                ["keep-me"],
            )

    def test_source_api_rejects_force_delete_when_source_is_enabled(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )
            client = TestClient(create_app(db_path))

            response = client.delete("/api/v1/sources/github-changelog?force=true")

            self.assertEqual(response.status_code, 409)
            self.assertIsNotNone(repository.get_source("github-changelog"))

    def test_changed_rss_content_is_classified_without_duplicating_signal(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )
            collect_rss_source(
                repository,
                "github-changelog",
                fetch_text=lambda _url: RSS_FIXTURE,
                observed_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )

            result = collect_rss_source(
                repository,
                "github-changelog",
                fetch_text=lambda _url: RSS_FIXTURE.replace(
                    "Agent workflow update.", "Agent workflow update with tools."
                ),
                observed_at=datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc),
            )

            self.assertEqual(result.counts["changed"], 1)
            self.assertEqual(len(repository.list_candidate_signals()), 1)
            developments = repository.list_signal_developments(
                repository.list_candidate_signals()[0].signal_id
            )
            self.assertEqual(developments[0].rule_id, "material-content-change")

    def test_collection_creates_a_separate_topic_for_every_signal(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )

            collect_rss_source(
                repository,
                "github-changelog",
                fetch_text=lambda _url: RSS_TOPIC_FIXTURE,
                observed_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )

            topics = repository.list_intelligence_topics()
            relationships = repository.list_topic_relationships()
            self.assertEqual(len(topics), 3)
            self.assertEqual(len(relationships), 3)
            self.assertEqual(
                {relationship.method for relationship in relationships},
                {"standalone_signal"},
            )
            self.assertEqual(
                {relationship.review_status for relationship in relationships},
                {"seeded"},
            )


if __name__ == "__main__":
    unittest.main()
