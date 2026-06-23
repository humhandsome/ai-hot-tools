import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from hotspot_v2.persistence import V2Repository
from hotspot_v2.topics import STANDALONE_METHOD, propose_intelligence_topics


class TopicProposalTests(unittest.TestCase):
    def test_every_signal_creates_a_separate_topic_for_all_source_kinds(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                "github-changelog",
                "GitHub Changelog",
                "rss",
                "https://example.com/feed",
            )
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            for index, title in enumerate(
                (
                    "GitHub Copilot coding agent arrives in VS Code",
                    "VS Code adds GitHub Copilot coding agent edit loop",
                    "Claude API expands context window",
                ),
                start=1,
            ):
                repository.observe_candidate_signal(
                    source_id="github-changelog",
                    external_id=f"signal-{index}",
                    canonical_url=f"https://example.com/signal-{index}",
                    title=title,
                    excerpt=title,
                    published_at=observed_at,
                    observed_at=observed_at,
                )

            propose_intelligence_topics(repository)

            topics = repository.list_intelligence_topics()
            relationships = repository.list_topic_relationships()
            self.assertEqual(len(topics), 3)
            self.assertEqual(len(relationships), 3)
            self.assertEqual(
                {relationship.topic_id for relationship in relationships},
                {topic.topic_id for topic in topics},
            )
            self.assertEqual(
                {relationship.method for relationship in relationships},
                {STANDALONE_METHOD},
            )
            self.assertEqual(
                {relationship.review_status for relationship in relationships},
                {"seeded"},
            )

    def test_legacy_cluster_is_split_without_deleting_original_topic(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                "github-changelog",
                "GitHub Changelog",
                "rss",
                "https://example.com/feed",
            )
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            signals = [
                repository.observe_candidate_signal(
                    source_id="github-changelog",
                    external_id=f"signal-{index}",
                    canonical_url=f"https://example.com/signal-{index}",
                    title=title,
                    excerpt=title,
                    published_at=observed_at,
                    observed_at=observed_at,
                ).candidate_signal
                for index, title in enumerate(("First signal", "Second signal"), start=1)
            ]
            legacy_topic = repository.create_intelligence_topic("Legacy cluster")
            for signal in signals:
                repository.propose_topic_relationship(
                    topic_id=legacy_topic.topic_id,
                    signal_id=signal.signal_id,
                    method="deterministic_embedding",
                    reason="Legacy clustered relationship.",
                    score=0.8,
                    threshold=0.45,
                    review_status="proposed",
                )

            propose_intelligence_topics(repository)

            topics = repository.list_intelligence_topics()
            relationships = repository.list_topic_relationships()
            self.assertEqual(len(topics), 2)
            self.assertIn(legacy_topic.topic_id, {topic.topic_id for topic in topics})
            self.assertEqual(len({relationship.topic_id for relationship in relationships}), 2)
            self.assertEqual(
                {relationship.method for relationship in relationships},
                {STANDALONE_METHOD},
            )

    def test_standalone_topic_creation_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                "github-ai-tools",
                "GitHub AI Tools",
                "github_search",
                "https://api.github.com/search/repositories?q=ai",
            )
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            repository.observe_candidate_signal(
                source_id="github-ai-tools",
                external_id="1",
                canonical_url="https://github.com/example/ai-tool",
                title="example/ai-tool",
                excerpt="AI tool.",
                published_at=observed_at,
                observed_at=observed_at,
            )

            first = propose_intelligence_topics(repository)
            second = propose_intelligence_topics(repository)

            self.assertEqual(len(first), 1)
            self.assertEqual(second, [])
            self.assertEqual(len(repository.list_intelligence_topics()), 1)
            self.assertEqual(len(repository.list_topic_relationships()), 1)


if __name__ == "__main__":
    unittest.main()
