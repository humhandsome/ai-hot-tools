import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from hotspot_v2.jobs import JobQueue, WorkerRuntime
from hotspot_v2.persistence import V2Repository
from hotspot_v2.worker import create_worker


class RetentionWorkflowTests(unittest.TestCase):
    def build_referenced_and_unreferenced_snapshots(
        self,
        repository: V2Repository,
        *,
        observed_at: datetime,
    ):
        repository.create_source("source-a", "Source A", "json", "https://example.com/a.json")
        repository.create_source("source-b", "Source B", "json", "https://example.com/b.json")
        referenced = repository.observe_candidate_signal(
            source_id="source-a",
            external_id="a-1",
            canonical_url="https://example.com/a-1",
            title="Referenced signal",
            excerpt="Referenced evidence.",
            published_at=observed_at,
            observed_at=observed_at,
        )
        unreferenced = repository.observe_candidate_signal(
            source_id="source-b",
            external_id="b-1",
            canonical_url="https://example.com/b-1",
            title="Unreferenced signal",
            excerpt="Unreferenced evidence.",
            published_at=observed_at,
            observed_at=observed_at,
        )
        topic = repository.create_intelligence_topic("Referenced Topic")
        repository.propose_topic_relationship(
            topic_id=topic.topic_id,
            signal_id=referenced.candidate_signal.signal_id,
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
                    "statement": "Referenced evidence.",
                    "evidence_snapshot_ids": [referenced.source_snapshot.snapshot_id],
                }
            ],
            completed_at=observed_at,
        )
        repository.create_research_conclusion(
            research_run_id=run.research_run_id,
            title="Referenced Topic",
            summary="Summary.",
            evidence_snapshot_ids=[referenced.source_snapshot.snapshot_id],
            schema_version="v1",
            facts=[
                {
                    "statement": "Referenced evidence.",
                    "evidence_snapshot_ids": [referenced.source_snapshot.snapshot_id],
                }
            ],
            confidence_level="high",
            suggested_action="Review it.",
        )
        return referenced, unreferenced, topic

    def test_cleanup_retains_referenced_snapshots_and_deletes_old_unreferenced_snapshots(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            old = datetime(2025, 12, 1, 12, 0, tzinfo=timezone.utc)
            referenced, unreferenced, _topic = self.build_referenced_and_unreferenced_snapshots(
                repository,
                observed_at=old,
            )
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="cleanup_retention",
                payload_reference="retention",
                idempotency_key="cleanup:2026-06-13",
                created_at=datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc),
            )
            worker = create_worker(db_path)

            result = worker.run_once(datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc))
            decisions = repository.list_retention_decisions()
            referenced_snapshots = repository.list_source_snapshots(referenced.candidate_signal.signal_id)
            unreferenced_snapshots = repository.list_source_snapshots(unreferenced.candidate_signal.signal_id)

            self.assertEqual(result.status, "completed")
            self.assertEqual(len(referenced_snapshots), 1)
            self.assertEqual(unreferenced_snapshots, [])
            self.assertEqual(decisions[0].action, "retain")
            self.assertEqual(decisions[1].action, "delete")
            self.assertEqual(decisions[0].rule_id, "snapshot_retention_180d")
            self.assertIn("research_conclusion", decisions[0].reference_check)

    def test_cleanup_scrubs_old_raw_llm_payloads_and_deletes_old_operations(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            old = datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc)
            recent = datetime(2026, 6, 12, 12, 0, tzinfo=timezone.utc)
            repository.record_llm_call(
                provider="deepseek",
                model_id="deepseek-v4-flash",
                prompt_version="v1",
                occurred_at=old,
                request_payload={"prompt": "old"},
                response_payload={"answer": "old"},
            )
            repository.record_operation(
                operation_type="collect_source",
                status="completed",
                occurred_at=old,
                details={"created": 1},
            )
            repository.record_operation(
                operation_type="collect_source",
                status="completed",
                occurred_at=recent,
                details={"created": 1},
            )
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="cleanup_retention",
                payload_reference="retention",
                idempotency_key="cleanup:2026-06-13",
                created_at=datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc),
            )
            worker = create_worker(db_path)

            worker.run_once(datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc))
            llm_call = repository.list_llm_calls()[0]
            operations = repository.list_operations()

            self.assertEqual(llm_call.request_payload, {})
            self.assertEqual(llm_call.response_payload, {})
            self.assertEqual(len(operations), 2)
            self.assertEqual(operations[0].occurred_at, recent)
            self.assertEqual(operations[1].operation_type, "cleanup_retention")

    def test_cleanup_deletes_failed_attempt_inputs_after_successful_retry_and_protects_replacement_embeddings(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="representative",
                payload_reference="signal-1",
                idempotency_key="representative:signal-1",
                created_at=datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc),
            )
            calls = []

            def flaky_handler(_job):
                calls.append("called")
                if len(calls) == 1:
                    raise RuntimeError("temporary failure")

            worker = WorkerRuntime(queue, {"representative": flaky_handler})
            worker.run_once(datetime(2026, 5, 1, 12, 1, tzinfo=timezone.utc))
            worker.run_once(datetime(2026, 5, 1, 12, 2, tzinfo=timezone.utc))

            repository.save_embedding(
                owner_type="candidate_signal",
                owner_id=1,
                model_name="fixture-embedding",
                model_version="v1",
                input_hash="hash-v1",
                vector=[0.1, 0.2],
                created_at=datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc),
            )
            repository.save_embedding(
                owner_type="candidate_signal",
                owner_id=1,
                model_name="fixture-embedding",
                model_version="v2",
                input_hash="hash-v2",
                vector=[0.2, 0.3],
                created_at=datetime(2026, 6, 13, 11, 0, tzinfo=timezone.utc),
            )
            repository.save_embedding(
                owner_type="candidate_signal",
                owner_id=2,
                model_name="fixture-embedding",
                model_version="v1",
                input_hash="hash-only",
                vector=[0.1, 0.1],
                created_at=datetime(2026, 5, 1, 12, 0, tzinfo=timezone.utc),
            )

            queue.enqueue(
                job_type="cleanup_retention",
                payload_reference="retention",
                idempotency_key="cleanup:2026-06-13",
                created_at=datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc),
            )
            retention_worker = create_worker(db_path)

            retention_worker.run_once(datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc))
            attempt_inputs = [
                attempt_input
                for attempt_input in repository.list_job_attempt_inputs()
                if attempt_input.payload_reference == "signal-1"
            ]
            owner_one_embeddings = repository.list_embeddings(owner_type="candidate_signal", owner_id=1)
            owner_two_embeddings = repository.list_embeddings(owner_type="candidate_signal", owner_id=2)

            self.assertEqual(len(attempt_inputs), 1)
            self.assertEqual(attempt_inputs[0].attempt_number, 2)
            self.assertEqual(len(owner_one_embeddings), 1)
            self.assertEqual(owner_one_embeddings[0].model_version, "v2")
            self.assertEqual(len(owner_two_embeddings), 1)
            self.assertEqual(owner_two_embeddings[0].model_version, "v1")

    def test_cleanup_can_be_disabled(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            old = datetime(2025, 12, 1, 12, 0, tzinfo=timezone.utc)
            _referenced, unreferenced, _topic = self.build_referenced_and_unreferenced_snapshots(
                repository,
                observed_at=old,
            )
            repository.set_setting("cleanup_enabled", False)
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="cleanup_retention",
                payload_reference="retention",
                idempotency_key="cleanup:2026-06-13",
                created_at=datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc),
            )
            worker = create_worker(db_path)

            result = worker.run_once(datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc))
            operations = repository.list_operations()
            snapshots = repository.list_source_snapshots(unreferenced.candidate_signal.signal_id)

            self.assertEqual(result.status, "completed")
            self.assertEqual(len(snapshots), 1)
            self.assertEqual(operations[0].operation_type, "cleanup_retention")
            self.assertEqual(operations[0].status, "skipped")

    def test_cleanup_retains_identity_history_and_published_deep_dives(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "hotspot-v2.db"
            repository = V2Repository(db_path)
            old = datetime(2025, 12, 1, 12, 0, tzinfo=timezone.utc)
            referenced, _unreferenced, topic = self.build_referenced_and_unreferenced_snapshots(
                repository,
                observed_at=old,
            )
            repository.create_signal_development(
                signal_id=referenced.candidate_signal.signal_id,
                rule_id="material-content-change",
                reason="Changed.",
                occurred_at=old,
                metadata={},
            )
            brief = repository.create_daily_brief(
                briefing_date="2025-12-01",
                created_at=old,
                coverage_note={},
                watchlist_state="configured",
            )
            brief_item = repository.add_daily_brief_item(
                brief_id=brief.brief_id,
                topic_id=topic.topic_id,
                conclusion_id=None,
                section="top_intelligence",
                rank_order=1,
                title="Referenced Topic",
                summary="Summary.",
                evidence_snapshot_ids=[referenced.source_snapshot.snapshot_id],
            )
            repository.add_watchlist_entry("Referenced Topic", "topic", old, topic_id=topic.topic_id)
            repository.record_feedback(
                brief_item_id=brief_item.brief_item_id,
                topic_id=topic.topic_id,
                feedback_type="useful",
                created_at=old,
            )
            repository.create_deep_dive(
                topic_id=topic.topic_id,
                query="Published version",
                status="completed",
                created_at=old,
                provider="fixture",
                model_id="fixture-deep-dive",
                prompt_version="v1",
                evidence_snapshot_ids=[referenced.source_snapshot.snapshot_id],
                report={"title": "Published"},
                completed_at=old,
            )
            queue = JobQueue(db_path)
            queue.enqueue(
                job_type="cleanup_retention",
                payload_reference="retention",
                idempotency_key="cleanup:2026-06-13",
                created_at=datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc),
            )
            worker = create_worker(db_path)

            worker.run_once(datetime(2026, 6, 13, 12, 0, tzinfo=timezone.utc))

            self.assertEqual(len(repository.list_candidate_signals()), 2)
            self.assertEqual(len(repository.list_intelligence_topics()), 1)
            self.assertEqual(len(repository.list_signal_developments(referenced.candidate_signal.signal_id)), 1)
            self.assertEqual(len(repository.list_daily_briefs()), 1)
            self.assertEqual(len(repository.list_watchlist_entries()), 1)
            self.assertEqual(len(repository.list_feedback()), 1)
            self.assertEqual(len(repository.list_deep_dives()), 1)


if __name__ == "__main__":
    unittest.main()
