import json
import math
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import uuid4

import httpx

from hotspot_v2.developments import detect_cross_source_corroboration_developments
from hotspot_v2.jobs import JobQueue
from hotspot_v2.persistence import V2Repository, require_utc


class ResearchError(Exception):
    pass


class ResearchValidationError(ResearchError):
    pass


class SecretResolutionError(ResearchError):
    pass


@dataclass
class ResearchConfig:
    provider: str
    model_id: str
    prompt_version: str
    retry_limit: int
    request_timeout_seconds: float
    max_related_signals: int
    needs_review_priority_threshold: float
    secret_reference: str | None


class DeepSeekResearchProvider:
    provider_name = "deepseek"
    credential_status = "requires_secret"

    def generate(
        self,
        request: dict[str, Any],
        *,
        model_id: str,
        prompt_version: str,
        api_key: str,
        timeout_seconds: float,
    ) -> dict[str, Any]:
        prompt = build_provider_prompt(request, prompt_version=prompt_version)
        response = httpx.post(
            "https://api.deepseek.com/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model_id,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are an evidence-constrained research assistant. "
                            "Return valid JSON only. Write every user-facing text value "
                            "in Simplified Chinese. Keep JSON keys, proper nouns, code, "
                            "model names, repository names, and URLs unchanged."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                "response_format": {"type": "json_object"},
            },
            timeout=httpx.Timeout(timeout_seconds, connect=min(timeout_seconds, 15.0)),
        )
        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"]
        result = json.loads(content)
        usage = payload.get("usage", {})
        result["usage"] = {
            "thinking_mode": "standard",
            "input_tokens": usage.get("prompt_tokens"),
            "output_tokens": usage.get("completion_tokens"),
            "latency_ms": None,
            "estimated_cost_usd": None,
        }
        return result


class FixtureResearchProvider:
    provider_name = "fixture"
    credential_status = "not_required"

    def generate(self, request: dict[str, Any]) -> dict[str, Any]:
        facts = request["deterministic_facts"]
        evidence_snapshot_ids = request["evidence_snapshot_ids"]
        return {
            "relationship_decisions": [
                {
                    "relationship_id": relationship["relationship_id"],
                    "decision": "confirmed",
                    "reason": "The candidate signal is consistent with the topic evidence.",
                }
                for relationship in request["proposed_relationships"]
            ],
            "facts": facts,
            "conclusion": {
                "title": request["topic_title"],
                "summary": (
                    f"Collected evidence supports the topic: {request['topic_title']}."
                ),
                "evidence_snapshot_ids": evidence_snapshot_ids,
                "confidence_level": "medium",
                "suggested_action": "Review the cited evidence and monitor further developments.",
            },
            "usage": {
                "thinking_mode": "deterministic_fixture",
                "input_tokens": 0,
                "output_tokens": 0,
                "latency_ms": 0,
                "estimated_cost_usd": 0,
            },
        }


def load_research_config(repository: V2Repository) -> ResearchConfig:
    return ResearchConfig(
        provider=str(read_setting(repository, "research_provider", "fixture")),
        model_id=str(read_setting(repository, "research_model_id", "deepseek-chat")),
        prompt_version=str(read_setting(repository, "research_prompt_version", "v1")),
        retry_limit=int(read_setting(repository, "research_retry_limit", 2)),
        request_timeout_seconds=float(
            read_setting(repository, "research_request_timeout_seconds", 120)
        ),
        max_related_signals=int(
            read_setting(repository, "research_max_related_signals", 8)
        ),
        needs_review_priority_threshold=float(
            read_setting(repository, "needs_review_priority_threshold", 0.6)
        ),
        secret_reference=read_setting(repository, "deepseek_secret_reference", None),
    )


def read_setting(repository: V2Repository, key: str, default: object) -> object:
    try:
        return repository.get_setting(key)
    except KeyError:
        return default


