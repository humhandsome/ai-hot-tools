import json
from datetime import datetime
from typing import Any
from uuid import uuid4

import httpx

from hotspot_v2.collection import SourceCollectionError, collect_source
from hotspot_v2.jobs import JobQueue
from hotspot_v2.persistence import V2Repository, require_utc
from hotspot_v2.research import resolve_secret_reference


class DeepDiveError(Exception):
    pass


class DeepSeekDeepDiveProvider:
    provider_name = "deepseek"

    def generate(
        self,
        request: dict[str, Any],
        *,
        model_id: str,
        prompt_version: str,
        api_key: str,
    ) -> dict[str, Any]:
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
                            "You are an evidence-constrained technical analyst. "
                            "Return valid JSON only and cite only supplied evidence snapshot IDs. "
                            "Write every user-facing text value in Simplified Chinese. Keep JSON "
                            "keys, proper nouns, code, model names, repository names, and URLs unchanged."
                        ),
                    },
                    {
                        "role": "user",
                        "content": build_deep_dive_prompt(
                            request,
                            prompt_version=prompt_version,
                        ),
                    },
                ],
                "response_format": {"type": "json_object"},
            },
            timeout=60.0,
        )
        response.raise_for_status()
        payload = response.json()
        report = json.loads(payload["choices"][0]["message"]["content"])
        usage = payload.get("usage", {})
        report["usage"] = {
            "thinking_mode": "standard",
            "input_tokens": usage.get("prompt_tokens"),
            "output_tokens": usage.get("completion_tokens"),
            "latency_ms": None,
            "estimated_cost_usd": None,
        }
        return report


def read_setting(repository: V2Repository, key: str, default: object) -> object:
    try:
        return repository.get_setting(key)
    except KeyError:
        return default


def enqueue_deep_dive(
    repository: V2Repository,
    queue: JobQueue,
    *,
    topic_id: int,
    query: str,
    now: datetime,
) -> tuple[object, object]:
    require_utc(now, "now")
    provider = str(read_setting(repository, "deep_dive_provider", "fixture"))
    model_id = str(read_setting(repository, "deep_dive_model_id", "fixture-deep-dive"))
    prompt_version = str(read_setting(repository, "deep_dive_prompt_version", "v1"))
    deep_dive = repository.create_deep_dive(
        topic_id=topic_id,
        query=query,
        status="queued",
        created_at=now,
        provider=provider,
        model_id=model_id,
        prompt_version=prompt_version,
    )
    job = queue.enqueue(
        job_type="generate_deep_dive",
        payload_reference=str(deep_dive.deep_dive_id),
        idempotency_key=f"deep-dive:{topic_id}:{uuid4()}",
        created_at=now,
    )
    return deep_dive, job


def run_deep_dive_job(
    repository: V2Repository,
    *,
    deep_dive_id: int,
    now: datetime,
    deep_dive_providers: dict[str, object] | None = None,
    rss_fetchers: dict[str, object] | None = None,
    json_fetchers: dict[str, object] | None = None,
    github_fetchers: dict[str, object] | None = None,
    hackernews_fetchers: dict[str, object] | None = None,
    arxiv_fetchers: dict[str, object] | None = None,
) -> None:
    require_utc(now, "now")
    deep_dive = repository.get_deep_dive(deep_dive_id)
    provider_registry = deep_dive_providers or {}
    provider = provider_registry.get(deep_dive.provider or "")
    if provider is None and deep_dive.provider == "deepseek":
        provider = DeepSeekDeepDiveProvider()
    if provider is None:
        raise DeepDiveError(f"Unsupported deep-dive provider: {deep_dive.provider}")

    topic = next(
        topic for topic in repository.list_intelligence_topics() if topic.topic_id == deep_dive.topic_id
    )
    base_evidence_snapshot_ids = current_topic_evidence_snapshot_ids(repository, topic.topic_id)
    try:
        evidence_snapshot_ids = collect_deep_dive_evidence(
            repository,
            topic_id=topic.topic_id,
            now=now,
            rss_fetchers=rss_fetchers or {},
            json_fetchers=json_fetchers or {},
            github_fetchers=github_fetchers or {},
            hackernews_fetchers=hackernews_fetchers or {},
            arxiv_fetchers=arxiv_fetchers or {},
        )
        request = {
            "topic_id": topic.topic_id,
            "topic_title": topic.title,
            "query": deep_dive.query,
            "evidence_snapshot_ids": base_evidence_snapshot_ids,
            "expanded_evidence_snapshot_ids": evidence_snapshot_ids,
        }
        if isinstance(provider, DeepSeekDeepDiveProvider):
            report = provider.generate(
                request,
                model_id=deep_dive.model_id or "deepseek-chat",
                prompt_version=deep_dive.prompt_version or "v1",
                api_key=resolve_secret_reference(
                    read_setting(repository, "deepseek_secret_reference", None)
                ),
            )
        else:
            report = provider.generate(request)
        repository.update_deep_dive(
            deep_dive_id,
            status="completed",
            evidence_snapshot_ids=base_evidence_snapshot_ids + [
                snapshot_id
                for snapshot_id in evidence_snapshot_ids
                if snapshot_id not in base_evidence_snapshot_ids
            ],
            report=report,
            completed_at=now,
        )
    except Exception as exc:
        repository.update_deep_dive(
            deep_dive_id,
            status="failed",
            evidence_snapshot_ids=base_evidence_snapshot_ids + [
                snapshot_id
                for snapshot_id in locals().get("evidence_snapshot_ids", [])
                if snapshot_id not in base_evidence_snapshot_ids
            ],
            report={},
            completed_at=now,
            last_error=str(exc),
        )
        raise


