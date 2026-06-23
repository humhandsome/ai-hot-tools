import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from fastapi.testclient import TestClient

from hotspot_v2.persistence import V2Repository
from hotspot_v2.web import create_app
from hotspot_v2.worker import create_worker


@unittest.skipUnless(
    os.getenv("RUN_REAL_BRIEF_SMOKE") == "1"
    and (
        os.getenv("DEEPSEEK_API_KEY")
        or os.getenv("DEEPSEEK_SECRET_FILE")
        or os.getenv("DEEPSEEK_SECRET_REFERENCE")
    ),
    (
        "Set RUN_REAL_BRIEF_SMOKE=1 and either DEEPSEEK_API_KEY, "
        "DEEPSEEK_SECRET_FILE, or DEEPSEEK_SECRET_REFERENCE "
        "to run the limited real smoke test."
    ),
)
class LimitedRealBriefSmokeTests(unittest.TestCase):
    def test_github_changelog_deepseek_daily_brief_smoke(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            repository.create_source(
                "github-changelog",
                "GitHub Changelog",
                "rss",
                "https://github.blog/changelog/feed/",
            )
            repository.set_setting("research_provider", "deepseek")
            repository.set_setting(
                "research_model_id",
                os.getenv("DEEPSEEK_MODEL_ID", "deepseek-chat"),
            )
            repository.set_setting("research_prompt_version", "v1")
            repository.set_setting("research_retry_limit", 1)
            repository.set_setting("needs_review_priority_threshold", 0.6)
            secret_reference = (
                os.getenv("DEEPSEEK_SECRET_REFERENCE")
                or (
                    f"file:{os.getenv('DEEPSEEK_SECRET_FILE')}"
                    if os.getenv("DEEPSEEK_SECRET_FILE")
                    else "env:DEEPSEEK_API_KEY"
                )
            )
            repository.set_setting("deepseek_secret_reference", secret_reference)
            repository.set_setting("brief_min_evidence_strength", 0.2)
            repository.set_setting("brief_min_practical_impact", 0.2)
            repository.set_setting("brief_top_intelligence_limit", 8)
            repository.set_setting("brief_needs_review_limit", 3)
            repository.set_setting("brief_source_cap", 8)
            repository.set_setting("brief_category_cap", 8)
            repository.set_setting("briefing_window_hours", 48)

            client = TestClient(create_app(db_path))
            worker = create_worker(db_path)
            collection_time = datetime.now(timezone.utc).replace(microsecond=0)

            collect_response = client.post("/api/v1/sources/github-changelog/collect")
            worker.run_once(collection_time)

            self.assertEqual(collect_response.status_code, 202)
            self.assertGreater(len(repository.list_candidate_signals()), 0)
            self.assertGreater(len(repository.list_intelligence_topics()), 0)

            topic = repository.list_intelligence_topics()[0]
            research_response = client.post(
                "/api/v1/research-runs",
                json={"topic_id": topic.topic_id},
            )
            worker.run_once(collection_time)
            self.assertEqual(research_response.status_code, 202)

            briefing_date = collection_time.date().isoformat()
            brief_response = client.post(
                "/api/v1/daily-briefs",
                json={"briefing_date": briefing_date},
            )
            worker.run_once(collection_time)
            briefs_response = client.get("/api/v1/daily-briefs")

            self.assertEqual(brief_response.status_code, 202)
            self.assertEqual(briefs_response.status_code, 200)
            self.assertGreaterEqual(len(briefs_response.json()["data"]), 1)


if __name__ == "__main__":
    unittest.main()
