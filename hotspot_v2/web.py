from typing import Literal
from pathlib import Path
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from pydantic import BaseModel, field_validator

from hotspot_v2.briefs import enqueue_daily_brief
from hotspot_v2.contracts import ErrorBody, ErrorResponse, PaginationMeta, SuccessResponse
from hotspot_v2.deep_dives import enqueue_deep_dive
from hotspot_v2.developments import EligibilityDecision, evaluate_briefing_eligibility
from hotspot_v2.jobs import JobQueue
from hotspot_v2.persistence import CandidateSignal, V2Repository
from hotspot_v2.research import (
    enqueue_research_run,
    get_provider_status,
    resolve_secret_reference,
    SecretResolutionError,
)


class EnqueueJobRequest(BaseModel):
    job_type: str
    payload_reference: str
    idempotency_key: str


class CreateSourceRequest(BaseModel):
    source_id: str
    name: str
    kind: Literal["rss", "json", "github", "github_search", "hackernews", "arxiv"]
    url: str
    secret_reference: str | None = None

    @field_validator("source_id", "name", "url")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Field must not be empty.")
        return trimmed


class UpdateSourceRequest(BaseModel):
    name: str | None = None
    url: str | None = None
    enabled: bool | None = None
    secret_reference: str | None = None

    @field_validator("name", "url")
    @classmethod
    def validate_non_empty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Field must not be empty.")
        return trimmed


class CreateResearchRunRequest(BaseModel):
    topic_id: int


class CreateDailyBriefRequest(BaseModel):
    briefing_date: str


class CreateDeepDiveRequest(BaseModel):
    topic_id: int
    query: str


class CreateWatchlistEntryRequest(BaseModel):
    term: str
    kind: str
    topic_id: int | None = None

    @field_validator("term", "kind")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        trimmed = value.strip()
        if not trimmed:
            raise ValueError("Field must not be empty.")
        return trimmed


class CreateFeedbackRequest(BaseModel):
    brief_item_id: int | None = None
    topic_id: int
    feedback_type: Literal["useful", "not_useful", "read", "read_later", "watchlist"]


class CollectionScheduleConfig(BaseModel):
    source_id: str
    enabled: bool
    run_at: str

    @field_validator("run_at")
    @classmethod
    def validate_run_at(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) != 5 or trimmed[2] != ":":
            raise ValueError("run_at must use HH:MM format.")
        return trimmed


class BriefScheduleConfig(BaseModel):
    enabled: bool
    run_at: str

    @field_validator("run_at")
    @classmethod
    def validate_run_at(cls, value: str) -> str:
        trimmed = value.strip()
        if len(trimmed) != 5 or trimmed[2] != ":":
            raise ValueError("run_at must use HH:MM format.")
        return trimmed


class UpdateSettingsRequest(BaseModel):
    briefing_window_hours: int | None = None
    research_model_id: str | None = None
    deep_dive_provider: Literal["fixture", "deepseek"] | None = None
    deep_dive_model_id: str | None = None
    brief_min_evidence_strength: float | None = None
    brief_min_practical_impact: float | None = None
    collection_schedules: list[CollectionScheduleConfig] | None = None
    brief_schedule: BriefScheduleConfig | None = None
    github_search_auto_research: bool | None = None
    deepseek_secret_reference: str | None = None


def serialize_eligibility(
    decision: EligibilityDecision, *, window_hours: int
) -> dict[str, object]:
    payload = decision.model_dump(mode="json")
    payload["window_hours"] = window_hours
    return payload


def serialize_candidate_signal_detail(
    repository: V2Repository,
    signal: CandidateSignal,
    *,
    now: datetime,
    window_hours: int,
) -> dict[str, object]:
    eligibility = evaluate_briefing_eligibility(
        repository,
        signal.signal_id,
        now=now,
        window_hours=window_hours,
    )
    developments = repository.list_signal_developments(signal.signal_id)
    payload = signal.model_dump(mode="json")
    payload["eligibility"] = serialize_eligibility(
        eligibility,
        window_hours=window_hours,
    )
    payload["developments"] = [
        development.model_dump(mode="json") for development in developments
    ]
    snapshots = repository.list_source_snapshots(signal.signal_id)
    payload["latest_snapshot"] = (
        snapshots[-1].model_dump(mode="json") if snapshots else None
    )
    return payload