def get_provider_status(repository: V2Repository) -> dict[str, str]:
    config = load_research_config(repository)
    if config.provider == "deepseek":
        status = "configured"
        try:
            resolve_secret_reference(config.secret_reference)
        except SecretResolutionError:
            status = "missing"
        return {"name": "deepseek", "credential_status": status}
    if config.provider == "fixture":
        return {"name": "fixture", "credential_status": "not_required"}
    return {"name": config.provider, "credential_status": "unknown"}


def enqueue_research_run(
    repository: V2Repository,
    queue: JobQueue,
    *,
    topic_id: int,
    now: datetime,
) -> tuple[object, object]:
    require_utc(now, "now")
    config = load_research_config(repository)
    priority = compute_priority_assessment(
        repository,
        topic_id,
        threshold=config.needs_review_priority_threshold,
        now=now,
    )
    deterministic_facts = build_deterministic_facts(repository, topic_id)
    run = repository.create_research_run(
        topic_id=topic_id,
        status="queued",
        started_at=now,
        provider=config.provider,
        model_id=config.model_id,
        prompt_version=config.prompt_version,
        priority_score=priority["score"],
        priority_threshold=priority["threshold"],
        priority_decision=priority["decision"],
        priority_inputs=priority["inputs"],
        retry_limit=config.retry_limit,
        deterministic_facts=deterministic_facts,
    )
    job = queue.enqueue(
        job_type="research_topic",
        payload_reference=str(run.research_run_id),
        idempotency_key=f"research-topic:{topic_id}:{uuid4()}",
        created_at=now,
    )
    run = repository.update_research_run(run.research_run_id, job_id=job.job_id)
    return run, job


def run_research_job(
    repository: V2Repository,
    *,
    research_run_id: int,
    job_attempt: int,
    now: datetime,
    research_providers: dict[str, object] | None = None,
) -> None:
    require_utc(now, "now")
    run = repository.get_research_run(research_run_id)
    config = load_research_config(repository)
    provider = resolve_provider(config.provider, research_providers or {})
    request = build_research_request(
        repository,
        run.topic_id,
        max_related_signals=config.max_related_signals,
    )
    repository.update_research_run(
        research_run_id,
        status="running",
        llm_attempts=job_attempt,
        last_error=None,
    )
    try:
        response = generate_provider_output(
            provider,
            request,
            config=config,
        )
        usage = response.get("usage", {})
        repository.record_llm_call(
            research_run_id=research_run_id,
            provider=config.provider,
            model_id=config.model_id,
            prompt_version=config.prompt_version,
            thinking_mode=usage.get("thinking_mode"),
            evidence_snapshot_ids=request["evidence_snapshot_ids"],
            input_tokens=usage.get("input_tokens"),
            output_tokens=usage.get("output_tokens"),
            latency_ms=usage.get("latency_ms"),
            retry_index=job_attempt,
            estimated_cost_usd=usage.get("estimated_cost_usd"),
            request_payload=request,
            response_payload=response,
            occurred_at=now,
        )
        validated = validate_research_output(
            repository,
            request,
            response,
        )
        apply_relationship_decisions(repository, validated["relationship_decisions"])
        confirmed_relationship_ids = [
            decision["relationship_id"]
            for decision in validated["relationship_decisions"]
            if decision["decision"] == "confirmed"
        ]
        if confirmed_relationship_ids:
            detect_cross_source_corroboration_developments(
                repository,
                confirmed_relationship_ids,
                minimum_independent_sources=2,
            )
        repository.create_research_conclusion(
            research_run_id=research_run_id,
            title=validated["conclusion"]["title"],
            summary=validated["conclusion"]["summary"],
            evidence_snapshot_ids=validated["conclusion"]["evidence_snapshot_ids"],
            schema_version="v1",
            facts=validated["facts"],
            confidence_level=validated["conclusion"].get("confidence_level"),
            suggested_action=validated["conclusion"].get("suggested_action"),
        )
        repository.update_research_run(
            research_run_id,
            status="completed",
            completed_at=now,
            llm_attempts=job_attempt,
        )
    except Exception as exc:
        repository.update_research_run(
            research_run_id,
            llm_attempts=job_attempt,
            last_error=str(exc),
        )
        if job_attempt < run.retry_limit:
            raise
        final_status = (
            "needs_review"
            if run.priority_decision == "needs_review_candidate"
            else "failed"
        )
        repository.update_research_run(
            research_run_id,
            status=final_status,
            completed_at=now,
            llm_attempts=job_attempt,
            last_error=str(exc),
        )


