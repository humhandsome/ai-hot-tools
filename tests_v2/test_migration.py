import os
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from wsgiref.util import setup_testing_defaults

from hotspot_v2.migration import (
    dry_run_migration,
    execute_migration,
    restore_legacy_backup,
)
from hotspot_v2.persistence import V2Repository
from tests_v2.legacy_mvp_rehearsal import create_app as create_legacy_app


def wsgi_get(app, path: str):
    environ = {}
    setup_testing_defaults(environ)
    environ["REQUEST_METHOD"] = "GET"
    environ["PATH_INFO"] = path
    environ["CONTENT_LENGTH"] = "0"
    environ["wsgi.input"] = FakeInput(b"")

    captured = {}

    def start_response(status, headers):
        captured["status"] = status
        captured["headers"] = headers

    body = b"".join(app(environ, start_response))
    return captured["status"], dict(captured["headers"]), body.decode("utf-8")


class FakeInput:
    def __init__(self, payload: bytes):
        self.payload = payload
        self.offset = 0

    def read(self, size=None):
        if size is None:
            size = len(self.payload) - self.offset
        chunk = self.payload[self.offset : self.offset + size]
        self.offset += len(chunk)
        return chunk


class MigrationWorkflowTests(unittest.TestCase):
    def create_legacy_fixture(self, legacy_db_path: Path) -> None:
        connection = sqlite3.connect(legacy_db_path)
        connection.execute(
            """
            CREATE TABLE high_signal_sources (
                source_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                kind TEXT NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE candidate_signals (
                signal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                source_id TEXT NOT NULL,
                title TEXT NOT NULL,
                source_url TEXT NOT NULL,
                summary TEXT,
                collected_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE hotspot_items (
                hotspot_id INTEGER PRIMARY KEY AUTOINCREMENT,
                signal_id INTEGER NOT NULL,
                confidence_level TEXT,
                practical_impact_score REAL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE daily_briefs (
                brief_id INTEGER PRIMARY KEY AUTOINCREMENT,
                briefing_date TEXT NOT NULL,
                content_html TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE daily_brief_items (
                brief_id INTEGER NOT NULL,
                hotspot_id INTEGER NOT NULL,
                rank_order INTEGER NOT NULL,
                PRIMARY KEY (brief_id, hotspot_id)
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE watchlist_entries (
                entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
                term TEXT NOT NULL,
                kind TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE user_feedback (
                feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
                brief_id INTEGER,
                hotspot_id INTEGER,
                feedback_type TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.executemany(
            """
            INSERT INTO high_signal_sources (source_id, name, kind, enabled)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("official-updates", "Official Updates", "official", 1),
                ("fixture-ai-brief", "Fixture AI Brief", "fixture", 1),
            ],
        )
        connection.executemany(
            """
            INSERT INTO candidate_signals (signal_id, source_id, title, source_url, summary, collected_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    1,
                    "official-updates",
                    "Legacy production API tools",
                    "https://openai.com/index/legacy",
                    "Legacy summary",
                    "2026-06-08",
                ),
                (
                    2,
                    "fixture-ai-brief",
                    "Fixture signal",
                    "https://example.com/fixture",
                    "Fixture summary",
                    "2026-06-08",
                ),
            ],
        )
        connection.executemany(
            """
            INSERT INTO hotspot_items (hotspot_id, signal_id, confidence_level, practical_impact_score)
            VALUES (?, ?, ?, ?)
            """,
            [
                (1, 1, "official confirmation", 2.0),
                (2, 999, "unknown", 0.5),
            ],
        )
        connection.execute(
            """
            INSERT INTO daily_briefs (brief_id, briefing_date, content_html)
            VALUES (1, '2026-06-08', '<p>legacy</p>')
            """
        )
        connection.executemany(
            """
            INSERT INTO daily_brief_items (brief_id, hotspot_id, rank_order)
            VALUES (?, ?, ?)
            """,
            [(1, 1, 1), (1, 2, 2)],
        )
        connection.execute(
            """
            INSERT INTO watchlist_entries (term, kind, created_at)
            VALUES ('Legacy Tool', 'keyword', '2026-06-08T00:00:00Z')
            """
        )
        connection.execute(
            """
            INSERT INTO user_feedback (brief_id, hotspot_id, feedback_type, created_at)
            VALUES (1, 1, 'useful', '2026-06-08T01:00:00Z')
            """
        )
        connection.commit()
        connection.close()

    def test_dry_run_reports_every_legacy_record_without_writing_v2_or_legacy(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            legacy_db_path = Path(temp_dir) / "hotspot.db"
            v2_db_path = Path(temp_dir) / "hotspot-v2.db"
            self.create_legacy_fixture(legacy_db_path)
            legacy_size_before = legacy_db_path.stat().st_size

            report = dry_run_migration(
                legacy_db_path=legacy_db_path,
                v2_db_path=v2_db_path,
                run_mode="production",
            )

            self.assertEqual(report["counts"]["sources_total"], 2)
            self.assertEqual(report["counts"]["sources_migratable"], 1)
            self.assertEqual(report["counts"]["fixture_sources_excluded"], 1)
            self.assertEqual(report["counts"]["candidate_signals_total"], 2)
            self.assertEqual(report["counts"]["candidate_signals_migratable"], 1)
            self.assertEqual(report["counts"]["hotspots_total"], 2)
            self.assertEqual(report["counts"]["incomplete_evidence_records"], 2)
            self.assertEqual(len(report["sources"]), 2)
            self.assertEqual(len(report["candidate_signals"]), 2)
            self.assertEqual(len(report["hotspots"]), 2)
            self.assertFalse(v2_db_path.exists())
            self.assertEqual(legacy_db_path.stat().st_size, legacy_size_before)

    def test_execute_migrates_candidate_signals_and_historical_briefs_and_creates_read_only_backup(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            legacy_db_path = Path(temp_dir) / "hotspot.db"
            v2_db_path = Path(temp_dir) / "hotspot-v2.db"
            backup_dir = Path(temp_dir) / "backups"
            self.create_legacy_fixture(legacy_db_path)

            dry_run = dry_run_migration(
                legacy_db_path=legacy_db_path,
                v2_db_path=v2_db_path,
                run_mode="production",
            )
            result = execute_migration(
                legacy_db_path=legacy_db_path,
                v2_db_path=v2_db_path,
                backup_dir=backup_dir,
                run_mode="production",
            )
            repository = V2Repository(v2_db_path)

            self.assertEqual(result["audit"]["candidate_signals_migrated"], 1)
            self.assertEqual(result["audit"]["historical_brief_items_migrated"], 2)
            self.assertEqual(result["audit"]["incomplete_evidence_records"], 2)
            self.assertEqual(result["audit"]["candidate_signals_migrated"], dry_run["counts"]["candidate_signals_migratable"])
            self.assertEqual(result["audit"]["historical_brief_items_migrated"], dry_run["counts"]["hotspots_total"])
            self.assertEqual(len(repository.list_candidate_signals()), 1)
            self.assertEqual(len(repository.list_source_snapshots(repository.list_candidate_signals()[0].signal_id)), 1)
            self.assertEqual(len(repository.list_daily_briefs()), 1)
            items = repository.list_daily_brief_items(repository.list_daily_briefs()[0].brief_id)
            self.assertEqual(len(items), 2)
            self.assertIn("incomplete evidence", items[0].summary.lower())
            self.assertEqual(len(repository.list_watchlist_entries()), 0)
            self.assertEqual(len(repository.list_feedback()), 0)
            backup_path = Path(result["backup_path"])
            self.assertTrue(backup_path.exists())
            self.assertFalse(os.access(backup_path, os.W_OK))
            legacy_connection = sqlite3.connect(legacy_db_path)
            legacy_signal_count = legacy_connection.execute("SELECT COUNT(*) FROM candidate_signals").fetchone()[0]
            legacy_connection.close()
            self.assertEqual(legacy_signal_count, 2)

    def test_restore_rehearsal_opens_backup_with_legacy_mvp(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            legacy_db_path = Path(temp_dir) / "hotspot.db"
            v2_db_path = Path(temp_dir) / "hotspot-v2.db"
            backup_dir = Path(temp_dir) / "backups"
            restore_path = Path(temp_dir) / "restored-hotspot.db"
            self.create_legacy_fixture(legacy_db_path)
            result = execute_migration(
                legacy_db_path=legacy_db_path,
                v2_db_path=v2_db_path,
                backup_dir=backup_dir,
                run_mode="production",
            )

            restored = restore_legacy_backup(
                backup_path=Path(result["backup_path"]),
                restore_path=restore_path,
            )
            app = create_legacy_app({"db_path": str(restored)})
            status, _, body = wsgi_get(app, "/")

            self.assertEqual(status, "200 OK")
            self.assertIn("Legacy production API tools", body)
            self.assertTrue(restore_path.exists())


if __name__ == "__main__":
    unittest.main()
