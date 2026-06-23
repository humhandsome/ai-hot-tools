import tempfile
import unittest
import json
from unittest.mock import patch
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from hotspot_v2.persistence import V2Repository
from hotspot_v2.deep_dives import DeepSeekDeepDiveProvider, build_deep_dive_prompt
from hotspot_v2.web import create_app
from hotspot_v2.worker import create_worker


class FixtureDeepDiveProvider:
    provider_name = "fixture"

    def generate(self, request):
        return {
            "title": f"Deep Dive: {request['topic_title']}",
            "summary": "Expanded context for the selected Intelligence Topic.",
            "confirmed_facts": [
                {
                    "statement": "Copilot coding agent support arrives in VS Code.",
                    "evidence_snapshot_ids": [request["evidence_snapshot_ids"][0]],
                }
            ],
            "inference": [
                "This workflow likely reduces manual context switching."
            ],
            "engineering_judgment": [
                "Worth evaluating if the team already relies on VS Code tooling."
            ],
            "risks": [
                "The workflow may still depend on evolving editor integrations."
            ],
            "unresolved_questions": [
                "How stable is the coding-agent tool execution interface?"
            ],
            "usage": {
                "thinking_mode": "standard",
                "input_tokens": 40,
                "output_tokens": 60,
                "latency_ms": 320,
                "estimated_cost_usd": 0.0011,
            },
        }


class DeepDivePromptTests(unittest.TestCase):
    def test_deepseek_deep_dive_prompt_requires_simplified_chinese_output(self):
        prompt = build_deep_dive_prompt(
            {
                "topic_id": 1,
                "topic_title": "AutoGPT",
                "query": "Assess adoption",
                "evidence_snapshot_ids": [1],
                "expanded_evidence_snapshot_ids": [],
            },
            prompt_version="v1",
        )

        payload = json.loads(prompt)
        self.assertEqual(payload["output_language"], "简体中文")
        self.assertIn("所有面向用户的文本字段必须使用简体中文", payload["language_requirements"])