def build_research_request(
    repository: V2Repository,
    topic_id: int,
    *,
    max_related_signals: int = 8,
) -> dict[str, Any]:
    topic = next(
        topic for topic in repository.list_intelligence_topics() if topic.topic_id == topic_id
    )
    relationships = sorted(
        repository.list_topic_relationships(topic_id=topic_id),
        key=lambda relationship: (
            relationship.review_status not in {"seeded", "confirmed"},
            -relationship.score,
            relationship.relationship_id,
        ),
    )[:max(max_related_signals, 1)]
    evidence_snapshot_ids: list[int] = []
    related_signals: list[dict[str, Any]] = []
    proposed_relationships: list[dict[str, Any]] = []
    for relationship in relationships:
        signal = repository.get_candidate_signal(relationship.signal_id)
        snapshots = repository.list_source_snapshots(signal.signal_id)
        latest_snapshot = snapshots[-1]
        evidence_snapshot_ids.append(latest_snapshot.snapshot_id)
        signal_payload = {
            "signal_id": signal.signal_id,
            "title": signal.title,
            "canonical_url": signal.canonical_url,
            "snapshot_id": latest_snapshot.snapshot_id,
            "excerpt": latest_snapshot.excerpt,
            "relationship_id": relationship.relationship_id,
            "review_status": relationship.review_status,
        }
        related_signals.append(signal_payload)
        if relationship.review_status == "proposed":
            proposed_relationships.append(signal_payload)
    return {
        "topic_id": topic.topic_id,
        "topic_title": topic.title,
        "related_signals": related_signals,
        "proposed_relationships": proposed_relationships,
        "evidence_snapshot_ids": evidence_snapshot_ids,
        "deterministic_facts": build_deterministic_facts(
            repository,
            topic_id,
            relationship_ids={relationship.relationship_id for relationship in relationships},
        ),
    }


def compute_priority_assessment(
    repository: V2Repository,
    topic_id: int,
    *,
    threshold: float,
    now: datetime,
) -> dict[str, Any]:
    require_utc(now, "now")
    relationships = repository.list_topic_relationships(topic_id=topic_id)
    if not relationships:
        score = 0.0
        inputs = {"source_kind": "unknown"}
    else:
        primary_relationship = sorted(
            relationships,
            key=lambda relationship: relationship.relationship_id,
        )[0]
        primary_signal = repository.get_candidate_signal(primary_relationship.signal_id)
        source = repository.get_source(primary_signal.source_id)
        latest_snapshot = repository.list_source_snapshots(primary_signal.signal_id)[-1]
        adoption_signals = latest_snapshot.adoption_signals
        if source.kind == "github_search":
            stars = max(0, int(adoption_signals.get("stars", 0) or 0))
            forks = max(0, int(adoption_signals.get("forks", 0) or 0))
            rank = max(1, int(adoption_signals.get("rank", 10) or 10))
            stars_component = min(math.log10(stars + 1) / 3, 1.0) * 0.5
            forks_component = min(math.log10(forks + 1) / 2.5, 1.0) * 0.2
            rank_component = max(0.0, 1 - ((min(rank, 10) - 1) / 9)) * 0.3
            score = round(
                min(1.0, stars_component + forks_component + rank_component),
                2,
            )
            inputs = {
                "source_kind": source.kind,
                "stars": stars,
                "forks": forks,
                "rank": rank,
                "stars_component": round(stars_component, 2),
                "forks_component": round(forks_component, 2),
                "rank_component": round(rank_component, 2),
            }
        else:
            developments = repository.list_signal_developments(primary_signal.signal_id)
            effective_at = primary_signal.published_at or primary_signal.first_observed_at
            hours_since = max((now - effective_at).total_seconds() / 3600, 0.0)
            freshness_component = 0.3 if hours_since <= 24 else (0.15 if hours_since <= 48 else 0.0)
            development_component = min(0.4, len(developments) * 0.2)
            publication_component = 0.2 if primary_signal.published_at is not None else 0.1
            score = round(
                min(1.0, freshness_component + development_component + publication_component),
                2,
            )
            inputs = {
                "source_kind": source.kind,
                "development_count": len(developments),
                "hours_since_effective_at": round(hours_since, 2),
                "freshness_component": round(freshness_component, 2),
                "development_component": round(development_component, 2),
                "publication_component": round(publication_component, 2),
            }
    decision = (
        "needs_review_candidate"
        if score >= threshold
        else "standard_priority"
    )
    return {
        "score": score,
        "threshold": threshold,
        "decision": decision,
        "inputs": inputs,
    }