def serialize_topic_relationship(
    repository: V2Repository,
    relationship,
) -> dict[str, object]:
    signal = repository.get_candidate_signal(relationship.signal_id)
    snapshots = repository.list_source_snapshots(signal.signal_id)
    latest_snapshot = snapshots[-1] if snapshots else None
    payload = relationship.model_dump(mode="json")
    payload["signal"] = {
        "signal_id": signal.signal_id,
        "source_id": signal.source_id,
        "title": signal.title,
        "canonical_url": signal.canonical_url,
        "evidence_url": signal.evidence_url,
        "latest_snapshot": (
            {
                "observed_at": latest_snapshot.observed_at.isoformat(),
                "excerpt": latest_snapshot.excerpt,
                "adoption_signals": latest_snapshot.adoption_signals,
            }
            if latest_snapshot is not None
            else None
        ),
    }
    return payload


def serialize_intelligence_topic(repository: V2Repository, topic) -> dict[str, object]:
    payload = topic.model_dump(mode="json")
    payload["relationships"] = [
        serialize_topic_relationship(repository, relationship)
        for relationship in repository.list_topic_relationships(topic_id=topic.topic_id)
    ]
    research_runs = repository.list_research_runs(topic_id=topic.topic_id)
    latest_run = research_runs[-1] if research_runs else None
    payload["research_status"] = latest_run.status if latest_run is not None else "not_started"
    payload["latest_conclusion"] = (
        serialize_research_conclusion(
            repository.list_research_conclusions(research_run_id=latest_run.research_run_id)[-1]
        )
        if latest_run is not None
        and latest_run.status == "completed"
        and repository.list_research_conclusions(research_run_id=latest_run.research_run_id)
        else None
    )
    payload["latest_research"] = (
        serialize_research_run(repository, latest_run)
        if latest_run is not None
        else None
    )
    return payload


def serialize_research_conclusion(conclusion) -> dict[str, object]:
    return conclusion.model_dump(mode="json")


def serialize_research_run(repository: V2Repository, run) -> dict[str, object]:
    topic = next(
        topic for topic in repository.list_intelligence_topics() if topic.topic_id == run.topic_id
    )
    conclusions = repository.list_research_conclusions(research_run_id=run.research_run_id)
    payload = run.model_dump(mode="json")
    payload["topic_title"] = topic.title
    payload["priority"] = {
        "score": run.priority_score,
        "threshold": run.priority_threshold,
        "decision": run.priority_decision,
        "inputs": run.priority_inputs,
    }
    payload["conclusion"] = (
        serialize_research_conclusion(conclusions[-1]) if conclusions else None
    )
    payload["llm_calls"] = [
        call.model_dump(mode="json")
        for call in repository.list_llm_calls(research_run_id=run.research_run_id)
    ]
    return payload


def serialize_daily_brief_item(repository: V2Repository, item) -> dict[str, object]:
    payload = item.model_dump(mode="json")
    payload["project_url"] = None
    for relationship in repository.list_topic_relationships(topic_id=item.topic_id):
        try:
            signal = repository.get_candidate_signal(relationship.signal_id)
        except KeyError:
            continue
        project_url = signal.canonical_url.strip()
        if project_url:
            payload["project_url"] = project_url
            break
    return payload


