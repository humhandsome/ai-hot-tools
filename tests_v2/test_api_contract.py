import os
import unittest
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from fastapi.testclient import TestClient

from hotspot_v2.developments import detect_material_content_development
from hotspot_v2.persistence import V2Repository
from hotspot_v2.topics import propose_intelligence_topics
from hotspot_v2.web import create_app


class ApiContractTests(unittest.TestCase):
    def test_source_api_rejects_empty_required_fields_and_unknown_kinds(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            client = TestClient(create_app(Path(temp_dir) / "hotspot-v2.db"))

            empty_source = client.post(
                "/api/v1/sources",
                json={"source_id": "", "name": "", "kind": "rss", "url": ""},
            )
            unknown_kind = client.post(
                "/api/v1/sources",
                json={
                    "source_id": "unsupported",
                    "name": "Unsupported",
                    "kind": "web",
                    "url": "https://example.com",
                },
            )

            self.assertEqual(empty_source.status_code, 422)
            self.assertEqual(unknown_kind.status_code, 422)

    def test_resource_index_endpoints_cover_the_documented_v2_resources(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                "github-changelog",
                "GitHub Changelog",
                "rss",
                "https://example.com/feed",
            )
            topic = repository.create_intelligence_topic("GitHub Copilot Agents")
            brief = repository.create_daily_brief(
                briefing_date="2026-06-09",
                created_at=datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc),
                coverage_note={},
                watchlist_state="configured",
            )
            repository.add_daily_brief_item(
                brief_id=brief.brief_id,
                topic_id=topic.topic_id,
                conclusion_id=None,
                section="top_intelligence",
                rank_order=1,
                title="GitHub Copilot Agents",
                summary="Summary.",
            )
            repository.create_deep_dive(
                topic_id=topic.topic_id,
                query="first pass",
                status="completed",
                created_at=datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc),
                provider="fixture",
                model_id="fixture-deep-dive",
                prompt_version="v1",
                report={"title": "Deep Dive"},
                completed_at=datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc),
            )
            repository.add_watchlist_entry(
                "Copilot",
                "keyword",
                datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc),
            )
            repository.record_feedback(
                brief_item_id=None,
                topic_id=topic.topic_id,
                feedback_type="useful",
                created_at=datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc),
            )
            repository.set_setting("deepseek_secret_reference", "env:DEEPSEEK_API_KEY")
            client = TestClient(create_app(db_path))

            jobs = client.get("/api/v1/jobs")
            sources = client.get("/api/v1/sources")
            candidate_signals = client.get("/api/v1/candidate-signals")
            topics = client.get("/api/v1/intelligence-topics")
            research_runs = client.get("/api/v1/research-runs")
            daily_briefs = client.get("/api/v1/daily-briefs")
            deep_dives = client.get("/api/v1/deep-dives")
            watchlist = client.get("/api/v1/watchlist")
            feedback = client.get("/api/v1/feedback")
            settings = client.get("/api/v1/settings")
            operations = client.get("/api/v1/operations")

            self.assertEqual(jobs.status_code, 200)
            self.assertEqual(sources.status_code, 200)
            self.assertEqual(candidate_signals.status_code, 200)
            self.assertEqual(topics.status_code, 200)
            self.assertEqual(research_runs.status_code, 200)
            self.assertEqual(daily_briefs.status_code, 200)
            self.assertEqual(deep_dives.status_code, 200)
            self.assertEqual(watchlist.status_code, 200)
            self.assertEqual(feedback.status_code, 200)
            self.assertEqual(settings.status_code, 200)
            self.assertEqual(operations.status_code, 200)

    def test_health_uses_the_shared_success_contract(self):
        client = TestClient(create_app())

        response = client.get("/api/v1/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "data": {
                    "service": "operational-intelligence-loop",
                    "status": "ok",
                },
                "meta": {},
            },
        )

    def test_missing_api_resource_uses_the_shared_application_error_contract(self):
        client = TestClient(create_app())

        response = client.get("/api/v1/missing")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.json(),
            {
                "error": {
                    "code": "not_found",
                    "message": "The requested resource does not exist.",
                    "details": [],
                }
            },
        )

    def test_invalid_request_uses_the_shared_validation_error_contract(self):
        client = TestClient(create_app())

        response = client.get("/api/v1/health?mode=unsupported")

        self.assertEqual(response.status_code, 422)
        payload = response.json()
        self.assertEqual(payload["error"]["code"], "validation_error")
        self.assertEqual(payload["error"]["message"], "The request is invalid.")
        self.assertEqual(payload["error"]["details"][0]["field"], "query.mode")

    def test_collection_response_uses_the_shared_pagination_contract(self):
        client = TestClient(create_app())

        response = client.get("/api/v1/health/components?page=1&page_size=2")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "data": [{"name": "web"}, {"name": "worker"}],
                "meta": {
                    "pagination": {
                        "page": 1,
                        "page_size": 2,
                        "total_items": 3,
                        "total_pages": 2,
                    }
                },
            },
        )

    def test_web_process_serves_the_built_react_application(self):
        client = TestClient(create_app())

        response = client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn('<div id="root"></div>', response.text)

    def test_candidate_signal_detail_exposes_eligibility_and_developments(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                "github-changelog",
                "GitHub Changelog",
                "rss",
                "https://example.com/feed",
            )
            now = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            observation = repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="signal-1",
                canonical_url="https://example.com/signal-1",
                title="Agent workflow update",
                excerpt="Agent workflow update.",
                published_at=now - timedelta(days=30),
                observed_at=now - timedelta(days=30),
            )
            repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="signal-1",
                canonical_url="https://example.com/signal-1",
                title="Agent workflow update",
                excerpt="Agent workflow update now includes tool execution and handoffs.",
                published_at=now - timedelta(days=30),
                observed_at=now,
            )
            detect_material_content_development(
                repository,
                observation.candidate_signal.signal_id,
                min_changed_characters=10,
            )
            client = TestClient(create_app(db_path))

            response = client.get(
                f"/api/v1/candidate-signals/{observation.candidate_signal.signal_id}"
                "?now=2026-06-09T12:00:00Z&window_hours=48"
            )

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["meta"], {})
            self.assertEqual(payload["data"]["signal_id"], 1)
            self.assertEqual(payload["data"]["title"], "Agent workflow update")
            self.assertEqual(
                payload["data"]["eligibility"],
                {
                    "signal_id": 1,
                    "eligible": True,
                    "effective_at": "2026-06-09T12:00:00Z",
                    "time_basis": "signal_development",
                    "confidence_reason": "A deterministic Signal Development occurred.",
                    "window_hours": 48,
                },
            )
            self.assertEqual(len(payload["data"]["developments"]), 1)
            self.assertEqual(
                payload["data"]["developments"][0]["rule_id"],
                "material-content-change",
            )
            self.assertIn(
                "configured threshold is 10",
                payload["data"]["developments"][0]["reason"],
            )

    def test_trending_tools_api_maps_github_search_signals_to_frontend_cards(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                "github-ai-tools",
                "GitHub AI Tools",
                "github_search",
                "https://api.github.com/search/repositories?q=AI+tool",
            )
            repository.create_source(
                "github-changelog",
                "GitHub Changelog",
                "rss",
                "https://example.com/feed",
            )
            observed_at = datetime(2026, 6, 23, 4, 21, tzinfo=timezone.utc)
            repository.observe_candidate_signal(
                source_id="github-ai-tools",
                external_id="101",
                canonical_url="https://github.com/example/ai-tool",
                title="example/ai-tool",
                excerpt="A useful AI agent directory. Language: TypeScript Topics: ai-agents, ai-directory",
                published_at=observed_at - timedelta(days=10),
                observed_at=observed_at,
                categories=["GitHub Repository", "ai-agents", "ai-directory"],
                adoption_signals={
                    "stars": 1200,
                    "forks": 88,
                    "updated_at": "2026-06-22T12:00:00Z",
                    "rank": 1,
                },
            )
            repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="ignored",
                canonical_url="https://example.com/changelog",
                title="Ignored non-search source",
                excerpt="Not a repository search result.",
                published_at=observed_at,
                observed_at=observed_at,
            )
            client = TestClient(create_app(db_path))

            response = client.get("/api/v1/trending-tools")

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["meta"], {})
            self.assertEqual(len(payload["data"]), 1)
            tool = payload["data"][0]
            self.assertEqual(tool["id"], 1)
            self.assertEqual(tool["name"], "ai-tool")
            self.assertEqual(tool["fullName"], "example/ai-tool")
            self.assertEqual(tool["description"], "A useful AI agent directory.")
            self.assertEqual(tool["url"], "https://github.com/example/ai-tool")
            self.assertEqual(tool["stars"], 1200)
            self.assertEqual(tool["forks"], 88)
            self.assertEqual(tool["language"], "TypeScript")
            self.assertEqual(tool["topics"], ["ai-agents", "ai-directory"])
            self.assertEqual(tool["ownerAvatar"], "https://github.com/example.png?size=96")
            self.assertEqual(tool["updatedAt"], "2026-06-22T12:00:00Z")

    def test_trending_tools_collect_creates_default_github_search_source_and_job(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            client = TestClient(create_app(db_path))

            response = client.post("/api/v1/trending-tools/collect")

            self.assertEqual(response.status_code, 202)
            payload = response.json()["data"]
            self.assertEqual(payload["source"]["source_id"], "github-ai-tools")
            self.assertEqual(payload["source"]["kind"], "github_search")
            self.assertTrue(payload["source"]["enabled"])
            self.assertIn("search/repositories", payload["source"]["url"])
            query = parse_qs(urlsplit(payload["source"]["url"]).query)
            self.assertEqual(query["sort"], ["stars"])
            self.assertEqual(query["order"], ["desc"])
            self.assertEqual(query["per_page"], ["30"])
            self.assertIn("topic:ai", query["q"][0])
            self.assertIn("created:>=", query["q"][0])
            self.assertEqual(payload["job"]["job_type"], "collect_source")
            self.assertEqual(payload["job"]["payload_reference"], "github-ai-tools")

    def test_trending_tools_collect_uses_user_selected_created_date_and_page_size(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            client = TestClient(create_app(db_path))

            response = client.post(
                "/api/v1/trending-tools/collect",
                json={"topic": "agent", "created_since": "2026-06-16", "per_page": 50},
            )

            self.assertEqual(response.status_code, 202)
            source_url = response.json()["data"]["source"]["url"]
            query = parse_qs(urlsplit(source_url).query)
            self.assertEqual(
                query["q"],
                ["AI tool topic:agent created:>=2026-06-16"],
            )
            self.assertEqual(query["per_page"], ["50"])

    def test_trending_tools_collect_rejects_invalid_page_size(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            client = TestClient(create_app(db_path))

            response = client.post(
                "/api/v1/trending-tools/collect",
                json={"created_since": "2026-06-16", "per_page": 101},
            )

            self.assertEqual(response.status_code, 422)

    def test_trending_tools_search_returns_live_github_results_without_database_records(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            client = TestClient(create_app(db_path))
            github_payload = {
                "items": [
                    {
                        "id": 101,
                        "name": "ai-tool",
                        "full_name": "example/ai-tool",
                        "description": "A useful AI tool directory.",
                        "html_url": "https://github.com/example/ai-tool",
                        "stargazers_count": 1200,
                        "forks_count": 88,
                        "language": "TypeScript",
                        "topics": ["ai-agents", "ai-directory"],
                        "updated_at": "2026-06-22T12:00:00Z",
                        "owner": {"avatar_url": "https://avatars.githubusercontent.com/u/1?v=4"},
                    }
                ]
            }

            with patch("hotspot_v2.web.fetch_json_payload", return_value=github_payload) as fetch_json:
                response = client.post(
                    "/api/v1/trending-tools/search",
                    json={"topic": "agent", "created_since": "2026-06-16", "per_page": 100},
                )

            self.assertEqual(response.status_code, 200)
            fetch_url = fetch_json.call_args.args[0]
            query = parse_qs(urlsplit(fetch_url).query)
            self.assertEqual(query["q"], ["AI tool topic:agent created:>=2026-06-16"])
            self.assertEqual(query["per_page"], ["100"])
            payload = response.json()["data"]
            self.assertEqual(payload["query"]["topic"], "agent")
            self.assertEqual(payload["query"]["created_since"], "2026-06-16")
            self.assertEqual(payload["query"]["per_page"], 100)
            self.assertEqual(len(payload["tools"]), 1)
            self.assertEqual(payload["tools"][0]["fullName"], "example/ai-tool")
            self.assertEqual(payload["tools"][0]["stars"], 1200)
            self.assertEqual(V2Repository(db_path).list_candidate_signals(), [])

    def test_trending_tools_search_translates_english_descriptions_with_configured_deepseek(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.set_setting("deepseek_secret_reference", "env:DEEPSEEK_API_KEY")
            repository.set_setting("research_model_id", "deepseek-chat")
            client = TestClient(create_app(db_path))
            github_payload = {
                "items": [
                    {
                        "id": 101,
                        "name": "ai-tool",
                        "full_name": "example/ai-tool",
                        "description": "A useful AI tool directory.",
                        "html_url": "https://github.com/example/ai-tool",
                        "stargazers_count": 1200,
                        "forks_count": 88,
                        "language": "TypeScript",
                        "topics": ["ai-agents", "ai-directory"],
                        "updated_at": "2026-06-22T12:00:00Z",
                        "owner": {"avatar_url": "https://avatars.githubusercontent.com/u/1?v=4"},
                    },
                    {
                        "id": 102,
                        "name": "zh-tool",
                        "full_name": "example/zh-tool",
                        "description": "这是一个中文简介。",
                        "html_url": "https://github.com/example/zh-tool",
                        "stargazers_count": 500,
                        "forks_count": 20,
                        "language": "Python",
                        "topics": ["agent"],
                        "updated_at": "2026-06-22T12:00:00Z",
                        "owner": {"avatar_url": "https://avatars.githubusercontent.com/u/2?v=4"},
                    },
                ]
            }
            translated = {
                ("example/ai-tool", "A useful AI tool directory."): "一个实用的 AI 工具目录。",
            }

            with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-key"}, clear=False):
                with patch("hotspot_v2.web.fetch_json_payload", return_value=github_payload):
                    with patch(
                        "hotspot_v2.web.request_deepseek_description_translations",
                        return_value=translated,
                    ) as translate:
                        response = client.post(
                            "/api/v1/trending-tools/search",
                            json={"topic": "ai", "created_since": "2026-06-16", "per_page": 100},
                        )

            self.assertEqual(response.status_code, 200)
            payload = response.json()["data"]["tools"]
            self.assertEqual(payload[0]["description"], "一个实用的 AI 工具目录。")
            self.assertEqual(payload[1]["description"], "这是一个中文简介。")
            translate.assert_called_once()

    def test_deepseek_description_translation_parser_reads_json_response(self):
        from hotspot_v2.web import request_deepseek_description_translations

        entries = [
            {
                "id": 1,
                "fullName": "example/ai-tool",
                "description": "A useful AI tool directory.",
            }
        ]

        class FakeResponse:
            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    '{"translations":[{"id":1,"text":"一个实用的 AI 工具目录。"}]}'
                                )
                            }
                        }
                    ]
                }

        with patch("hotspot_v2.web.httpx.post", return_value=FakeResponse()) as post:
            translated = request_deepseek_description_translations(
                entries,
                api_key="test-key",
                model_id="deepseek-chat",
                timeout_seconds=30,
            )

        self.assertEqual(
            translated,
            {
                ("example/ai-tool", "A useful AI tool directory."): "一个实用的 AI 工具目录。"
            },
        )
        post.assert_called_once()

    def test_intelligence_topics_api_exposes_standalone_signal_topics(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                "github-changelog",
                "GitHub Changelog",
                "rss",
                "https://example.com/feed",
            )
            observed_at = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="signal-1",
                canonical_url="https://example.com/signal-1",
                title="GitHub Copilot coding agent arrives in VS Code",
                excerpt="Copilot coding agent support arrives in VS Code.",
                published_at=observed_at,
                observed_at=observed_at,
            )
            repository.observe_candidate_signal(
                source_id="github-changelog",
                external_id="signal-2",
                canonical_url="https://example.com/signal-2",
                title="VS Code adds GitHub Copilot coding agent edit loop",
                excerpt="The GitHub Copilot coding agent now supports an edit loop in VS Code.",
                published_at=observed_at,
                observed_at=observed_at,
            )
            propose_intelligence_topics(repository)
            client = TestClient(create_app(db_path))

            response = client.get("/api/v1/intelligence-topics")

            self.assertEqual(response.status_code, 200)
            payload = response.json()
            self.assertEqual(payload["meta"], {})
            self.assertEqual(len(payload["data"]), 2)
            self.assertEqual(
                {topic["title"] for topic in payload["data"]},
                {
                    "GitHub Copilot coding agent arrives in VS Code",
                    "VS Code adds GitHub Copilot coding agent edit loop",
                },
            )
            self.assertTrue(
                all(len(topic["relationships"]) == 1 for topic in payload["data"])
            )
            self.assertTrue(
                all(
                    topic["relationships"][0]["method"] == "standalone_signal"
                    and topic["relationships"][0]["review_status"] == "seeded"
                    for topic in payload["data"]
                )
            )

    def test_daily_brief_delete_cleans_up_items_and_item_feedback(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            now = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            topic = repository.create_intelligence_topic("AI tools")
            brief = repository.create_daily_brief(
                briefing_date="2026-06-09",
                created_at=now,
            )
            item = repository.add_daily_brief_item(
                brief_id=brief.brief_id,
                topic_id=topic.topic_id,
                conclusion_id=None,
                section="top_intelligence",
                rank_order=1,
                title="AI tools",
            )
            repository.record_feedback(
                brief_item_id=item.brief_item_id,
                topic_id=topic.topic_id,
                feedback_type="useful",
                created_at=now,
            )
            client = TestClient(create_app(db_path))

            response = client.delete(f"/api/v1/daily-briefs/{brief.brief_id}")

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["data"]["deleted_counts"]["brief_items"], 1)
            self.assertEqual(repository.list_daily_briefs(), [])
            self.assertEqual(repository.list_daily_brief_items(brief.brief_id), [])
            self.assertEqual(repository.list_feedback(), [])
            self.assertEqual(len(repository.list_intelligence_topics()), 1)

    def test_intelligence_topic_delete_cleans_up_derived_data_but_keeps_signals(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            now = datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc)
            repository.create_source(
                "github-search",
                "GitHub Search",
                "github_search",
                "https://api.github.com/search/repositories?q=ai+tool",
            )
            observation = repository.observe_candidate_signal(
                source_id="github-search",
                external_id="repo-1",
                canonical_url="https://github.com/example/ai-tool",
                title="Example AI Tool",
                excerpt="An AI tool.",
                published_at=now,
                observed_at=now,
            )
            topic = repository.create_intelligence_topic("Example AI Tool")
            repository.propose_topic_relationship(
                topic_id=topic.topic_id,
                signal_id=observation.candidate_signal.signal_id,
                method="seed_signal",
                reason="Seeded from the repository.",
                score=1.0,
                threshold=0.6,
                review_status="seeded",
            )
            run = repository.create_research_run(
                topic_id=topic.topic_id,
                status="completed",
                started_at=now,
                completed_at=now,
            )
            conclusion = repository.create_research_conclusion(
                research_run_id=run.research_run_id,
                title="Conclusion",
                summary="Summary",
                evidence_snapshot_ids=[observation.source_snapshot.snapshot_id],
            )
            brief = repository.create_daily_brief(
                briefing_date="2026-06-09",
                created_at=now,
            )
            item = repository.add_daily_brief_item(
                brief_id=brief.brief_id,
                topic_id=topic.topic_id,
                conclusion_id=conclusion.conclusion_id,
                section="top_intelligence",
                rank_order=1,
                title="Example AI Tool",
            )
            repository.record_feedback(
                brief_item_id=item.brief_item_id,
                topic_id=topic.topic_id,
                feedback_type="useful",
                created_at=now,
            )
            repository.create_deep_dive(
                topic_id=topic.topic_id,
                query="Assess adoption",
                status="completed",
                created_at=now,
                completed_at=now,
            )
            repository.add_watchlist_entry("AI Tool", "keyword", now, topic.topic_id)
            client = TestClient(create_app(db_path))

            response = client.delete(f"/api/v1/intelligence-topics/{topic.topic_id}")

            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["data"]["deleted_counts"]["research_runs"], 1)
            self.assertEqual(repository.list_intelligence_topics(), [])
            self.assertEqual(repository.list_research_runs(), [])
            self.assertEqual(repository.list_research_conclusions(), [])
            self.assertEqual(repository.list_daily_brief_items(brief.brief_id), [])
            self.assertEqual(repository.list_feedback(), [])
            self.assertEqual(repository.list_deep_dives(), [])
            self.assertEqual(repository.list_watchlist_entries()[0].topic_id, None)
            self.assertEqual(len(repository.list_candidate_signals()), 1)

    def test_deep_dives_create_jobs_and_expose_versions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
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
            client = TestClient(create_app(db_path))

            create_response = client.post(
                "/api/v1/deep-dives",
                json={"topic_id": topic.topic_id, "query": "official docs and benchmark comparisons"},
            )

            self.assertEqual(create_response.status_code, 202)
            self.assertIn("job_id", create_response.json()["data"])

    def test_watchlist_and_feedback_api_expose_the_review_workflow(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            topic = repository.create_intelligence_topic("GitHub Copilot Agents")
            brief = repository.create_daily_brief(
                briefing_date="2026-06-09",
                created_at=datetime(2026, 6, 9, 12, 0, tzinfo=timezone.utc),
                coverage_note={},
                watchlist_state="configured",
            )
            brief_item = repository.add_daily_brief_item(
                brief_id=brief.brief_id,
                topic_id=topic.topic_id,
                conclusion_id=None,
                section="top_intelligence",
                rank_order=1,
                title="GitHub Copilot Agents",
                summary="Summary.",
            )
            client = TestClient(create_app(db_path))

            watchlist_create = client.post(
                "/api/v1/watchlist",
                json={"term": "Copilot", "kind": "keyword", "topic_id": topic.topic_id},
            )
            feedback_create = client.post(
                "/api/v1/feedback",
                json={
                    "brief_item_id": brief_item.brief_item_id,
                    "topic_id": topic.topic_id,
                    "feedback_type": "useful",
                },
            )
            watchlist_feedback = client.post(
                "/api/v1/feedback",
                json={
                    "brief_item_id": brief_item.brief_item_id,
                    "topic_id": topic.topic_id,
                    "feedback_type": "watchlist",
                },
            )
            watchlist_list = client.get("/api/v1/watchlist")
            feedback_list = client.get("/api/v1/feedback")
            invalid_watchlist = client.post(
                "/api/v1/watchlist",
                json={"term": "", "kind": "keyword"},
            )

            self.assertEqual(watchlist_create.status_code, 201)
            self.assertEqual(feedback_create.status_code, 201)
            self.assertEqual(watchlist_feedback.status_code, 201)
            self.assertEqual(watchlist_list.json()["data"][0]["term"], "GitHub Copilot Agents")
            self.assertEqual(watchlist_list.json()["data"][1]["term"], "Copilot")
            self.assertEqual(feedback_list.json()["data"][0]["topic_id"], topic.topic_id)
            self.assertEqual(
                feedback_list.json()["data"][0]["brief_item_id"],
                brief_item.brief_item_id,
            )
            self.assertEqual(invalid_watchlist.status_code, 422)
            self.assertEqual(
                invalid_watchlist.json()["error"]["code"],
                "validation_error",
            )

    def test_settings_api_reads_and_updates_non_secret_configuration(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                "github-changelog",
                "GitHub Changelog",
                "rss",
                "https://example.com/feed",
            )
            repository.set_setting("deepseek_secret_reference", "env:DEEPSEEK_API_KEY")
            client = TestClient(create_app(db_path))

            initial = client.get("/api/v1/settings")
            update = client.patch(
                "/api/v1/settings",
                json={
                    "briefing_window_hours": 24,
                    "research_model_id": "deepseek-v4-flash",
                    "deep_dive_provider": "deepseek",
                    "deep_dive_model_id": "deepseek-v4-flash",
                    "brief_min_evidence_strength": 0.7,
                    "brief_min_practical_impact": 0.6,
                    "collection_schedules": [
                        {"source_id": "github-changelog", "enabled": True, "run_at": "09:30"}
                    ],
                    "brief_schedule": {"enabled": True, "run_at": "10:00"},
                    "github_search_auto_research": True,
                    "deepseek_secret_reference": "env:DEEPSEEK_API_KEY",
                },
            )
            current = client.get("/api/v1/settings")

            self.assertEqual(initial.status_code, 200)
            self.assertEqual(
                initial.json()["data"]["required_secrets"][0]["status"],
                "missing",
            )
            self.assertEqual(update.status_code, 200)
            self.assertEqual(current.json()["data"]["briefing_window_hours"], 24)
            self.assertEqual(current.json()["data"]["research_model_id"], "deepseek-v4-flash")
            self.assertEqual(current.json()["data"]["deep_dive_provider"], "deepseek")
            self.assertEqual(current.json()["data"]["deep_dive_model_id"], "deepseek-v4-flash")
            self.assertEqual(current.json()["data"]["brief_min_evidence_strength"], 0.7)
            self.assertEqual(current.json()["data"]["brief_schedule"]["run_at"], "10:00")
            self.assertTrue(current.json()["data"]["github_search_auto_research"])
            self.assertEqual(
                current.json()["data"]["collection_schedules"][0]["source_id"],
                "github-changelog",
            )
            self.assertEqual(
                current.json()["data"]["required_secrets"][0]["reference_name"],
                "env:DEEPSEEK_API_KEY",
            )
            self.assertEqual(
                current.json()["data"]["required_secrets"][0]["status"],
                "missing",
            )

    def test_operations_api_exposes_governance_summary(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.record_operation(
                operation_type="collect_source",
                status="completed",
                occurred_at=datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc),
                details={"created": 2, "changed": 1, "unchanged": 3},
            )
            repository.record_operation(
                operation_type="cleanup_retention",
                status="completed",
                occurred_at=datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc),
                details={"deleted_snapshots": 1},
            )
            repository.record_operation(
                operation_type="collect_source",
                status="failed",
                occurred_at=datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc),
                details={"error": "failure"},
            )
            repository.record_llm_call(
                provider="deepseek",
                model_id="deepseek-v4-flash",
                prompt_version="v1",
                occurred_at=datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc),
                estimated_cost_usd=0.0021,
            )
            client = TestClient(create_app(db_path))

            response = client.get("/api/v1/operations")

            self.assertEqual(response.status_code, 200)
            summary = response.json()["meta"]["summary"]
            self.assertEqual(summary["collection_changes"]["created"], 2)
            self.assertEqual(summary["collection_changes"]["changed"], 1)
            self.assertEqual(summary["collection_changes"]["unchanged"], 3)
            self.assertEqual(summary["retention_runs"]["completed"], 1)
            self.assertEqual(summary["model_usage"]["total_estimated_cost_usd"], 0.0021)
            self.assertEqual(summary["failures"]["count"], 1)


if __name__ == "__main__":
    unittest.main()
