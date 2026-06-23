import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from hotspot_v2.briefs import generate_daily_brief
from hotspot_v2.persistence import V2Repository
from hotspot_v2.web import create_app
from hotspot_v2.worker import create_worker


class DailyBriefWorkflowTests(unittest.TestCase):
    def test_brief_generation_skips_topics_without_research_runs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source(
                "github-ai-tools",
                "GitHub AI Tools",
                "github_search",
                "https://api.github.com/search/repositories?q=AI+tool",
            )
            observed_at = datetime(2026, 6, 14, 4, 0, tzinfo=timezone.utc)
            observation = repository.observe_candidate_signal(
                source_id="github-ai-tools",
                external_id="101",
                canonical_url="https://github.com/example/ai-tool",
                title="example/ai-tool",
                excerpt="An AI tool.",
                published_at=observed_at,
                observed_at=observed_at,
                adoption_signals={"stars": 100, "forks": 20, "rank": 1},
            )
            topic = repository.create_intelligence_topic("example/ai-tool")
            repository.create_intelligence_topic("orphan-topic-without-signals")
            repository.propose_topic_relationship(
                topic_id=topic.topic_id,
                signal_id=observation.candidate_signal.signal_id,
                method="seed_signal",
                reason="Seeded from GitHub repository search.",
                score=1.0,
                threshold=0.45,
                review_status="seeded",
            )

            brief = generate_daily_brief(
                repository,
                briefing_date="2026-06-14",
                now=observed_at,
            )

            self.assertEqual(brief.briefing_date, "2026-06-14")
            brief_items = repository.list_daily_brief_items(brief.brief_id)
            self.assertEqual(len(brief_items), 1)
            self.assertEqual(brief_items[0].title, "example/ai-tool")
            self.assertEqual(brief_items[0].evidence_snapshot_ids, [1])
            self.assertEqual(brief.coverage_note["research_coverage"]["completed"], 0)

    def ensure_source(self, repository: V2Repository, source_id: str) -> None:
        repository.create_source(
            source_id,
            source_id.replace("-", " ").title(),
            "rss",
            f"https://example.com/{source_id}/feed",
        )

    def create_completed_topic(
        self,
        repository: V2Repository,
        *,
        observed_at: datetime,
        topic_title: str,
        source_id: str,
        category: str,
        signal_prefix: str,
        confirmed_count: int,
        evidence_count: int,
        suggested_action: bool,
    ):
        self.ensure_source(repository, source_id)
        topic = repository.create_intelligence_topic(topic_title)
        evidence_snapshot_ids: list[int] = []
        for index in range(evidence_count):
            observation = repository.observe_candidate_signal(
                source_id=source_id,
                external_id=f"{signal_prefix}-{index + 1}",
                canonical_url=f"https://example.com/{signal_prefix}-{index + 1}",
                title=f"{topic_title} signal {index + 1}",
                excerpt=f"{topic_title} supporting fact {index + 1}.",
                published_at=observed_at,
                observed_at=observed_at,
                categories=[category],
            )
            evidence_snapshot_ids.append(observation.source_snapshot.snapshot_id)
            review_status = "confirmed" if index < confirmed_count else "seeded"
            repository.propose_topic_relationship(
                topic_id=topic.topic_id,
                signal_id=observation.candidate_signal.signal_id,
                method="confirmed_research" if review_status == "confirmed" else "seed_signal",
                reason=f"{topic_title} relationship {index + 1}.",
                score=0.93 if review_status == "confirmed" else 1.0,
                threshold=0.45 if review_status == "confirmed" else 1.0,
                review_status=review_status,
            )
        run = repository.create_research_run(
            topic_id=topic.topic_id,
            status="completed",
            started_at=observed_at,
            provider="fixture",
            model_id="fixture-research",
            prompt_version="v1",
            priority_score=0.91,
            priority_threshold=0.6,
            priority_decision="needs_review_candidate",
            priority_inputs={
                "signal_count": evidence_count,
                "confirmable_relationship_count": confirmed_count,
            },
            retry_limit=2,
            llm_attempts=1,
            deterministic_facts=[
                {
                    "statement": f"{topic_title} fact {index + 1}.",
                    "evidence_snapshot_ids": [snapshot_id],
                }
                for index, snapshot_id in enumerate(evidence_snapshot_ids)
            ],
            completed_at=observed_at,
        )
        repository.create_research_conclusion(
            research_run_id=run.research_run_id,
            title=topic_title,
            summary=f"{topic_title} summary.",
            evidence_snapshot_ids=evidence_snapshot_ids,
            schema_version="v1",
            facts=[
                {
                    "statement": f"{topic_title} fact {index + 1}.",
                    "evidence_snapshot_ids": [snapshot_id],
                }
                for index, snapshot_id in enumerate(evidence_snapshot_ids)
            ],
            confidence_level="high" if confirmed_count else "medium",
            suggested_action=f"Evaluate {topic_title}."
            if suggested_action
            else None,
        )
        return topic

    def create_needs_review_topic(
        self,
        repository: V2Repository,
        *,
        observed_at: datetime,
        topic_title: str,
        source_id: str,
        category: str,
        signal_prefix: str,
        priority_score: float = 0.72,
    ):
        self.ensure_source(repository, source_id)
        observation = repository.observe_candidate_signal(
            source_id=source_id,
            external_id=f"{signal_prefix}-1",
            canonical_url=f"https://example.com/{signal_prefix}-1",
            title=f"{topic_title} signal",
            excerpt=f"{topic_title} needs review fact.",
            published_at=observed_at,
            observed_at=observed_at,
            categories=[category],
        )
        topic = repository.create_intelligence_topic(topic_title)
        repository.propose_topic_relationship(
            topic_id=topic.topic_id,
            signal_id=observation.candidate_signal.signal_id,
            method="seed_signal",
            reason=f"{topic_title} seeded from the first Candidate Signal.",
            score=1.0,
            threshold=1.0,
            review_status="seeded",
        )
        repository.create_research_run(
            topic_id=topic.topic_id,
            status="needs_review",
            started_at=observed_at,
            provider="fixture",
            model_id="fixture-research",
            prompt_version="v1",
            priority_score=priority_score,
            priority_threshold=0.6,
            priority_decision="needs_review_candidate",
            priority_inputs={"signal_count": 1, "confirmable_relationship_count": 0},
            retry_limit=2,
            llm_attempts=2,
            last_error="Unknown evidence snapshot id: 999",
            deterministic_facts=[
                {
                    "statement": f"{topic_title} needs review fact.",
                    "evidence_snapshot_ids": [observation.source_snapshot.snapshot_id],
                }
            ],
            completed_at=observed_at,
        )
        return topic

    def configure_brief_settings(
        self,
        repository: V2Repository,
        *,
        evidence_threshold: float = 0.2,
        practical_threshold: float = 0.2,
        top_limit: int = 8,
        needs_review_limit: int = 3,
        source_cap: int = 3,
        category_cap: int = 3,
    ) -> None:
        repository.set_setting("brief_min_evidence_strength", evidence_threshold)
        repository.set_setting("brief_min_practical_impact", practical_threshold)
        repository.set_setting("brief_top_intelligence_limit", top_limit)
        repository.set_setting("brief_needs_review_limit", needs_review_limit)
        repository.set_setting("brief_source_cap", source_cap)
        repository.set_setting("brief_category_cap", category_cap)
        repository.set_setting("briefing_window_hours", 48)

    def get_topic_signal_ids(self, repository: V2Repository, topic_id: int) -> list[int]:
        return [
            relationship.signal_id
            for relationship in repository.list_topic_relationships(topic_id=topic_id)
        ]

    def add_recent_development(
        self,
        repository: V2Repository,
        *,
        topic_id: int,
        observed_at: datetime,
        rule_id: str = "material-content-change",
    ) -> None:
        signal_id = self.get_topic_signal_ids(repository, topic_id)[0]
        repository.create_signal_development(
            signal_id=signal_id,
            rule_id=rule_id,
            reason=f"{rule_id} development.",
            occurred_at=observed_at,
            metadata={"thresholds": {"fixture": 1}},
        )

    def generate_brief_payload(
        self,
        db_path: Path,
        *,
        briefing_date: str = "2026-06-09",
    ) -> dict:
        client = TestClient(create_app(db_path))
        enqueue_response = client.post(
            "/api/v1/daily-briefs",
            json={"briefing_date": briefing_date},
        )
        worker = create_worker(db_path)
        worker.run_once(datetime(2026, 6, 9, 12, 5, tzinfo=timezone.utc))
        briefs_response = client.get("/api/v1/daily-briefs")
        self.assertEqual(enqueue_response.status_code, 202)
        self.assertIn("job_id", enqueue_response.json()["data"])
        self.assertEqual(briefs_response.status_code, 200)
        return briefs_response.json()["data"][0]

    def test_daily_brief_job_creates_immutable_brief_sections(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="GitHub expands Copilot coding agent workflows",
                source_id="github-changelog",
                category="Copilot",
                signal_prefix="copilot-agent",
                confirmed_count=1,
                evidence_count=1,
                suggested_action=True,
            )
            self.create_needs_review_topic(
                repository,
                observed_at=observed_at,
                topic_title="Claude API Limits",
                source_id="github-changelog",
                category="API",
                signal_prefix="claude-api",
            )
            self.configure_brief_settings(repository)

            brief = self.generate_brief_payload(db_path)
            self.assertEqual(brief["briefing_date"], "2026-06-09")
            self.assertEqual(len(brief["sections"]["top_intelligence"]), 2)
            top_item = brief["sections"]["top_intelligence"][0]
            self.assertEqual(
                top_item["title"],
                "GitHub expands Copilot coding agent workflows",
            )
            self.assertEqual(
                top_item["suggested_action"],
                "Evaluate GitHub expands Copilot coding agent workflows.",
            )
            self.assertEqual(top_item["project_url"], "https://example.com/copilot-agent-1")
            self.assertIn("GitHub expands Copilot coding agent workflows summary.", top_item["summary"])
            self.assertIn("Copilot", top_item["summary"])
            self.assertIn("快速判断项目价值", top_item["summary"])
            self.assertNotIn("定位：", top_item["summary"])
            self.assertNotIn("覆盖范围：", top_item["summary"])
            self.assertNotIn("使用价值：", top_item["summary"])
            self.assertNotIn("证据摘要", top_item["summary"])
            self.assertLessEqual(len(top_item["summary"]), 180)
            self.assertEqual(top_item["evidence_snapshot_ids"], [1])
            self.assertEqual(
                top_item["historical_relationships"][0]["review_status"],
                "confirmed",
            )
            self.assertEqual(
                set(top_item["dimensions"].keys()),
                {
                    "practical_impact",
                    "evidence_strength",
                    "development_importance",
                    "freshness",
                    "adoption_signal",
                },
            )
            self.assertEqual(
                brief["sections"]["needs_review"][0]["title"],
                "Claude API Limits",
            )
            self.assertIn(
                "Claude API Limits",
                [item["title"] for item in brief["sections"]["top_intelligence"]],
            )
            self.assertEqual(
                brief["sections"]["watchlist_developments"]["state"],
                "configured",
            )
            self.assertEqual(
                brief["coverage_note"]["research_coverage"]["completed"],
                1,
            )
            self.assertEqual(
                brief["coverage_note"]["research_coverage"]["needs_review"],
                1,
            )

    def test_daily_brief_only_includes_signals_collected_on_briefing_date(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            current_day = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            previous_day = datetime(2026, 6, 8, 12, 0, tzinfo=timezone.utc)
            self.create_completed_topic(
                repository,
                observed_at=previous_day,
                topic_title="Yesterday Collected Topic",
                source_id="source-yesterday",
                category="Tools",
                signal_prefix="yesterday-topic",
                confirmed_count=1,
                evidence_count=1,
                suggested_action=True,
            )
            self.create_completed_topic(
                repository,
                observed_at=current_day,
                topic_title="Today Collected Topic",
                source_id="source-today",
                category="Tools",
                signal_prefix="today-topic",
                confirmed_count=1,
                evidence_count=1,
                suggested_action=True,
            )
            self.configure_brief_settings(repository)

            brief = self.generate_brief_payload(db_path, briefing_date="2026-06-09")
            top_titles = [item["title"] for item in brief["sections"]["top_intelligence"]]

            self.assertEqual(top_titles, ["Today Collected Topic"])

    def test_daily_brief_collection_date_matches_library_shanghai_date_group(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            shanghai_june_23 = datetime(2026, 6, 22, 16, 30, tzinfo=timezone.utc)
            self.create_completed_topic(
                repository,
                observed_at=shanghai_june_23,
                topic_title="Shanghai Date Group Topic",
                source_id="source-shanghai-date",
                category="Tools",
                signal_prefix="shanghai-date-topic",
                confirmed_count=1,
                evidence_count=1,
                suggested_action=True,
            )
            self.configure_brief_settings(repository)

            brief = self.generate_brief_payload(db_path, briefing_date="2026-06-23")
            top_titles = [item["title"] for item in brief["sections"]["top_intelligence"]]

            self.assertEqual(top_titles, ["Shanghai Date Group Topic"])

    def test_thresholds_exclude_low_evidence_and_low_practical_impact_topics(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="High Evidence Coding Agent Workflow",
                source_id="source-a",
                category="Copilot",
                signal_prefix="high-evidence",
                confirmed_count=1,
                evidence_count=2,
                suggested_action=True,
            )
            self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Low Evidence Coding Agent Workflow",
                source_id="source-b",
                category="Copilot",
                signal_prefix="low-evidence",
                confirmed_count=0,
                evidence_count=1,
                suggested_action=False,
            )
            self.configure_brief_settings(
                repository,
                evidence_threshold=0.8,
                practical_threshold=0.8,
            )

            brief = self.generate_brief_payload(db_path)
            top_titles = [item["title"] for item in brief["sections"]["top_intelligence"]]

            self.assertEqual(
                top_titles,
                ["High Evidence Coding Agent Workflow", "Low Evidence Coding Agent Workflow"],
            )
            self.assertEqual(
                set(brief["sections"]["top_intelligence"][0]["dimensions"].keys()),
                {
                    "practical_impact",
                    "evidence_strength",
                    "development_importance",
                    "freshness",
                    "adoption_signal",
                },
            )

    def test_default_brief_includes_all_eligible_topics_when_caps_are_not_configured(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            for index in range(6):
                self.create_completed_topic(
                    repository,
                    observed_at=observed_at,
                    topic_title=f"Eligible Topic {index + 1}",
                    source_id=f"shared-source-{index + 1}",
                    category="GitHub Repository",
                    signal_prefix=f"eligible-{index + 1}",
                    confirmed_count=1,
                    evidence_count=2,
                    suggested_action=True,
                )
            repository.set_setting("briefing_window_hours", 48)
            repository.set_setting("brief_min_evidence_strength", 0.2)
            repository.set_setting("brief_min_practical_impact", 0.2)

            brief = self.generate_brief_payload(db_path)

            self.assertEqual(len(brief["sections"]["top_intelligence"]), 6)

    def test_source_and_category_caps_limit_top_intelligence_selection(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Source One Copilot",
                source_id="source-one",
                category="Copilot",
                signal_prefix="source-one-copilot",
                confirmed_count=1,
                evidence_count=2,
                suggested_action=True,
            )
            self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Source One Agents",
                source_id="source-one",
                category="Agents",
                signal_prefix="source-one-agents",
                confirmed_count=1,
                evidence_count=2,
                suggested_action=True,
            )
            self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Source Two Copilot",
                source_id="source-two",
                category="Copilot",
                signal_prefix="source-two-copilot",
                confirmed_count=1,
                evidence_count=2,
                suggested_action=True,
            )
            self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Source Two Models",
                source_id="source-two",
                category="Models",
                signal_prefix="source-two-models",
                confirmed_count=1,
                evidence_count=2,
                suggested_action=True,
            )
            repository.set_setting("interest_profile_terms", [])
            self.configure_brief_settings(
                repository,
                source_cap=1,
                category_cap=1,
            )

            brief = self.generate_brief_payload(db_path)
            top_titles = [item["title"] for item in brief["sections"]["top_intelligence"]]
            topic_ids = [item["topic_id"] for item in brief["sections"]["top_intelligence"]]

            self.assertEqual(
                top_titles,
                ["Source One Copilot", "Source One Agents", "Source Two Copilot", "Source Two Models"],
            )
            self.assertEqual(len(topic_ids), len(set(topic_ids)))

    def test_brief_limits_top_intelligence_and_needs_review_sections(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            for index in range(10):
                self.create_completed_topic(
                    repository,
                    observed_at=observed_at,
                    topic_title=f"Top Topic {index + 1}",
                    source_id=f"top-source-{index + 1}",
                    category=f"TopCategory{index + 1}",
                    signal_prefix=f"top-topic-{index + 1}",
                    confirmed_count=1,
                    evidence_count=2,
                    suggested_action=True,
                )
            for index in range(4):
                self.create_needs_review_topic(
                    repository,
                    observed_at=observed_at,
                    topic_title=f"Needs Review Topic {index + 1}",
                    source_id=f"review-source-{index + 1}",
                    category=f"ReviewCategory{index + 1}",
                    signal_prefix=f"needs-review-{index + 1}",
                    priority_score=0.7 + index * 0.01,
                )
            self.configure_brief_settings(repository)

            brief = self.generate_brief_payload(db_path)

            self.assertEqual(len(brief["sections"]["top_intelligence"]), 14)
            self.assertLessEqual(len(brief["sections"]["needs_review"]), 3)
            self.assertEqual(len(brief["sections"]["needs_review"]), 3)

    def test_watchlist_and_feedback_reorder_only_eligible_items_without_bypassing_gates(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            base_topic = self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Base Topic",
                source_id="source-a",
                category="Copilot",
                signal_prefix="base-topic",
                confirmed_count=1,
                evidence_count=1,
                suggested_action=False,
            )
            preferred_topic = self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Preferred Tooling Topic",
                source_id="source-b",
                category="Tools",
                signal_prefix="preferred-topic",
                confirmed_count=1,
                evidence_count=1,
                suggested_action=False,
            )
            ineligible_topic = self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Ineligible Preferred Topic",
                source_id="source-c",
                category="Tools",
                signal_prefix="ineligible-topic",
                confirmed_count=0,
                evidence_count=1,
                suggested_action=False,
            )
            repository.add_watchlist_entry("Preferred Tooling", "keyword", observed_at)
            repository.record_feedback(
                brief_item_id=None,
                topic_id=preferred_topic.topic_id,
                feedback_type="useful",
                created_at=observed_at,
            )
            repository.record_feedback(
                brief_item_id=None,
                topic_id=ineligible_topic.topic_id,
                feedback_type="useful",
                created_at=observed_at,
            )
            repository.set_setting("interest_profile_terms", ["preferred", "tooling"])
            repository.set_setting("watchlist_max_boost", 0.5)
            repository.set_setting("feedback_max_effect", 0.5)
            self.configure_brief_settings(
                repository,
                evidence_threshold=0.6,
                practical_threshold=0.5,
            )

            brief = self.generate_brief_payload(db_path)
            top_titles = [item["title"] for item in brief["sections"]["top_intelligence"]]

            self.assertEqual(top_titles[:2], ["Preferred Tooling Topic", "Ineligible Preferred Topic"])
            self.assertIn("Base Topic", top_titles)

    def test_personalization_effect_is_capped_by_configuration(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            dominant_topic = self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Dominant Topic",
                source_id="source-a",
                category="Copilot",
                signal_prefix="dominant-topic",
                confirmed_count=1,
                evidence_count=2,
                suggested_action=True,
            )
            capped_topic = self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Capped Preferred Topic",
                source_id="source-b",
                category="Tools",
                signal_prefix="capped-preferred",
                confirmed_count=1,
                evidence_count=1,
                suggested_action=False,
            )
            repository.add_watchlist_entry("Capped Preferred", "keyword", observed_at)
            for _ in range(5):
                repository.record_feedback(
                    brief_item_id=None,
                    topic_id=capped_topic.topic_id,
                    feedback_type="useful",
                    created_at=observed_at,
                )
            repository.set_setting("interest_profile_terms", ["preferred"])
            repository.set_setting("watchlist_max_boost", 0.2)
            repository.set_setting("feedback_max_effect", 0.2)
            repository.set_setting("interest_profile_max_boost", 0.2)
            self.configure_brief_settings(repository)

            brief = self.generate_brief_payload(db_path)
            top_titles = [item["title"] for item in brief["sections"]["top_intelligence"]]

            self.assertEqual(top_titles[:2], ["Dominant Topic", "Capped Preferred Topic"])

    def test_exploration_capacity_retains_out_of_profile_item_above_threshold(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Profile Copilot Topic",
                source_id="source-a",
                category="Copilot",
                signal_prefix="profile-copilot",
                confirmed_count=1,
                evidence_count=2,
                suggested_action=True,
            )
            self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Profile Agent Topic",
                source_id="source-b",
                category="Agents",
                signal_prefix="profile-agent",
                confirmed_count=1,
                evidence_count=2,
                suggested_action=True,
            )
            self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Out Profile Benchmark Topic",
                source_id="source-c",
                category="Benchmarks",
                signal_prefix="out-profile-benchmark",
                confirmed_count=1,
                evidence_count=2,
                suggested_action=False,
            )
            repository.set_setting("interest_profile_terms", ["copilot", "agent"])
            repository.set_setting("exploration_capacity", 1)
            repository.set_setting("exploration_base_rank_threshold", 3.0)
            self.configure_brief_settings(repository, top_limit=2)

            brief = self.generate_brief_payload(db_path)
            top_titles = [item["title"] for item in brief["sections"]["top_intelligence"]]

            self.assertIn("Out Profile Benchmark Topic", top_titles)
            self.assertEqual(len(top_titles), 3)

    def test_watchlist_developments_section_excludes_top_intelligence_and_caps_at_three(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            selected_topic = self.create_completed_topic(
                repository,
                observed_at=observed_at,
                topic_title="Selected Watchlist Topic",
                source_id="source-a",
                category="Copilot",
                signal_prefix="selected-watchlist",
                confirmed_count=1,
                evidence_count=2,
                suggested_action=True,
            )
            topics = [selected_topic]
            for index in range(1, 5):
                topic = self.create_completed_topic(
                    repository,
                    observed_at=observed_at,
                    topic_title=f"Watchlist Development Topic {index}",
                    source_id=f"source-{index + 1}",
                    category=f"Category{index}",
                    signal_prefix=f"watchlist-dev-{index}",
                    confirmed_count=1,
                    evidence_count=2,
                    suggested_action=False,
                )
                topics.append(topic)
            for topic in topics:
                repository.add_watchlist_entry(topic.title, "topic", observed_at, topic_id=topic.topic_id)
                self.add_recent_development(
                    repository,
                    topic_id=topic.topic_id,
                    observed_at=observed_at,
                )
            repository.set_setting("watchlist_max_boost", 0.5)
            repository.set_setting("feedback_max_effect", 0.5)
            self.configure_brief_settings(repository, top_limit=1)

            brief = self.generate_brief_payload(db_path)
            development_titles = [
                item["title"] for item in brief["sections"]["watchlist_developments"]["items"]
            ]

            self.assertEqual(brief["sections"]["watchlist_developments"]["state"], "configured")
            self.assertLessEqual(len(development_titles), 3)
            self.assertNotIn("Selected Watchlist Topic", development_titles)


if __name__ == "__main__":
    unittest.main()
