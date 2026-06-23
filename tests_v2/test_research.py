import tempfile
import unittest
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from hotspot_v2.persistence import V2Repository
from hotspot_v2.research import build_provider_prompt, build_research_request
from hotspot_v2.web import create_app
from hotspot_v2.worker import create_worker


class FixtureResearchProvider:
    provider_name = "fixture"
    credential_status = "not_required"

    def generate(self, request):
        return {
            "relationship_decisions": [
                {
                    "relationship_id": request["proposed_relationships"][0]["relationship_id"],
                    "decision": "confirmed",
                    "reason": "The second Candidate Signal extends the same coding-agent workflow.",
                }
            ],
            "facts": [
                {
                    "statement": "GitHub Copilot coding agent support arrives in VS Code.",
                    "evidence_snapshot_ids": [request["evidence_snapshot_ids"][0]],
                },
                {
                    "statement": "The coding agent now supports an edit loop in VS Code.",
                    "evidence_snapshot_ids": [request["evidence_snapshot_ids"][1]],
                },
            ],
            "conclusion": {
                "title": "GitHub expands Copilot coding agent workflows",
                "summary": "GitHub moved Copilot coding agents further into the VS Code workflow.",
                "evidence_snapshot_ids": request["evidence_snapshot_ids"],
                "confidence_level": "high",
                "suggested_action": "Evaluate the coding agent workflow in VS Code.",
            },
            "usage": {
                "thinking_mode": "standard",
                "input_tokens": 120,
                "output_tokens": 80,
                "latency_ms": 450,
                "estimated_cost_usd": 0.0021,
            },
        }


class ResearchPromptTests(unittest.TestCase):
    def test_deepseek_research_prompt_requires_simplified_chinese_output(self):
        prompt = build_provider_prompt(
            {
                "topic_title": "AutoGPT",
                "related_signals": [],
                "proposed_relationships": [],
                "deterministic_facts": [],
            },
            prompt_version="v1",
        )

        payload = json.loads(prompt)
        self.assertEqual(payload["output_language"], "简体中文")
        self.assertIn("所有面向用户的文本字段必须使用简体中文", payload["language_requirements"])


        self.assertIn("summary_requirements", payload)
        self.assertTrue(
            any("项目定位" in requirement for requirement in payload["summary_requirements"])
        )
        self.assertTrue(
            any("覆盖范围" in requirement for requirement in payload["summary_requirements"])
        )
        self.assertTrue(
            any("不要使用" in requirement for requirement in payload["summary_requirements"])
        )


class InvalidEvidenceResearchProvider:
    provider_name = "fixture"
    credential_status = "not_required"

    def generate(self, request):
        return {
            "relationship_decisions": [],
            "facts": [
                {
                    "statement": "An invalid evidence reference is returned.",
                    "evidence_snapshot_ids": [999],
                }
            ],
            "conclusion": {
                "title": "Invalid evidence",
                "summary": "This should fail validation.",
                "evidence_snapshot_ids": [999],
                "confidence_level": "low",
                "suggested_action": "Ignore this output.",
            },
            "usage": {
                "thinking_mode": "standard",
                "input_tokens": 10,
                "output_tokens": 5,
                "latency_ms": 100,
                "estimated_cost_usd": 0.0001,
            },
        }