def serialize_daily_brief(repository: V2Repository, brief) -> dict[str, object]:
    items = repository.list_daily_brief_items(brief.brief_id)
    top_intelligence = [
        serialize_daily_brief_item(repository, item)
        for item in items
        if item.section == "top_intelligence"
    ]
    needs_review = [
        serialize_daily_brief_item(repository, item)
        for item in items
        if item.section == "needs_review"
    ]
    watchlist_developments = [
        serialize_daily_brief_item(repository, item)
        for item in items
        if item.section == "watchlist_developments"
    ]
    payload = brief.model_dump(mode="json")
    payload["sections"] = {
        "top_intelligence": top_intelligence,
        "watchlist_developments": {
            "state": brief.watchlist_state,
            "items": watchlist_developments,
        },
        "needs_review": needs_review,
    }
    payload["coverage_note"] = brief.coverage_note
    return payload


def serialize_source(source) -> dict[str, object]:
    payload = source.model_dump(mode="json")
    secret_status = "not_configured"
    if source.secret_reference:
        try:
            resolve_secret_reference(source.secret_reference)
            secret_status = "configured"
        except SecretResolutionError:
            secret_status = "missing"
    payload.pop("secret_reference", None)
    payload["secret_status"] = secret_status
    return payload


def serialize_deep_dive(deep_dive) -> dict[str, object]:
    return deep_dive.model_dump(mode="json")


def serialize_watchlist_entry(entry) -> dict[str, object]:
    return entry.model_dump(mode="json")


def serialize_feedback(feedback) -> dict[str, object]:
    return feedback.model_dump(mode="json")


def read_setting(repository: V2Repository, key: str, default: object) -> object:
    try:
        return repository.get_setting(key)
    except KeyError:
        return default


def serialize_settings(repository: V2Repository) -> dict[str, object]:
    deepseek_reference = read_setting(repository, "deepseek_secret_reference", None)
    deepseek_status = "not_configured"
    if deepseek_reference:
        try:
            resolve_secret_reference(str(deepseek_reference))
            deepseek_status = "configured"
        except SecretResolutionError:
            deepseek_status = "missing"
    return {
        "briefing_window_hours": int(read_setting(repository, "briefing_window_hours", 48)),
        "research_model_id": str(read_setting(repository, "research_model_id", "deepseek-chat")),
        "deep_dive_provider": str(read_setting(repository, "deep_dive_provider", "fixture")),
        "deep_dive_model_id": str(read_setting(repository, "deep_dive_model_id", "fixture-deep-dive")),
        "brief_min_evidence_strength": float(read_setting(repository, "brief_min_evidence_strength", 0.2)),
        "brief_min_practical_impact": float(read_setting(repository, "brief_min_practical_impact", 0.2)),
        "collection_schedules": list(read_setting(repository, "collection_schedules", [])),
        "brief_schedule": dict(read_setting(repository, "brief_schedule", {"enabled": False, "run_at": "09:30"})),
        "github_search_auto_research": bool(
            read_setting(repository, "github_search_auto_research", False)
        ),
        "required_secrets": [
            {
                "name": "deepseek",
                "reference_name": deepseek_reference,
                "status": deepseek_status,
            }
        ],
    }


def serialize_operations_summary(repository: V2Repository) -> dict[str, object]:
    operations = repository.list_operations()
    collection_changes = {"created": 0, "changed": 0, "unchanged": 0}
    for operation in operations:
        if operation.operation_type == "collect_source" and operation.status == "completed":
            collection_changes["created"] += int(operation.details.get("created", 0))
            collection_changes["changed"] += int(operation.details.get("changed", 0))
            collection_changes["unchanged"] += int(operation.details.get("unchanged", 0))
    development_total = sum(
        len(repository.list_signal_developments(signal.signal_id))
        for signal in repository.list_candidate_signals()
    )
    research_runs = repository.list_research_runs()
    llm_calls = repository.list_llm_calls()
    jobs = job_queue_snapshot(repository.db_path)
    return {
        "collection_changes": collection_changes,
        "developments": {"total": development_total},
        "research_coverage": {
            "completed": len([run for run in research_runs if run.status == "completed"]),
            "needs_review": len([run for run in research_runs if run.status == "needs_review"]),
            "failed": len([run for run in research_runs if run.status == "failed"]),
        },
        "job_retries": {
            "retried_jobs": len([job for job in jobs if job.attempts > 1]),
        },
        "model_usage": {
            "total_estimated_cost_usd": round(
                sum(call.estimated_cost_usd or 0.0 for call in llm_calls),
                4,
            ),
        },
        "retention_runs": {
            "completed": len(
                [
                    operation
                    for operation in operations
                    if operation.operation_type == "cleanup_retention"
                    and operation.status == "completed"
                ]
            ),
            "skipped": len(
                [
                    operation
                    for operation in operations
                    if operation.operation_type == "cleanup_retention"
                    and operation.status == "skipped"
                ]
            ),
        },
        "failures": {
            "count": len([operation for operation in operations if operation.status == "failed"]),
        },
    }


