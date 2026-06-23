import tempfile
import unittest
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from hotspot_v2.persistence import V2Repository


class PersistenceTests(unittest.TestCase):
    def test_repeated_observations_keep_one_candidate_signal_and_append_snapshots(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )
            published_at = datetime(2026, 6, 9, 1, 0, tzinfo=timezone.utc)

            first = repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="entry-1",
                canonical_url="https://github.blog/changelog/entry-1/",
                title="Copilot adds agent capability",
                excerpt="Initial observation.",
                published_at=published_at,
                observed_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )
            second = repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="entry-1",
                canonical_url="https://github.blog/changelog/entry-1/",
                title="Copilot adds agent capability",
                excerpt="Updated observation.",
                published_at=published_at,
                observed_at=datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc),
            )

            self.assertEqual(first.candidate_signal.signal_id, second.candidate_signal.signal_id)
            snapshots = repository.list_source_snapshots(first.candidate_signal.signal_id)
            self.assertEqual([snapshot.excerpt for snapshot in snapshots], [
                "Initial observation.",
                "Updated observation.",
            ])

    def test_observation_rejects_naive_time_values(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )

            with self.assertRaisesRegex(ValueError, "UTC"):
                repository.observe_candidate_signal(
                    source_id="github-changelog",
                    external_id="entry-1",
                    canonical_url="https://github.blog/changelog/entry-1/",
                    title="Copilot adds agent capability",
                    excerpt="Initial observation.",
                    published_at=datetime(2026, 6, 9, 1, 0),
                    observed_at=datetime(2026, 6, 9, 2, 0),
                )

    def test_prior_v2_schema_is_upgraded_without_losing_source_configuration(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            connection = sqlite3.connect(db_path)
            connection.execute(
                """
                CREATE TABLE v2_sources (
                    source_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    url TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                INSERT INTO v2_sources (source_id, name, kind, url)
                VALUES ('github-changelog', 'GitHub Changelog', 'rss', 'https://github.blog/changelog/feed/')
                """
            )
            connection.commit()
            connection.close()

            repository = V2Repository(db_path)

            source = repository.get_source("github-changelog")
            self.assertEqual(source.name, "GitHub Changelog")
            self.assertTrue(source.enabled)

    def test_first_slice_domain_records_round_trip_as_domain_models(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                source_id="github-changelog",
                name="GitHub Changelog",
                kind="rss",
                url="https://github.blog/changelog/feed/",
            )
            observation = repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="entry-1",
                canonical_url="https://github.blog/changelog/entry-1/",
                title="Copilot adds agent capability",
                excerpt="Initial observation.",
                published_at=datetime(2026, 6, 9, 1, 0, tzinfo=timezone.utc),
                observed_at=datetime(2026, 6, 9, 2, 0, tzinfo=timezone.utc),
            )
            development = repository.create_signal_development(
                signal_id=observation.candidate_signal.signal_id,
                rule_id="official-publication",
                reason="New official publication.",
                occurred_at=datetime(2026, 6, 9, 1, 0, tzinfo=timezone.utc),
            )
            topic = repository.create_intelligence_topic("GitHub Copilot Agents")
            relationship = repository.propose_topic_relationship(
                topic_id=topic.topic_id,
                signal_id=observation.candidate_signal.signal_id,
                method="title_similarity",
                reason="Shared Copilot agent entity.",
                score=0.91,
                threshold=0.8,
            )
            research = repository.create_research_run(
                topic_id=topic.topic_id,
                status="completed",
                started_at=datetime(2026, 6, 9, 2, 10, tzinfo=timezone.utc),
            )
            conclusion = repository.create_research_conclusion(
                research_run_id=research.research_run_id,
                title="GitHub expands Copilot agent workflows",
                summary="The update expands agent workflow capabilities.",
                evidence_snapshot_ids=[observation.source_snapshot.snapshot_id],
            )
            brief = repository.create_daily_brief(
                briefing_date="2026-06-09",
                created_at=datetime(2026, 6, 9, 3, 0, tzinfo=timezone.utc),
            )
            brief_item = repository.add_daily_brief_item(
                brief_id=brief.brief_id,
                topic_id=topic.topic_id,
                conclusion_id=conclusion.conclusion_id,
                section="top_intelligence",
                rank_order=1,
            )
            operation = repository.record_operation(
                operation_type="research",
                status="completed",
                occurred_at=datetime(2026, 6, 9, 2, 20, tzinfo=timezone.utc),
                details={"topic_id": topic.topic_id},
            )
            llm_call = repository.record_llm_call(
                provider="fixture",
                model_id="fixture-research",
                prompt_version="v1",
                occurred_at=datetime(2026, 6, 9, 2, 15, tzinfo=timezone.utc),
            )
            embedding = repository.save_embedding(
                owner_type="candidate_signal",
                owner_id=observation.candidate_signal.signal_id,
                model_name="fixture-embedding",
                model_version="v1",
                input_hash="abc",
                vector=[0.1, 0.2],
            )
            repository.set_setting("briefing_window_hours", 48)

            self.assertEqual(development.rule_id, "official-publication")
            self.assertEqual(relationship.review_status, "proposed")
            self.assertEqual(research.status, "completed")
            self.assertEqual(conclusion.evidence_snapshot_ids, [observation.source_snapshot.snapshot_id])
            self.assertEqual(brief_item.section, "top_intelligence")
            self.assertEqual(operation.details["topic_id"], topic.topic_id)
            self.assertEqual(llm_call.provider, "fixture")
            self.assertEqual(embedding.vector, [0.1, 0.2])
            self.assertEqual(repository.get_setting("briefing_window_hours"), 48)


if __name__ == "__main__":
    unittest.main()
