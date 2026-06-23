from collections import defaultdict
from datetime import datetime, timedelta

from hotspot_v2.persistence import V2Repository, require_utc


def run_cleanup_retention(repository: V2Repository, *, now: datetime) -> None:
    require_utc(now, "now")
    if not bool(read_setting(repository, "cleanup_enabled", True)):
        repository.record_operation(
            operation_type="cleanup_retention",
            status="skipped",
            occurred_at=now,
            details={"reason": "disabled"},
        )
        return

    snapshot_cutoff = now - timedelta(
        days=int(read_setting(repository, "snapshot_retention_days", 180))
    )
    raw_cutoff = now - timedelta(
        days=int(read_setting(repository, "raw_retention_days", 30))
    )

    retained = 0
    deleted = 0
    referenced_snapshot_ids = referenced_snapshot_id_set(repository)
    for signal in repository.list_candidate_signals():
        for snapshot in list(repository.list_source_snapshots(signal.signal_id)):
            if snapshot.observed_at > snapshot_cutoff:
                continue
            if snapshot.snapshot_id in referenced_snapshot_ids:
                retained += 1
                repository.record_retention_decision(
                    owner_type="source_snapshot",
                    owner_id=snapshot.snapshot_id,
                    action="retain",
                    rule_id="snapshot_retention_180d",
                    reference_check="referenced_by_research_conclusion",
                    decided_at=now,
                )
            else:
                deleted += 1
                repository.delete_source_snapshot(snapshot.snapshot_id)
                repository.record_retention_decision(
                    owner_type="source_snapshot",
                    owner_id=snapshot.snapshot_id,
                    action="delete",
                    rule_id="snapshot_retention_180d",
                    reference_check="unreferenced",
                    decided_at=now,
                )

    scrubbed_llm_calls = 0
    for llm_call in repository.list_llm_calls():
        if llm_call.occurred_at <= raw_cutoff and (llm_call.request_payload or llm_call.response_payload):
            repository.scrub_llm_call_payloads(llm_call.llm_call_id)
            scrubbed_llm_calls += 1
            repository.record_retention_decision(
                owner_type="llm_call_payload",
                owner_id=llm_call.llm_call_id,
                action="delete",
                rule_id="raw_payload_retention_30d",
                reference_check="expired_raw_payload",
                decided_at=now,
            )

    removed_attempt_inputs = 0
    completed_jobs = {job.job_id: job for job in repository_job_list(repository)}
    for attempt_input in list(repository.list_job_attempt_inputs()):
        job = completed_jobs.get(attempt_input.job_id)
        if job is None or job.status != "completed":
            continue
        if attempt_input.attempt_number >= job.attempts:
            continue
        if attempt_input.created_at > raw_cutoff:
            continue
        repository.delete_job_attempt_input(attempt_input.attempt_input_id)
        removed_attempt_inputs += 1
        repository.record_retention_decision(
            owner_type="job_attempt_input",
            owner_id=attempt_input.attempt_input_id,
            action="delete",
            rule_id="failed_job_input_retention_30d",
            reference_check="successful_retry",
            decided_at=now,
        )

    removed_old_embeddings = 0
    grouped: dict[tuple[str, int, str], list] = defaultdict(list)
    for embedding in repository.list_embeddings_for_cleanup():
        grouped[(embedding.owner_type, embedding.owner_id, embedding.model_name)].append(embedding)
    for group in grouped.values():
        versions = {embedding.model_version for embedding in group}
        if len(versions) < 2:
            continue
        latest = sorted(
            group,
            key=lambda embedding: (
                embedding.created_at or datetime.min.replace(tzinfo=now.tzinfo),
                embedding.embedding_id,
            ),
        )[-1]
        for embedding in group:
            if embedding.embedding_id == latest.embedding_id:
                continue
            repository.delete_embedding(embedding.embedding_id)
            removed_old_embeddings += 1
            repository.record_retention_decision(
                owner_type="embedding",
                owner_id=embedding.embedding_id,
                action="delete",
                rule_id="embedding_replacement_cleanup",
                reference_check="replacement_version_rebuild_completed",
                decided_at=now,
            )

    deleted_operations = 0
    for operation in list(repository.list_operations()):
        if operation.occurred_at <= raw_cutoff:
            repository.delete_operation(operation.operation_id)
            deleted_operations += 1

    repository.record_operation(
        operation_type="cleanup_retention",
        status="completed",
        occurred_at=now,
        details={
            "retained_snapshots": retained,
            "deleted_snapshots": deleted,
            "scrubbed_llm_calls": scrubbed_llm_calls,
            "removed_attempt_inputs": removed_attempt_inputs,
            "removed_old_embeddings": removed_old_embeddings,
            "deleted_operations": deleted_operations,
        },
    )


def read_setting(repository: V2Repository, key: str, default: object) -> object:
    try:
        return repository.get_setting(key)
    except KeyError:
        return default


def referenced_snapshot_id_set(repository: V2Repository) -> set[int]:
    referenced: set[int] = set()
    for research_run in repository.list_research_runs():
        for conclusion in repository.list_research_conclusions(research_run_id=research_run.research_run_id):
            referenced.update(conclusion.evidence_snapshot_ids)
        for fact in research_run.deterministic_facts:
            referenced.update(fact.get("evidence_snapshot_ids", []))
    for brief in repository.list_daily_briefs():
        for item in repository.list_daily_brief_items(brief.brief_id):
            referenced.update(item.evidence_snapshot_ids)
            for fact in item.facts:
                referenced.update(fact.get("evidence_snapshot_ids", []))
    for deep_dive in repository.list_deep_dives():
        referenced.update(deep_dive.evidence_snapshot_ids)
        for fact in deep_dive.report.get("confirmed_facts", []):
            referenced.update(fact.get("evidence_snapshot_ids", []))
    return referenced


def repository_job_list(repository: V2Repository):
    from hotspot_v2.jobs import JobQueue

    return JobQueue(repository.db_path).list_jobs()
