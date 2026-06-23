import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from hotspot_v2.developments import (
    detect_adoption_signal_growth_development,
    detect_cross_source_corroboration_developments,
    detect_material_content_development,
    evaluate_briefing_eligibility,
)
from hotspot_v2.persistence import V2Repository


class DevelopmentEligibilityTests(unittest.TestCase):
    def test_new_publication_inside_window_is_eligible_but_stale_discovery_is_not(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source("github-changelog", "GitHub Changelog", "rss", "https://example.com/feed")
            now = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            recent = repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="recent",
                canonical_url="https://example.com/recent",
                title="Recent official update",
                excerpt="Recent.",
                published_at=now - timedelta(hours=2),
                observed_at=now,
            )
            stale = repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="stale",
                canonical_url="https://example.com/stale",
                title="Stale official update",
                excerpt="Stale.",
                published_at=now - timedelta(days=30),
                observed_at=now,
            )

            recent_decision = evaluate_briefing_eligibility(repository, recent.candidate_signal.signal_id, now=now, window_hours=48)
            stale_decision = evaluate_briefing_eligibility(repository, stale.candidate_signal.signal_id, now=now, window_hours=48)

            self.assertTrue(recent_decision.eligible)
            self.assertEqual(recent_decision.time_basis, "source_publication")
            self.assertFalse(stale_decision.eligible)

    def test_material_change_reenters_window_but_whitespace_change_does_not(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source("github-changelog", "GitHub Changelog", "rss", "https://example.com/feed")
            now = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            old = now - timedelta(days=30)
            observation = repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="old",
                canonical_url="https://example.com/old",
                title="Old official update",
                excerpt="Agent workflow update.",
                published_at=old,
                observed_at=old,
            )
            repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="old",
                canonical_url="https://example.com/old",
                title="Old official update",
                excerpt="Agent workflow update.",
                published_at=old,
                observed_at=old + timedelta(minutes=1),
            )

            recrawl_development = detect_material_content_development(
                repository,
                observation.candidate_signal.signal_id,
                min_changed_characters=10,
            )
            repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="old",
                canonical_url="https://example.com/old",
                title="Old official update",
                excerpt="Agent workflow update now includes tool execution and handoffs.",
                published_at=old,
                observed_at=now,
            )

            development = detect_material_content_development(
                repository,
                observation.candidate_signal.signal_id,
                min_changed_characters=10,
            )
            decision = evaluate_briefing_eligibility(
                repository,
                observation.candidate_signal.signal_id,
                now=now,
                window_hours=48,
            )
            repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="old",
                canonical_url="https://example.com/old",
                title="Old official update",
                excerpt="  Agent workflow update now includes tool execution and handoffs.  ",
                published_at=old,
                observed_at=now + timedelta(minutes=1),
            )
            whitespace_development = detect_material_content_development(
                repository,
                observation.candidate_signal.signal_id,
                min_changed_characters=10,
            )
            repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="old",
                canonical_url="https://example.com/old",
                title="Old official update",
                excerpt="Agent workflow update now includes tool execution and handoffs.",
                published_at=old,
                observed_at=now + timedelta(minutes=2),
                categories=["ignored-change"],
                evidence_url="https://example.com/ignored",
            )
            ignored_field_development = detect_material_content_development(
                repository,
                observation.candidate_signal.signal_id,
                min_changed_characters=10,
            )

            self.assertEqual(development.rule_id, "material-content-change")
            self.assertIn("10", development.reason)
            self.assertTrue(decision.eligible)
            self.assertEqual(decision.time_basis, "signal_development")
            self.assertIsNone(recrawl_development)
            self.assertIsNone(whitespace_development)
            self.assertIsNone(ignored_field_development)

    def test_missing_source_time_uses_first_observation_with_lower_confidence(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source("github-changelog", "GitHub Changelog", "rss", "https://example.com/feed")
            now = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            observation = repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="missing-time",
                canonical_url="https://example.com/missing-time",
                title="Update without source time",
                excerpt="No source time.",
                published_at=None,
                observed_at=now,
            )

            decision = evaluate_briefing_eligibility(
                repository,
                observation.candidate_signal.signal_id,
                now=now,
                window_hours=48,
            )

            self.assertTrue(decision.eligible)
            self.assertEqual(decision.time_basis, "first_observation")
            self.assertIn("lower", decision.confidence_reason)

    def test_github_search_recent_update_uses_repository_update_time(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                "github-ai-tools-today",
                "GitHub AI Tools Today",
                "github_search",
                "https://api.github.com/search/repositories?q=AI+tool&sort=updated&order=desc&per_page=10&recent_days=1&time_field=pushed",
            )
            now = datetime(2026, 6, 17, 12, 0, tzinfo=timezone.utc)
            observation = repository.observe_candidate_signal(
                source_id="github-ai-tools-today",
                external_id="repo-1",
                canonical_url="https://github.com/example/repo-1",
                title="example/repo-1",
                excerpt="AI tool repository.",
                published_at=datetime(2025, 1, 1, 12, 0, tzinfo=timezone.utc),
                observed_at=now,
                adoption_signals={"updated_at": "2026-06-17T09:00:00Z"},
            )

            decision = evaluate_briefing_eligibility(
                repository,
                observation.candidate_signal.signal_id,
                now=now,
                window_hours=48,
            )

            self.assertTrue(decision.eligible)
            self.assertEqual(decision.time_basis, "repository_update")

    def test_confirmed_independent_source_creates_one_new_corroboration_development(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source("source-a", "Source A", "json", "https://example.com/a.json")
            repository.create_source("source-b", "Source B", "json", "https://example.com/b.json")
            repository.create_source("source-c", "Source C", "json", "https://example.com/c.json")
            now = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            signal_a = repository.observe_candidate_signal(
                source_id="source-a",
                external_id="a-1",
                canonical_url="https://example.com/a-1",
                title="Confirmed workflow launch",
                excerpt="First source confirms the workflow launch.",
                published_at=now,
                observed_at=now,
            ).candidate_signal
            signal_b = repository.observe_candidate_signal(
                source_id="source-b",
                external_id="b-1",
                canonical_url="https://example.com/b-1",
                title="Independent corroboration",
                excerpt="Second source independently confirms the workflow launch.",
                published_at=now,
                observed_at=now,
            ).candidate_signal
            signal_c = repository.observe_candidate_signal(
                source_id="source-a",
                external_id="a-2",
                canonical_url="https://example.com/a-2",
                title="Same-source follow-up",
                excerpt="Same source publishes another mention.",
                published_at=now,
                observed_at=now,
            ).candidate_signal
            topic = repository.create_intelligence_topic("Workflow Launch")
            repository.propose_topic_relationship(
                topic_id=topic.topic_id,
                signal_id=signal_a.signal_id,
                method="confirmed_research",
                reason="Primary source confirmation.",
                score=0.95,
                threshold=0.45,
                review_status="confirmed",
            )
            independent = repository.propose_topic_relationship(
                topic_id=topic.topic_id,
                signal_id=signal_b.signal_id,
                method="confirmed_research",
                reason="Independent source confirmation.",
                score=0.91,
                threshold=0.45,
                review_status="confirmed",
            )
            same_source = repository.propose_topic_relationship(
                topic_id=topic.topic_id,
                signal_id=signal_c.signal_id,
                method="confirmed_research",
                reason="Same source mention.",
                score=0.8,
                threshold=0.45,
                review_status="confirmed",
            )

            corroboration = detect_cross_source_corroboration_developments(
                repository,
                [independent.relationship_id],
                minimum_independent_sources=2,
            )
            repeated = detect_cross_source_corroboration_developments(
                repository,
                [independent.relationship_id],
                minimum_independent_sources=2,
            )
            same_source_result = detect_cross_source_corroboration_developments(
                repository,
                [same_source.relationship_id],
                minimum_independent_sources=2,
            )

            self.assertEqual(len(corroboration), 1)
            self.assertEqual(corroboration[0].rule_id, "new-corroboration")
            self.assertEqual(corroboration[0].signal_id, signal_b.signal_id)
            self.assertEqual(
                corroboration[0].metadata["thresholds"]["minimum_independent_sources"],
                2,
            )
            self.assertEqual(
                corroboration[0].metadata["compared_signal_ids"],
                [signal_a.signal_id, signal_b.signal_id],
            )
            self.assertEqual(repeated, [])
            self.assertEqual(same_source_result, [])

    def test_adoption_signal_growth_requires_both_relative_and_absolute_thresholds(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source("source-a", "Source A", "json", "https://example.com/a.json")
            now = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            signal = repository.observe_candidate_signal(
                source_id="source-a",
                external_id="a-1",
                canonical_url="https://example.com/a-1",
                title="Growing adoption",
                excerpt="Usage is growing.",
                published_at=now,
                observed_at=now,
                adoption_signals={"stars": 100},
            ).candidate_signal
            repository.observe_candidate_signal(
                source_id="source-a",
                external_id="a-1",
                canonical_url="https://example.com/a-1",
                title="Growing adoption",
                excerpt="Usage is growing.",
                published_at=now,
                observed_at=now + timedelta(minutes=1),
                adoption_signals={"stars": 110},
            )
            first_small = detect_adoption_signal_growth_development(
                repository,
                signal.signal_id,
                metric_key="stars",
                min_absolute_growth=20,
                min_relative_growth=0.2,
            )
            repository.observe_candidate_signal(
                source_id="source-a",
                external_id="a-1",
                canonical_url="https://example.com/a-1",
                title="Growing adoption",
                excerpt="Usage is growing.",
                published_at=now,
                observed_at=now + timedelta(minutes=2),
                adoption_signals={"stars": 130},
            )
            second_small = detect_adoption_signal_growth_development(
                repository,
                signal.signal_id,
                metric_key="stars",
                min_absolute_growth=20,
                min_relative_growth=0.2,
            )
            repository.observe_candidate_signal(
                source_id="source-a",
                external_id="a-1",
                canonical_url="https://example.com/a-1",
                title="Growing adoption",
                excerpt="Usage is growing.",
                published_at=now,
                observed_at=now + timedelta(minutes=3),
                adoption_signals={"stars": 160},
            )
            development = detect_adoption_signal_growth_development(
                repository,
                signal.signal_id,
                metric_key="stars",
                min_absolute_growth=20,
                min_relative_growth=0.2,
            )
            repeated = detect_adoption_signal_growth_development(
                repository,
                signal.signal_id,
                metric_key="stars",
                min_absolute_growth=20,
                min_relative_growth=0.2,
            )

            self.assertIsNone(first_small)
            self.assertIsNone(second_small)
            self.assertEqual(development.rule_id, "adoption-signal-growth")
            self.assertIn("relative", development.reason)
            self.assertEqual(development.metadata["metric_key"], "stars")
            self.assertEqual(development.metadata["previous_value"], 130)
            self.assertEqual(development.metadata["current_value"], 160)
            self.assertEqual(
                development.metadata["thresholds"],
                {
                    "minimum_absolute_growth": 20,
                    "minimum_relative_growth": 0.2,
                },
            )
            self.assertIsNone(repeated)


if __name__ == "__main__":
    unittest.main()