def job_queue_snapshot(db_path: str | Path):
    from hotspot_v2.jobs import JobQueue

    return JobQueue(db_path).list_jobs()


def create_app(db_path: str | Path = "var/hotspot-v2.db") -> FastAPI:
    app = FastAPI(title="Operational Intelligence Loop")
    job_queue = JobQueue(db_path)
    repository = V2Repository(db_path)

    @app.exception_handler(StarletteHTTPException)
    async def application_error_handler(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        if exc.status_code == 404:
            error = ErrorResponse(
                error=ErrorBody(
                    code="not_found",
                    message="The requested resource does not exist.",
                )
            )
            return JSONResponse(status_code=404, content=error.model_dump())
        error = ErrorResponse(
            error=ErrorBody(code="application_error", message=str(exc.detail))
        )
        return JSONResponse(status_code=exc.status_code, content=error.model_dump())

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "field": ".".join(str(part) for part in error["loc"]),
                "message": error["msg"],
            }
            for error in exc.errors()
        ]
        error = ErrorResponse(
            error=ErrorBody(
                code="validation_error",
                message="The request is invalid.",
                details=details,
            )
        )
        return JSONResponse(status_code=422, content=error.model_dump())

    @app.get("/api/v1/health", response_model=SuccessResponse)
    def health(mode: Literal["live", "ready"] = "live") -> SuccessResponse:
        return SuccessResponse(
            data={
                "service": "operational-intelligence-loop",
                "status": "ok",
            }
        )

    @app.get("/api/v1/health/components", response_model=SuccessResponse)
    def health_components(
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=100),
    ) -> SuccessResponse:
        components = [{"name": "web"}, {"name": "worker"}, {"name": "scheduler"}]
        start = (page - 1) * page_size
        total_items = len(components)
        total_pages = (total_items + page_size - 1) // page_size
        return SuccessResponse(
            data=components[start : start + page_size],
            meta={
                "pagination": PaginationMeta(
                    page=page,
                    page_size=page_size,
                    total_items=total_items,
                    total_pages=total_pages,
                ).model_dump()
            },
        )

    @app.post("/api/v1/jobs", response_model=SuccessResponse, status_code=202)
    def enqueue_job(request: EnqueueJobRequest) -> SuccessResponse:
        job = job_queue.enqueue(
            job_type=request.job_type,
            payload_reference=request.payload_reference,
            idempotency_key=request.idempotency_key,
            created_at=datetime.now(timezone.utc),
        )
        return SuccessResponse(data=job.model_dump(mode="json"))

    @app.get("/api/v1/jobs/{job_id}", response_model=SuccessResponse)
    def get_job(job_id: int) -> SuccessResponse:
        try:
            job = job_queue.get_job(job_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Job not found.") from exc
        return SuccessResponse(data=job.model_dump(mode="json"))

    @app.get("/api/v1/jobs", response_model=SuccessResponse)
    def list_jobs(
        page: int = Query(default=1, ge=1),
        page_size: int = Query(default=20, ge=1, le=100),
    ) -> SuccessResponse:
        jobs = job_queue.list_jobs()
        start = (page - 1) * page_size
        total_items = len(jobs)
        total_pages = (total_items + page_size - 1) // page_size
        return SuccessResponse(
            data=[
                job.model_dump(mode="json")
                for job in jobs[start : start + page_size]
            ],
            meta={
                "pagination": PaginationMeta(
                    page=page,
                    page_size=page_size,
                    total_items=total_items,
                    total_pages=total_pages,
                ).model_dump()
            },
        )

    @app.post("/api/v1/sources", response_model=SuccessResponse, status_code=201)
    def create_source(request: CreateSourceRequest) -> SuccessResponse:
        source = repository.create_source(
            source_id=request.source_id,
            name=request.name,
            kind=request.kind,
            url=request.url,
            secret_reference=request.secret_reference,
        )
        return SuccessResponse(data=serialize_source(source))

    @app.get("/api/v1/sources", response_model=SuccessResponse)
    def list_sources() -> SuccessResponse:
        return SuccessResponse(
            data=[serialize_source(source) for source in repository.list_sources()]
        )

    @app.patch("/api/v1/sources/{source_id}", response_model=SuccessResponse)
    def update_source(source_id: str, request: UpdateSourceRequest) -> SuccessResponse:
        try:
            source = repository.update_source(
                source_id,
                name=request.name,
                url=request.url,
                enabled=request.enabled,
                secret_reference=request.secret_reference,
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Source not found.") from exc
        return SuccessResponse(data=serialize_source(source))

    @app.delete("/api/v1/sources/{source_id}", response_model=SuccessResponse)
    def delete_source(source_id: str, force: bool = False) -> SuccessResponse:
        try:
            deleted_counts = (
                repository.force_delete_source(source_id)
                if force
                else None
            )
            if not force:
                repository.delete_source(source_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Source not found.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        collection_schedules = list(
            read_setting(repository, "collection_schedules", [])
        )
        filtered_collection_schedules = [
            schedule
            for schedule in collection_schedules
            if schedule.get("source_id") != source_id
        ]
        if filtered_collection_schedules != collection_schedules:
            repository.set_setting(
                "collection_schedules",
                filtered_collection_schedules,
            )
        deep_dive_sources = dict(read_setting(repository, "deep_dive_sources", {}))
        changed = False
        for topic_id, source_refs in list(deep_dive_sources.items()):
            filtered_source_refs = [
                source_ref
                for source_ref in source_refs
                if source_ref.get("source_id") != source_id
            ]
            if filtered_source_refs != source_refs:
                changed = True
                if filtered_source_refs:
                    deep_dive_sources[topic_id] = filtered_source_refs
                else:
                    deep_dive_sources.pop(topic_id, None)
        if changed:
            repository.set_setting("deep_dive_sources", deep_dive_sources)
        return SuccessResponse(
            data={
                "source_id": source_id,
                "deleted": True,
                "forced": force,
                "deleted_counts": deleted_counts or {},
            }
        )

    @app.post(
        "/api/v1/sources/{source_id}/collect",
        response_model=SuccessResponse,
        status_code=202,
    )
    def collect_source(source_id: str) -> SuccessResponse:
        try:
            source = repository.get_source(source_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Source not found.") from exc
        if not source.enabled:
            raise HTTPException(status_code=409, detail="Source is disabled.")
        job = job_queue.enqueue(
            job_type="collect_source",
            payload_reference=source_id,
            idempotency_key=f"manual-collect:{source_id}:{uuid4()}",
            created_at=datetime.now(timezone.utc),
        )
        return SuccessResponse(data=job.model_dump(mode="json"))

    @app.get("/api/v1/candidate-signals", response_model=SuccessResponse)
    def list_candidate_signals() -> SuccessResponse:
        return SuccessResponse(
            data=[
                signal.model_dump(mode="json")
                for signal in repository.list_candidate_signals()
            ]
        )

    @app.get("/api/v1/candidate-signals/{signal_id}", response_model=SuccessResponse)
    def get_candidate_signal(
        signal_id: int,
        now: datetime | None = None,
        window_hours: int = Query(default=48, ge=1, le=168),
    ) -> SuccessResponse:
        try:
            signal = repository.get_candidate_signal(signal_id)
        except KeyError as exc:
            raise HTTPException(
                status_code=404,
                detail="Candidate Signal not found.",
            ) from exc
        effective_now = (
            datetime.now(timezone.utc)
            if now is None
            else now.astimezone(timezone.utc)
        )
        return SuccessResponse(
            data=serialize_candidate_signal_detail(
                repository,
                signal,
                now=effective_now,
                window_hours=window_hours,
            )
        )

    @app.get("/api/v1/intelligence-topics", response_model=SuccessResponse)
    def list_intelligence_topics() -> SuccessResponse:
        return SuccessResponse(
            data=[
                serialize_intelligence_topic(repository, topic)
                for topic in repository.list_intelligence_topics()
            ]
        )

    @app.delete("/api/v1/intelligence-topics/{topic_id}", response_model=SuccessResponse)
    def delete_intelligence_topic(topic_id: int) -> SuccessResponse:
        try:
            deleted_counts = repository.delete_intelligence_topic(topic_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Intelligence Topic not found.") from exc
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        deep_dive_sources = dict(read_setting(repository, "deep_dive_sources", {}))
        if deep_dive_sources.pop(str(topic_id), None) is not None:
            repository.set_setting("deep_dive_sources", deep_dive_sources)
        return SuccessResponse(
            data={
                "topic_id": topic_id,
                "deleted": True,
                "deleted_counts": deleted_counts,
            }
        )

    @app.post("/api/v1/research-runs", response_model=SuccessResponse, status_code=202)
    def create_research_run(request: CreateResearchRunRequest) -> SuccessResponse:
        run, job = enqueue_research_run(
            repository,
            job_queue,
            topic_id=request.topic_id,
            now=datetime.now(timezone.utc),
        )
        return SuccessResponse(
            data={
                "research_run_id": run.research_run_id,
                "job_id": job.job_id,
            }
        )

    @app.get("/api/v1/research-runs", response_model=SuccessResponse)
    def list_research_runs() -> SuccessResponse:
        return SuccessResponse(
            data=[
                serialize_research_run(repository, run)
                for run in repository.list_research_runs()
            ],
            meta={"provider": get_provider_status(repository)},
        )

    @app.post("/api/v1/daily-briefs", response_model=SuccessResponse, status_code=202)
    def create_daily_brief(request: CreateDailyBriefRequest) -> SuccessResponse:
        job = enqueue_daily_brief(
            repository,
            job_queue,
            briefing_date=request.briefing_date,
            now=datetime.now(timezone.utc),
        )
        return SuccessResponse(data={"job_id": job.job_id})

    @app.get("/api/v1/daily-briefs", response_model=SuccessResponse)
    def list_daily_briefs() -> SuccessResponse:
        return SuccessResponse(
            data=[
                serialize_daily_brief(repository, brief)
                for brief in repository.list_daily_briefs()
            ]
        )

    @app.delete("/api/v1/daily-briefs/{brief_id}", response_model=SuccessResponse)
    def delete_daily_brief(brief_id: int) -> SuccessResponse:
        try:
            deleted_counts = repository.delete_daily_brief(brief_id)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="Daily Brief not found.") from exc
        return SuccessResponse(
            data={
                "brief_id": brief_id,
                "deleted": True,
                "deleted_counts": deleted_counts,
            }
        )

    @app.post("/api/v1/deep-dives", response_model=SuccessResponse, status_code=202)
    def create_deep_dive(request: CreateDeepDiveRequest) -> SuccessResponse:
        deep_dive, job = enqueue_deep_dive(
            repository,
            job_queue,
            topic_id=request.topic_id,
            query=request.query,
            now=datetime.now(timezone.utc),
        )
        return SuccessResponse(
            data={"deep_dive_id": deep_dive.deep_dive_id, "job_id": job.job_id}
        )

    @app.get("/api/v1/deep-dives", response_model=SuccessResponse)
    def list_deep_dives() -> SuccessResponse:
        return SuccessResponse(
            data=[serialize_deep_dive(deep_dive) for deep_dive in repository.list_deep_dives()]
        )

    @app.get("/api/v1/settings", response_model=SuccessResponse)
    def get_settings() -> SuccessResponse:
        return SuccessResponse(data=serialize_settings(repository))

    @app.patch("/api/v1/settings", response_model=SuccessResponse)
    def update_settings(request: UpdateSettingsRequest) -> SuccessResponse:
        if request.briefing_window_hours is not None:
            repository.set_setting("briefing_window_hours", request.briefing_window_hours)
        if request.research_model_id is not None:
            repository.set_setting("research_model_id", request.research_model_id)
        if request.deep_dive_provider is not None:
            repository.set_setting("deep_dive_provider", request.deep_dive_provider)
        if request.deep_dive_model_id is not None:
            repository.set_setting("deep_dive_model_id", request.deep_dive_model_id)
        if request.brief_min_evidence_strength is not None:
            repository.set_setting("brief_min_evidence_strength", request.brief_min_evidence_strength)
        if request.brief_min_practical_impact is not None:
            repository.set_setting("brief_min_practical_impact", request.brief_min_practical_impact)
        if request.collection_schedules is not None:
            repository.set_setting(
                "collection_schedules",
                [schedule.model_dump(mode="json") for schedule in request.collection_schedules],
            )
        if request.brief_schedule is not None:
            repository.set_setting("brief_schedule", request.brief_schedule.model_dump(mode="json"))
        if request.github_search_auto_research is not None:
            repository.set_setting(
                "github_search_auto_research",
                request.github_search_auto_research,
            )
        if request.deepseek_secret_reference is not None:
            repository.set_setting("deepseek_secret_reference", request.deepseek_secret_reference)
        return SuccessResponse(data=serialize_settings(repository))

    @app.post("/api/v1/watchlist", response_model=SuccessResponse, status_code=201)
    def create_watchlist_entry(request: CreateWatchlistEntryRequest) -> SuccessResponse:
        entry = repository.add_watchlist_entry(
            request.term,
            request.kind,
            datetime.now(timezone.utc),
            topic_id=request.topic_id,
        )
        return SuccessResponse(data=serialize_watchlist_entry(entry))

    @app.get("/api/v1/watchlist", response_model=SuccessResponse)
    def list_watchlist() -> SuccessResponse:
        return SuccessResponse(
            data=[
                serialize_watchlist_entry(entry)
                for entry in repository.list_watchlist_entries()
            ]
        )

    @app.post("/api/v1/feedback", response_model=SuccessResponse, status_code=201)
    def create_feedback(request: CreateFeedbackRequest) -> SuccessResponse:
        feedback = repository.record_feedback(
            brief_item_id=request.brief_item_id,
            topic_id=request.topic_id,
            feedback_type=request.feedback_type,
            created_at=datetime.now(timezone.utc),
        )
        if request.feedback_type == "watchlist":
            topic = next(
                topic
                for topic in repository.list_intelligence_topics()
                if topic.topic_id == request.topic_id
            )
            repository.add_watchlist_entry(
                topic.title,
                "topic",
                datetime.now(timezone.utc),
                topic_id=topic.topic_id,
            )
        return SuccessResponse(data=serialize_feedback(feedback))

    @app.get("/api/v1/feedback", response_model=SuccessResponse)
    def list_feedback() -> SuccessResponse:
        return SuccessResponse(
            data=[
                serialize_feedback(feedback)
                for feedback in repository.list_feedback()
            ]
        )

    @app.get("/api/v1/operations", response_model=SuccessResponse)
    def list_operations() -> SuccessResponse:
        return SuccessResponse(
            data=[
                operation.model_dump(mode="json")
                for operation in repository.list_operations()
            ],
            meta={"summary": serialize_operations_summary(repository)},
        )

    frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
    if frontend_dist.exists():
        app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

    return app


app = create_app()