def build_deterministic_facts(
    repository: V2Repository,
    topic_id: int,
    *,
    relationship_ids: set[int] | None = None,
) -> list[dict[str, Any]]:
    facts: list[dict[str, Any]] = []
    relationships = repository.list_topic_relationships(topic_id=topic_id)
    for relationship in relationships:
        if relationship_ids is not None and relationship.relationship_id not in relationship_ids:
            continue
        signal = repository.get_candidate_signal(relationship.signal_id)
        snapshot = repository.list_source_snapshots(signal.signal_id)[-1]
        facts.append(
            {
                "statement": snapshot.excerpt or signal.title,
                "evidence_snapshot_ids": [snapshot.snapshot_id],
            }
        )
    return facts


def validate_research_output(
    repository: V2Repository,
    request: dict[str, Any],
    response: dict[str, Any],
) -> dict[str, Any]:
    relationship_decisions = response.get("relationship_decisions") or []
    facts = response.get("facts") or []
    conclusion = response.get("conclusion")
    if not facts:
        raise ResearchValidationError("Research output must include at least one fact.")
    if not conclusion:
        raise ResearchValidationError("Research output must include a conclusion.")
    known_evidence_ids = set(request["evidence_snapshot_ids"])
    known_relationship_ids = {
        relationship["relationship_id"] for relationship in request["proposed_relationships"]
    }
    for decision in relationship_decisions:
        if decision["relationship_id"] not in known_relationship_ids:
            raise ResearchValidationError("Unknown topic relationship decision.")
    validate_evidence_records(facts, known_evidence_ids)
    validate_evidence_records([conclusion], known_evidence_ids)
    return {
        "relationship_decisions": relationship_decisions,
        "facts": facts,
        "conclusion": conclusion,
    }


def validate_evidence_records(
    records: list[dict[str, Any]],
    known_evidence_ids: set[int],
) -> None:
    for record in records:
        evidence_ids = record.get("evidence_snapshot_ids") or []
        if not evidence_ids:
            raise ResearchValidationError("Every fact and conclusion must cite evidence.")
        for evidence_id in evidence_ids:
            if evidence_id not in known_evidence_ids:
                raise ResearchValidationError(f"Unknown evidence snapshot id: {evidence_id}")


def apply_relationship_decisions(
    repository: V2Repository,
    decisions: list[dict[str, Any]],
) -> None:
    for decision in decisions:
        relationship = repository.get_topic_relationship(decision["relationship_id"])
        repository.update_topic_relationship(
            decision["relationship_id"],
            review_status=decision["decision"],
            reason=f"{relationship.reason} Research review: {decision['reason']}",
        )


def resolve_provider(name: str, provider_registry: dict[str, object]) -> object:
    if name in provider_registry:
        return provider_registry[name]
    if name == "fixture":
        return FixtureResearchProvider()
    if name == "deepseek":
        return DeepSeekResearchProvider()
    raise ResearchError(f"Unsupported research provider: {name}")


def generate_provider_output(
    provider: object,
    request: dict[str, Any],
    *,
    config: ResearchConfig,
) -> dict[str, Any]:
    if isinstance(provider, DeepSeekResearchProvider):
        api_key = resolve_secret_reference(config.secret_reference)
        return provider.generate(
            request,
            model_id=config.model_id,
            prompt_version=config.prompt_version,
            api_key=api_key,
            timeout_seconds=config.request_timeout_seconds,
        )
    return provider.generate(request)