def collect_deep_dive_evidence(
    repository: V2Repository,
    *,
    topic_id: int,
    now: datetime,
    rss_fetchers: dict[str, object],
    json_fetchers: dict[str, object],
    github_fetchers: dict[str, object],
    hackernews_fetchers: dict[str, object],
    arxiv_fetchers: dict[str, object],
) -> list[int]:
    source_map = read_setting(repository, "deep_dive_sources", {})
    configured = source_map.get(str(topic_id), [])
    retained_snapshot_ids: list[int] = []
    for source_ref in configured:
        source_id = source_ref["source_id"]
        source = repository.get_source(source_id)
        if source.kind not in {"rss", "json", "github", "github_search", "hackernews", "arxiv"}:
            raise DeepDiveError(f"Unsupported deep-dive source kind: {source.kind}")
        before_ids = {
            snapshot.snapshot_id
            for signal in repository.list_candidate_signals()
            for snapshot in repository.list_source_snapshots(signal.signal_id)
        }
        collect_source(
            repository,
            source_id,
            observed_at=now,
            rss_fetch_text=rss_fetchers.get(source_id),
            json_fetch=json_fetchers.get(source_id),
            github_fetch=github_fetchers.get(source_id),
            hackernews_fetch=hackernews_fetchers.get(source_id),
            arxiv_fetch=arxiv_fetchers.get(source_id),
        )
        after_ids = [
            snapshot.snapshot_id
            for signal in repository.list_candidate_signals()
            for snapshot in repository.list_source_snapshots(signal.signal_id)
            if snapshot.snapshot_id not in before_ids
        ]
        retained_snapshot_ids.extend(after_ids)
    if not retained_snapshot_ids:
        research_runs = repository.list_research_runs(topic_id=topic_id)
        if research_runs:
            conclusions = repository.list_research_conclusions(
                research_run_id=research_runs[-1].research_run_id
            )
            if conclusions:
                retained_snapshot_ids.extend(conclusions[-1].evidence_snapshot_ids)
    return retained_snapshot_ids


def current_topic_evidence_snapshot_ids(repository: V2Repository, topic_id: int) -> list[int]:
    research_runs = repository.list_research_runs(topic_id=topic_id)
    if not research_runs:
        return []
    conclusions = repository.list_research_conclusions(
        research_run_id=research_runs[-1].research_run_id
    )
    if conclusions:
        return conclusions[-1].evidence_snapshot_ids
    return []


def build_deep_dive_prompt(request: dict[str, Any], *, prompt_version: str) -> str:
    return json.dumps(
        {
            "prompt_version": prompt_version,
            "output_language": "简体中文",
            "language_requirements": (
                "所有面向用户的文本字段必须使用简体中文；JSON 键名、专有名词、"
                "代码、模型名、仓库名和 URL 保持原样。"
            ),
            "topic_id": request["topic_id"],
            "topic_title": request["topic_title"],
            "analysis_query": request["query"],
            "evidence_snapshot_ids": request["evidence_snapshot_ids"],
            "expanded_evidence_snapshot_ids": request[
                "expanded_evidence_snapshot_ids"
            ],
            "required_response": {
                "title": "string",
                "summary": "string",
                "confirmed_facts": [
                    {
                        "statement": "string",
                        "evidence_snapshot_ids": ["int"],
                    }
                ],
                "inference": ["string"],
                "engineering_judgment": ["string"],
                "risks": ["string"],
                "unresolved_questions": ["string"],
            },
        },
        ensure_ascii=False,
    )
