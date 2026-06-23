import argparse
import json
import os
import shutil
import sqlite3
import stat
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from hotspot_v2.persistence import V2Repository


def dry_run_migration(
    *,
    legacy_db_path: str | Path,
    v2_db_path: str | Path,
    run_mode: str = "production",
) -> dict:
    records = scan_legacy_database(Path(legacy_db_path), run_mode=run_mode)
    return {
        "legacy_db_path": str(legacy_db_path),
        "v2_db_path": str(v2_db_path),
        **records,
    }


def execute_migration(
    *,
    legacy_db_path: str | Path,
    v2_db_path: str | Path,
    backup_dir: str | Path,
    run_mode: str = "production",
) -> dict:
    legacy_db_path = Path(legacy_db_path)
    v2_db_path = Path(v2_db_path)
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    backup_path = backup_dir / f"{legacy_db_path.stem}-backup.db"
    shutil.copy2(legacy_db_path, backup_path)
    os.chmod(backup_path, stat.S_IREAD)

    scan = scan_legacy_database(legacy_db_path, run_mode=run_mode)
    repository = V2Repository(v2_db_path)

    for source in scan["migratable_sources"]:
        repository.create_source(
            source_id=source["source_id"],
            name=source["name"],
            kind=source["kind"],
            url=f"legacy://{source['source_id']}",
        )

    migrated_signal_ids: dict[int, int] = {}
    for signal in scan["migratable_candidate_signals"]:
        observation = repository.observe_candidate_signal(
            source_id=signal["source_id"],
            external_id=f"legacy-signal:{signal['signal_id']}",
            canonical_url=signal["source_url"],
            title=signal["title"],
            excerpt=signal["summary"],
            published_at=None,
            observed_at=parse_legacy_time(signal["collected_at"]),
            evidence_url=signal["source_url"],
        )
        migrated_signal_ids[signal["signal_id"]] = observation.candidate_signal.signal_id

    topic_map: dict[int, int] = {}
    briefs_by_id: dict[int, int] = {}
    for brief in scan["legacy_briefs"]:
        created_brief = repository.create_daily_brief(
            briefing_date=brief["briefing_date"],
            created_at=parse_legacy_time(brief["created_at"]),
            coverage_note={"migration": {"legacy_incomplete_evidence": True}},
            watchlist_state="not_configured",
        )
        briefs_by_id[brief["brief_id"]] = created_brief.brief_id

    rank_orders = build_legacy_brief_rank_orders(legacy_db_path)
    for hotspot in scan["hotspots"]:
        topic = repository.create_intelligence_topic(hotspot["title"])
        topic_map[hotspot["hotspot_id"]] = topic.topic_id
        repository.add_daily_brief_item(
            brief_id=briefs_by_id[hotspot["brief_id"]],
            topic_id=topic.topic_id,
            conclusion_id=None,
            section="top_intelligence",
            rank_order=rank_orders[(hotspot["brief_id"], hotspot["hotspot_id"])],
            title=hotspot["title"],
            summary=f"{hotspot['summary']} [Legacy incomplete evidence]",
            confidence_level=hotspot["confidence_level"],
            suggested_action="Review the legacy source evidence before relying on this item.",
            evidence_snapshot_ids=[],
            dimensions={"legacy_incomplete_evidence": 1},
            historical_relationships=[],
            facts=[],
        )

    return {
        "backup_path": str(backup_path),
        "audit": {
            "candidate_signals_migrated": len(scan["migratable_candidate_signals"]),
            "historical_brief_items_migrated": len(scan["hotspots"]),
            "incomplete_evidence_records": len(scan["incomplete_evidence_records"]),
        },
    }


def restore_legacy_backup(*, backup_path: str | Path, restore_path: str | Path) -> Path:
    backup_path = Path(backup_path)
    restore_path = Path(restore_path)
    shutil.copy2(backup_path, restore_path)
    os.chmod(restore_path, stat.S_IWRITE | stat.S_IREAD)
    return restore_path