def resolve_secret_reference(reference: str | None) -> str:
    if not reference:
        raise SecretResolutionError("Missing secret reference.")
    if reference.startswith("env:"):
        variable_name = reference.split(":", 1)[1]
        value = os.environ.get(variable_name)
        if not value:
            raise SecretResolutionError("Referenced secret is not configured.")
        return value
    if reference.startswith("dotenv:"):
        descriptor = reference.split(":", 1)[1]
        if not descriptor:
            raise SecretResolutionError("Missing dotenv descriptor.")
        try:
            file_path, variable_name = descriptor.rsplit(":", 1)
        except ValueError as exc:
            raise SecretResolutionError(
                "Dotenv references must use dotenv:<path>:<variable_name>."
            ) from exc
        if not file_path:
            raise SecretResolutionError("Missing dotenv file path.")
        if not variable_name:
            raise SecretResolutionError("Missing dotenv variable name.")
        return read_dotenv_secret(file_path, variable_name)
    if reference.startswith("file:"):
        file_path = reference.split(":", 1)[1]
        if not file_path:
            raise SecretResolutionError("Missing secret file path.")
        try:
            with open(file_path, "r", encoding="utf-8") as handle:
                value = handle.read().strip()
        except FileNotFoundError as exc:
            raise SecretResolutionError("Referenced secret file does not exist.") from exc
        if not value:
            raise SecretResolutionError("Referenced secret file is empty.")
        return value
    raise SecretResolutionError("Unsupported secret reference.")


def read_dotenv_secret(file_path: str, variable_name: str) -> str:
    try:
        with open(file_path, "r", encoding="utf-8") as handle:
            for raw_line in handle:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                if key.strip() != variable_name:
                    continue
                normalized = value.strip().strip("'").strip('"')
                if not normalized:
                    raise SecretResolutionError("Referenced dotenv variable is empty.")
                return normalized
    except FileNotFoundError as exc:
        raise SecretResolutionError("Referenced dotenv file does not exist.") from exc
    raise SecretResolutionError("Referenced dotenv variable is not configured.")


def build_provider_prompt(request: dict[str, Any], *, prompt_version: str) -> str:
    return json.dumps(
        {
            "prompt_version": prompt_version,
            "output_language": "简体中文",
            "language_requirements": (
                "所有面向用户的文本字段必须使用简体中文；JSON 键名、专有名词、"
                "代码、模型名、仓库名和 URL 保持原样。"
            ),
            "topic_title": request["topic_title"],
            "related_signals": request["related_signals"],
            "proposed_relationships": request["proposed_relationships"],
            "deterministic_facts": request["deterministic_facts"],
            "summary_requirements": [
                "conclusion.summary 必须是面向每日简报的项目介绍，不要只写一句泛化描述。",
                "摘要应覆盖：项目定位、覆盖范围、适用人群或使用价值。",
                "如果证据能支持，也要点出持续更新、提交机制、筛选质量、局限或风险。",
                "不要使用“定位：”“覆盖范围：”“使用价值：”这类标签，写成一段自然语言。",
                "不要直接堆叠证据原文、README 长句或 Topics 列表。",
                "只使用 related_signals 和 deterministic_facts 中能被证据支持的信息。",
                "建议 70 到 140 个中文字符，信息密度优先，不写营销口号。",
            ],
            "required_response": {
                "relationship_decisions": [
                    {"relationship_id": "int", "decision": "confirmed|rejected", "reason": "string"}
                ],
                "facts": [
                    {"statement": "string", "evidence_snapshot_ids": ["int"]}
                ],
                "conclusion": {
                    "title": "string",
                    "summary": "string",
                    "evidence_snapshot_ids": ["int"],
                    "confidence_level": "string",
                    "suggested_action": "string",
                },
            },
        },
        ensure_ascii=False,
    )