class DeepDiveWorkflowTests(unittest.TestCase):
    def test_default_worker_runs_deepseek_deep_dive_with_shared_secret_reference(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            dotenv_path = Path(temp_dir) / ".env"
            dotenv_path.write_text("api_key=deepseek-test-key\n", encoding="utf-8")
            repository = V2Repository(db_path)
            topic, observation = self.build_completed_topic(repository)
            repository.set_setting("deep_dive_provider", "deepseek")
            repository.set_setting("deep_dive_model_id", "deepseek-v4-flash")
            repository.set_setting(
                "deepseek_secret_reference",
                f"dotenv:{dotenv_path}:api_key",
            )
            client = TestClient(create_app(db_path))
            provider_response = {
                "title": "Deep Dive: GitHub Copilot Agents",
                "summary": "A deeper model-generated assessment.",
                "confirmed_facts": [
                    {
                        "statement": "Copilot coding agent support arrives in VS Code.",
                        "evidence_snapshot_ids": [observation.source_snapshot.snapshot_id],
                    }
                ],
                "inference": ["The workflow may reduce context switching."],
                "engineering_judgment": ["Evaluate with a bounded pilot."],
                "risks": ["Tool interfaces may continue to change."],
                "unresolved_questions": ["How stable is the integration?"],
            }

            create_response = client.post(
                "/api/v1/deep-dives",
                json={"topic_id": topic.topic_id, "query": "assess adoption risks"},
            )
            with patch.object(
                DeepSeekDeepDiveProvider,
                "generate",
                return_value=provider_response,
            ) as generate:
                job = create_worker(db_path).run_once(
                    datetime(2026, 6, 9, 12, 5, tzinfo=timezone.utc)
                )

            payload = client.get("/api/v1/deep-dives").json()["data"][0]
            self.assertEqual(create_response.status_code, 202)
            self.assertEqual(job.status, "completed")
            self.assertEqual(payload["status"], "completed")
            self.assertEqual(payload["provider"], "deepseek")
            self.assertEqual(payload["model_id"], "deepseek-v4-flash")
            self.assertEqual(payload["report"]["summary"], provider_response["summary"])
            self.assertEqual(generate.call_args.kwargs["api_key"], "deepseek-test-key")

    def build_completed_topic(self, repository: V2Repository):
        repository.create_source(
            "github-changelog",
            "GitHub Changelog",
            "rss",
            "https://example.com/feed",
        )
        observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
        observation = repository.observe_candidate_signal(
            source_id="github-changelog",
            external_id="signal-1",
            canonical_url="https://example.com/signal-1",
            title="GitHub Copilot coding agent arrives in VS Code",
            excerpt="Copilot coding agent support arrives in VS Code.",
            published_at=observed_at,
            observed_at=observed_at,
        )
        topic = repository.create_intelligence_topic("GitHub Copilot Agents")
        repository.propose_topic_relationship(
            topic_id=topic.topic_id,
            signal_id=observation.candidate_signal.signal_id,
            method="confirmed_research",
            reason="Research confirmed the topic.",
            score=0.95,
            threshold=0.45,
            review_status="confirmed",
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
            priority_inputs={"signal_count": 1, "confirmable_relationship_count": 1},
            retry_limit=2,
            llm_attempts=1,
            deterministic_facts=[
                {
                    "statement": "Copilot coding agent support arrives in VS Code.",
                    "evidence_snapshot_ids": [observation.source_snapshot.snapshot_id],
                }
            ],
            completed_at=observed_at,
        )
        repository.create_research_conclusion(
            research_run_id=run.research_run_id,
            title="GitHub expands Copilot coding agent workflows",
            summary="GitHub moved Copilot coding agents further into the VS Code workflow.",
            evidence_snapshot_ids=[observation.source_snapshot.snapshot_id],
            schema_version="v1",
            facts=[
                {
                    "statement": "Copilot coding agent support arrives in VS Code.",
                    "evidence_snapshot_ids": [observation.source_snapshot.snapshot_id],
                }
            ],
            confidence_level="high",
            suggested_action="Evaluate the coding agent workflow in VS Code.",
        )
        return topic, observation

    def test_deep_dive_collects_new_evidence_through_supported_adapter_contract(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            topic, observation = self.build_completed_topic(repository)
            repository.create_source(
                "docs-json",
                "Docs JSON",
                "json",
                "https://example.com/docs.json",
            )
            repository.set_setting("deep_dive_provider", "fixture")
            repository.set_setting("deep_dive_model_id", "fixture-deep-dive")
            repository.set_setting("deep_dive_prompt_version", "v1")
            repository.set_setting(
                "deep_dive_sources",
                {
                    str(topic.topic_id): [
                        {
                            "source_id": "docs-json",
                            "query": "copilot coding agent docs",
                        }
                    ]
                },
            )
            client = TestClient(create_app(db_path))

            create_response = client.post(
                "/api/v1/deep-dives",
                json={"topic_id": topic.topic_id, "query": "official docs and benchmark comparisons"},
            )
            worker = create_worker(
                db_path,
                deep_dive_providers={"fixture": FixtureDeepDiveProvider()},
                json_fetchers={
                    "docs-json": lambda _url, _headers=None: [
                        {
                            "id": "docs-1",
                            "url": "https://example.com/docs/1",
                            "title": "Copilot coding agent docs",
                            "summary": "Official docs for the coding agent workflow.",
                            "published_at": "2026-06-09T01:30:00Z",
                            "categories": ["Docs"],
                            "evidence_url": "https://example.com/docs/1",
                        }
                    ]
                },
            )
            worker.run_once(datetime(2026, 6, 9, 12, 5, tzinfo=timezone.utc))
            dives_response = client.get("/api/v1/deep-dives")

            self.assertEqual(create_response.status_code, 202)
            self.assertEqual(dives_response.status_code, 200)
            payload = dives_response.json()["data"][0]
            self.assertEqual(payload["status"], "completed")
            self.assertEqual(payload["version"], 1)
            self.assertEqual(payload["report"]["title"], "Deep Dive: GitHub Copilot Agents")
            self.assertEqual(payload["report"]["confirmed_facts"][0]["evidence_snapshot_ids"], [observation.source_snapshot.snapshot_id])
            self.assertGreater(len(repository.list_candidate_signals()), 1)
            docs_signal = next(
                signal for signal in repository.list_candidate_signals()
                if signal.external_id == "docs-1"
            )
            self.assertEqual(
                repository.list_source_snapshots(docs_signal.signal_id)[0].excerpt,
                "Official docs for the coding agent workflow.",
            )

    def test_deep_dive_versions_are_immutable_and_regeneration_creates_new_version(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            topic, _observation = self.build_completed_topic(repository)
            repository.set_setting("deep_dive_provider", "fixture")
            repository.set_setting("deep_dive_model_id", "fixture-deep-dive")
            repository.set_setting("deep_dive_prompt_version", "v1")
            client = TestClient(create_app(db_path))
            worker = create_worker(
                db_path,
                deep_dive_providers={"fixture": FixtureDeepDiveProvider()},
            )

            first = client.post(
                "/api/v1/deep-dives",
                json={"topic_id": topic.topic_id, "query": "first pass"},
            )
            worker.run_once(datetime(2026, 6, 9, 12, 5, tzinfo=timezone.utc))
            second = client.post(
                "/api/v1/deep-dives",
                json={"topic_id": topic.topic_id, "query": "second pass"},
            )
            worker.run_once(datetime(2026, 6, 9, 12, 6, tzinfo=timezone.utc))
            payload = client.get("/api/v1/deep-dives").json()["data"]

            self.assertEqual(first.status_code, 202)
            self.assertEqual(second.status_code, 202)
            self.assertEqual([item["version"] for item in payload], [1, 2])
            self.assertNotEqual(payload[0]["deep_dive_id"], payload[1]["deep_dive_id"])

    def test_unsupported_deep_dive_source_fails_visibly_without_second_collection_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            topic, _observation = self.build_completed_topic(repository)
            repository.create_source(
                "browser-only",
                "Browser Only",
                "browser",
                "https://example.com/browser",
            )
            repository.set_setting("deep_dive_provider", "fixture")
            repository.set_setting("deep_dive_model_id", "fixture-deep-dive")
            repository.set_setting("deep_dive_prompt_version", "v1")
            repository.set_setting(
                "deep_dive_sources",
                {
                    str(topic.topic_id): [
                        {
                            "source_id": "browser-only",
                            "query": "unsupported browser source",
                        }
                    ]
                },
            )
            client = TestClient(create_app(db_path))
            worker = create_worker(
                db_path,
                deep_dive_providers={"fixture": FixtureDeepDiveProvider()},
            )

            create_response = client.post(
                "/api/v1/deep-dives",
                json={"topic_id": topic.topic_id, "query": "unsupported source"},
            )
            job = worker.run_once(datetime(2026, 6, 9, 12, 5, tzinfo=timezone.utc))
            payload = client.get("/api/v1/deep-dives").json()["data"][0]

            self.assertEqual(create_response.status_code, 202)
            self.assertEqual(job.status, "queued")
            self.assertEqual(payload["status"], "failed")
            self.assertIn("Unsupported deep-dive source kind", payload["last_error"])


if __name__ == "__main__":
    unittest.main()