def scan_legacy_database(legacy_db_path: Path, *, run_mode: str) -> dict:
    with closing(sqlite3.connect(legacy_db_path)) as connection:
        connection.row_factory = sqlite3.Row
        brief_columns = {
            row[1]
            for row in connection.execute("PRAGMA table_info(daily_briefs)").fetchall()
        }
        created_at_expression = (
            "COALESCE(created_at, briefing_date) AS created_at"
            if "created_at" in brief_columns
            else "briefing_date AS created_at"
        )
        sources = [
            dict(row)
            for row in connection.execute(
                """
                SELECT source_id, name, kind, enabled
                FROM high_signal_sources
                ORDER BY source_id
                """
            ).fetchall()
        ]
        candidate_signals = [
            dict(row)
            for row in connection.execute(
                """
                SELECT signal_id, source_id, title, source_url, summary, collected_at
                FROM candidate_signals
                ORDER BY signal_id
                """
            ).fetchall()
        ]
        legacy_briefs = [
            dict(row)
            for row in connection.execute(
                f"""
                SELECT brief_id, briefing_date, {created_at_expression}
                FROM daily_briefs
                ORDER BY brief_id
                """
            ).fetchall()
        ]
        hotspots = [
            dict(row)
            for row in connection.execute(
                """
                SELECT d.brief_id, h.hotspot_id, h.signal_id, h.confidence_level, h.practical_impact_score
                FROM daily_brief_items d
                JOIN hotspot_items h ON h.hotspot_id = d.hotspot_id
                ORDER BY d.brief_id, d.rank_order
                """
            ).fetchall()
        ]

    allowed_fixture = run_mode in {"development", "test"}
    fixture_source_ids = {source["source_id"] for source in sources if source["source_id"].startswith("fixture-")}
    migratable_sources = [
        source
        for source in sources
        if allowed_fixture or source["source_id"] not in fixture_source_ids
    ]
    migratable_source_ids = {source["source_id"] for source in migratable_sources}
    migratable_candidate_signals = [
        signal
        for signal in candidate_signals
        if signal["source_id"] in migratable_source_ids
    ]
    signal_by_id = {signal["signal_id"]: signal for signal in candidate_signals}
    hotspot_records = []
    incomplete_evidence_records = []
    for hotspot in hotspots:
        signal = signal_by_id.get(hotspot["signal_id"])
        title = signal["title"] if signal else f"Legacy hotspot {hotspot['hotspot_id']}"
        summary = signal["summary"] if signal and signal["summary"] else "Legacy hotspot migrated with incomplete evidence."
        record = {
            "brief_id": hotspot["brief_id"],
            "hotspot_id": hotspot["hotspot_id"],
            "signal_id": hotspot["signal_id"],
            "title": title,
            "summary": summary,
            "confidence_level": hotspot["confidence_level"] or "unknown",
            "practical_impact_score": hotspot["practical_impact_score"] or 0.0,
        }
        hotspot_records.append(record)
        incomplete_evidence_records.append(
            {
                "brief_id": hotspot["brief_id"],
                "hotspot_id": hotspot["hotspot_id"],
                "reason": "Legacy hotspot lacks retained evidence snapshot identifiers.",
            }
        )
    return {
        "sources": sources,
        "candidate_signals": candidate_signals,
        "legacy_briefs": legacy_briefs,
        "hotspots": hotspot_records,
        "incomplete_evidence_records": incomplete_evidence_records,
        "migratable_sources": migratable_sources,
        "migratable_candidate_signals": migratable_candidate_signals,
        "counts": {
            "sources_total": len(sources),
            "sources_migratable": len(migratable_sources),
            "fixture_sources_excluded": len(fixture_source_ids) if not allowed_fixture else 0,
            "candidate_signals_total": len(candidate_signals),
            "candidate_signals_migratable": len(migratable_candidate_signals),
            "hotspots_total": len(hotspot_records),
            "incomplete_evidence_records": len(incomplete_evidence_records),
        },
    }


def build_legacy_brief_rank_orders(legacy_db_path: Path) -> dict[tuple[int, int], int]:
    with closing(sqlite3.connect(legacy_db_path)) as connection:
        rows = connection.execute(
            """
            SELECT brief_id, hotspot_id, rank_order
            FROM daily_brief_items
            """
        ).fetchall()
    return {(row[0], row[1]): row[2] for row in rows}


def parse_legacy_time(value: str) -> datetime:
    if "T" not in value:
        return datetime.fromisoformat(f"{value}T00:00:00+00:00").astimezone(timezone.utc)
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def main() -> None:
    parser = argparse.ArgumentParser(description="Legacy MVP to v2 migration workflow")
    subparsers = parser.add_subparsers(dest="command", required=True)

    dry_run_parser = subparsers.add_parser("dry-run")
    dry_run_parser.add_argument("--legacy-db", required=True)
    dry_run_parser.add_argument("--v2-db", required=True)
    dry_run_parser.add_argument("--run-mode", default="production")

    execute_parser = subparsers.add_parser("execute")
    execute_parser.add_argument("--legacy-db", required=True)
    execute_parser.add_argument("--v2-db", required=True)
    execute_parser.add_argument("--backup-dir", required=True)
    execute_parser.add_argument("--run-mode", default="production")

    restore_parser = subparsers.add_parser("restore")
    restore_parser.add_argument("--backup-path", required=True)
    restore_parser.add_argument("--restore-path", required=True)

    args = parser.parse_args()
    if args.command == "dry-run":
        result = dry_run_migration(
            legacy_db_path=args.legacy_db,
            v2_db_path=args.v2_db,
            run_mode=args.run_mode,
        )
    elif args.command == "execute":
        result = execute_migration(
            legacy_db_path=args.legacy_db,
            v2_db_path=args.v2_db,
            backup_dir=args.backup_dir,
            run_mode=args.run_mode,
        )
    else:
        result = {"restore_path": str(restore_legacy_backup(backup_path=args.backup_path, restore_path=args.restore_path))}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