class ResearchWorkflowTests(unittest.TestCase):
    def test_research_request_caps_large_related_signal_sets(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            repository = V2Repository(Path(temp_dir) / "hotspot-v2.db")
            repository.create_source("github-ai-tools", "GitHub AI Tools", "github_search", "https://example.com")
            topic = repository.create_intelligence_topic("AI tools")
            observed_at = datetime(2026, 6, 14, 4, 0, tzinfo=timezone.utc)
            for index in range(12):
                observation = repository.observe_candidate_signal(
                    source_id="github-ai-tools",
                    external_id=str(index),
                    canonical_url=f"https://github.com/example/tool-{index}",
                    title=f"example/tool-{index}",
                    excerpt=f"AI tool {index}",
                    published_at=observed_at,
                    observed_at=observed_at,
                )
                repository.propose_topic_relationship(
                    topic_id=topic.topic_id,
                    signal_id=observation.candidate_signal.signal_id,
                    method="seed_signal" if index == 0 else "deterministic_embedding",
                    reason="Related AI tool.",
                    score=1.0 - index / 100,
                    threshold=0.45,
                    review_status="seeded" if index == 0 else "proposed",
                )

            request = build_research_request(repository, topic.topic_id, max_related_signals=8)

            self.assertEqual(len(request["related_signals"]), 8)
            self.assertEqual(len(request["deterministic_facts"]), 8)
            self.assertEqual(request["related_signals"][0]["title"], "example/tool-0")

    def test_default_worker_can_run_the_advertised_fixture_provider(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                "mcp-arxiv",
                "MCP arXiv Papers",
                "arxiv",
                "https://example.com/mcp",
            )
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            observation = repository.observe_candidate_signal(
                source_id="mcp-arxiv",
                external_id="mcp-paper",
                canonical_url="https://example.com/mcp-paper",
                title="Model Context Protocol evaluation",
                excerpt="The paper evaluates Model Context Protocol interoperability.",
                published_at=observed_at,
                observed_at=observed_at,
            )
            topic = repository.create_intelligence_topic("Model Context Protocol evaluation")
            repository.propose_topic_relationship(
                topic_id=topic.topic_id,
                signal_id=observation.candidate_signal.signal_id,
                method="seed",
                reason="Seed evidence.",
                score=1.0,
                threshold=0.45,
                review_status="seeded",
            )
            client = TestClient(create_app(db_path))

            response = client.post("/api/v1/research-runs", json={"topic_id": topic.topic_id})
            job = create_worker(db_path).run_once(observed_at)
            run = repository.list_research_runs(topic_id=topic.topic_id)[0]

            self.assertEqual(response.status_code, 202)
            self.assertEqual(job.status, "completed")
            self.assertEqual(run.status, "completed")
            self.assertEqual(
                repository.list_research_conclusions(
                    research_run_id=run.research_run_id
                )[0].title,
                "Model Context Protocol evaluation",
            )

    def build_topic_with_proposed_relationship(
        self,
        repository: V2Repository,
        *,
        include_proposed_relationship: bool,
        initial_review_status: str = "seeded",
        second_source_id: str = "github-changelog",
        stars: int = 120,
        forks: int = 24,
        rank: int = 1,
    ):
        repository.create_source(
            "github-changelog",
            "GitHub Search",
            "github_search",
            "https://api.github.com/search/repositories?q=github+copilot",
        )
        if second_source_id != "github-changelog":
            repository.create_source(
                second_source_id,
                second_source_id.replace("-", " ").title(),
                "json",
                f"https://example.com/{second_source_id}.json",
            )
        observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
        first = repository.observe_candidate_signal(
            source_id="github-changelog",
            external_id="signal-1",
            canonical_url="https://example.com/signal-1",
            title="GitHub Copilot coding agent arrives in VS Code",
            excerpt="Copilot coding agent support arrives in VS Code.",
            published_at=observed_at,
            observed_at=observed_at,
            adoption_signals={
                "stars": stars,
                "forks": forks,
                "rank": rank,
            },
        )
        topic = repository.create_intelligence_topic("GitHub Copilot Agents")
        repository.propose_topic_relationship(
            topic_id=topic.topic_id,
            signal_id=first.candidate_signal.signal_id,
            method="seed_signal",
            reason="Seeded the topic from the first Candidate Signal.",
            score=1.0,
            threshold=1.0,
            review_status=initial_review_status,
        )
        second = None
        if include_proposed_relationship:
            second = repository.observe_candidate_signal(
                source_id=second_source_id,
                external_id="signal-2",
                canonical_url="https://example.com/signal-2",
                title="VS Code adds GitHub Copilot coding agent edit loop",
                excerpt="The GitHub Copilot coding agent now supports an edit loop in VS Code.",
                published_at=observed_at,
                observed_at=observed_at,
            )
            repository.propose_topic_relationship(
                topic_id=topic.topic_id,
                signal_id=second.candidate_signal.signal_id,
                method="deterministic_embedding",
                reason="shared_entities=github,copilot,agent; threshold=0.45.",
                score=0.91,
                threshold=0.45,
                review_status="proposed",
            )
        return topic, first, second

    def test_research_job_completes_with_validated_conclusion_and_confirmed_relationship(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            topic, first, second = self.build_topic_with_proposed_relationship(
                repository,
                include_proposed_relationship=True,
                initial_review_status="confirmed",
                second_source_id="community-signals",
            )
            repository.set_setting("research_provider", "fixture")
            repository.set_setting("research_model_id", "fixture-research")
            repository.set_setting("research_prompt_version", "v1")
            repository.set_setting("research_retry_limit", 2)
            repository.set_setting("needs_review_priority_threshold", 0.6)

            client = TestClient(create_app(db_path))

            enqueue_response = client.post(
                "/api/v1/research-runs",
                json={"topic_id": topic.topic_id},
            )
            queued_runs_response = client.get("/api/v1/research-runs")
            worker = create_worker(
                db_path,
                research_providers={"fixture": FixtureResearchProvider()},
            )
            worker.run_once(datetime(2026, 6, 9, 12, 5, tzinfo=timezone.utc))
            runs_response = client.get("/api/v1/research-runs")
            topics_response = client.get("/api/v1/intelligence-topics")

            self.assertEqual(enqueue_response.status_code, 202)
            self.assertIn("research_run_id", enqueue_response.json()["data"])
            self.assertEqual(queued_runs_response.json()["data"][0]["status"], "queued")
            self.assertGreaterEqual(
                queued_runs_response.json()["data"][0]["priority"]["score"],
                0.6,
            )
            self.assertEqual(
                queued_runs_response.json()["data"][0]["priority"]["decision"],
                "needs_review_candidate",
            )
            self.assertEqual(
                queued_runs_response.json()["data"][0]["priority"]["inputs"]["stars"],
                120,
            )
            self.assertEqual(
                queued_runs_response.json()["data"][0]["priority"]["inputs"]["rank"],
                1,
            )
            self.assertEqual(runs_response.status_code, 200)
            run = runs_response.json()["data"][0]
            self.assertEqual(run["status"], "completed")
            self.assertEqual(run["provider"], "fixture")
            self.assertEqual(run["model_id"], "fixture-research")
            self.assertEqual(run["prompt_version"], "v1")
            self.assertGreaterEqual(run["priority"]["score"], 0.6)
            self.assertEqual(run["priority"]["threshold"], 0.6)
            self.assertEqual(run["conclusion"]["title"], "GitHub expands Copilot coding agent workflows")
            self.assertEqual(run["conclusion"]["schema_version"], "v1")
            self.assertEqual(
                run["conclusion"]["evidence_snapshot_ids"],
                [
                    first.source_snapshot.snapshot_id,
                    second.source_snapshot.snapshot_id,
                ],
            )
            self.assertEqual(run["llm_calls"][0]["thinking_mode"], "standard")
            self.assertEqual(run["llm_calls"][0]["input_tokens"], 120)
            self.assertEqual(run["llm_calls"][0]["output_tokens"], 80)
            self.assertEqual(run["llm_calls"][0]["latency_ms"], 450)
            self.assertEqual(run["llm_calls"][0]["retry_index"], 1)
            self.assertEqual(run["llm_calls"][0]["estimated_cost_usd"], 0.0021)
            self.assertEqual(
                run["llm_calls"][0]["evidence_snapshot_ids"],
                [
                    first.source_snapshot.snapshot_id,
                    second.source_snapshot.snapshot_id,
                ],
            )
            self.assertEqual(
                runs_response.json()["meta"]["provider"]["credential_status"],
                "not_required",
            )

            topic_payload = topics_response.json()["data"][0]
            self.assertEqual(topic_payload["research_status"], "completed")
            self.assertEqual(
                topic_payload["latest_conclusion"]["confidence_level"],
                "high",
            )
            self.assertEqual(
                topic_payload["relationships"][1]["review_status"],
                "confirmed",
            )
            self.assertEqual(
                topic_payload["relationships"][1]["signal"]["signal_id"],
                second.candidate_signal.signal_id,
            )
            developments = repository.list_signal_developments(second.candidate_signal.signal_id)
            self.assertEqual(developments[0].rule_id, "new-corroboration")
            self.assertEqual(
                developments[0].metadata["thresholds"]["minimum_independent_sources"],
                2,
            )

    def test_invalid_output_retries_and_degrades_to_needs_review(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            topic, _first, _second = self.build_topic_with_proposed_relationship(
                repository,
                include_proposed_relationship=True,
            )
            repository.set_setting("research_provider", "fixture")
            repository.set_setting("research_model_id", "fixture-research")
            repository.set_setting("research_prompt_version", "v1")
            repository.set_setting("research_retry_limit", 2)
            repository.set_setting("needs_review_priority_threshold", 0.6)

            client = TestClient(create_app(db_path))
            client.post("/api/v1/research-runs", json={"topic_id": topic.topic_id})
            worker = create_worker(
                db_path,
                research_providers={"fixture": InvalidEvidenceResearchProvider()},
            )

            first_job = worker.run_once(datetime(2026, 6, 9, 12, 5, tzinfo=timezone.utc))
            second_job = worker.run_once(datetime(2026, 6, 9, 12, 6, tzinfo=timezone.utc))
            runs_response = client.get("/api/v1/research-runs")
            topics_response = client.get("/api/v1/intelligence-topics")

            self.assertEqual(first_job.status, "queued")
            self.assertEqual(second_job.status, "completed")
            run = runs_response.json()["data"][0]
            self.assertEqual(run["status"], "needs_review")
            self.assertIn("Unknown evidence snapshot id", run["last_error"])
            self.assertEqual(len(run["llm_calls"]), 2)
            self.assertIsNone(run["conclusion"])
            topic_payload = topics_response.json()["data"][0]
            self.assertEqual(topic_payload["research_status"], "needs_review")
            self.assertEqual(
                len(topic_payload["latest_research"]["deterministic_facts"]),
                2,
            )

    def test_low_priority_failure_stays_failed_after_retries(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            topic, _first, _second = self.build_topic_with_proposed_relationship(
                repository,
                include_proposed_relationship=False,
                stars=3,
                forks=0,
                rank=10,
            )
            repository.set_setting("research_provider", "fixture")
            repository.set_setting("research_model_id", "fixture-research")
            repository.set_setting("research_prompt_version", "v1")
            repository.set_setting("research_retry_limit", 2)
            repository.set_setting("needs_review_priority_threshold", 0.6)

            client = TestClient(create_app(db_path))
            client.post("/api/v1/research-runs", json={"topic_id": topic.topic_id})
            worker = create_worker(
                db_path,
                research_providers={"fixture": InvalidEvidenceResearchProvider()},
            )

            worker.run_once(datetime(2026, 6, 9, 12, 5, tzinfo=timezone.utc))
            worker.run_once(datetime(2026, 6, 9, 12, 6, tzinfo=timezone.utc))
            run = client.get("/api/v1/research-runs").json()["data"][0]

            self.assertEqual(run["status"], "failed")
            self.assertLess(run["priority"]["score"], 0.6)

    def test_research_api_exposes_only_credential_status_for_deepseek(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.set_setting("research_provider", "deepseek")
            repository.set_setting("deepseek_secret_reference", "env:DEEPSEEK_API_KEY")
            os.environ["DEEPSEEK_API_KEY"] = "super-secret-value"
            client = TestClient(create_app(db_path))

            response = client.get("/api/v1/research-runs")

            payload_text = json.dumps(response.json())
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response.json()["meta"]["provider"]["credential_status"],
                "configured",
            )
            self.assertNotIn("DEEPSEEK_API_KEY", payload_text)
            self.assertNotIn("super-secret-value", payload_text)
            os.environ.pop("DEEPSEEK_API_KEY", None)

    def test_research_api_supports_local_file_secret_reference_without_exposing_value(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            secret_path = Path(temp_dir) / "deepseek.key"
            secret_path.write_text("local-file-secret", encoding="utf-8")
            repository = V2Repository(db_path)
            repository.set_setting("research_provider", "deepseek")
            repository.set_setting(
                "deepseek_secret_reference",
                f"file:{secret_path}",
            )
            client = TestClient(create_app(db_path))

            response = client.get("/api/v1/research-runs")

            payload_text = json.dumps(response.json())
            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response.json()["meta"]["provider"]["credential_status"],
                "configured",
            )

    def test_research_api_supports_dotenv_secret_reference_without_exposing_value(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            dotenv_path = Path(temp_dir) / ".env"
            dotenv_path.write_text("api_key=top-secret-value\n", encoding="utf-8")
            repository = V2Repository(db_path)
            repository.set_setting("research_provider", "deepseek")
            repository.set_setting(
                "deepseek_secret_reference",
                f"dotenv:{dotenv_path}:api_key",
            )
            client = TestClient(create_app(db_path))

            response = client.get("/api/v1/research-runs")
            payload_text = json.dumps(response.json())

            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response.json()["meta"]["provider"]["credential_status"],
                "configured",
            )
            self.assertNotIn(str(dotenv_path), payload_text)
            self.assertNotIn("top-secret-value", payload_text)


if __name__ == "__main__":
    unittest.main()
