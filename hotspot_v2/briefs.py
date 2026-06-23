from datetime import datetime
from uuid import uuid4

from hotspot_v2.developments import evaluate_briefing_eligibility
from hotspot_v2.jobs import JobQueue
from hotspot_v2.persistence import V2Repository, require_utc


def read_setting(repository: V2Repository, key: str, default: object) -> object:
    try:
        return repository.get_setting(key)
    except KeyError:
        return default


def enqueue_daily_brief(
    repository: V2Repository,
    queue: JobQueue,
    *,
    briefing_date: str,
    now: datetime,
):
    require_utc(now, "now")
    job = queue.enqueue(
        job_type="generate_daily_brief",
        payload_reference=briefing_date,
        idempotency_key=f"daily-brief:{briefing_date}:{uuid4()}",
        created_at=now,
    )
    return job


def generate_daily_brief(
    repository: V2Repository,
    *,
    briefing_date: str,
    now: datetime,
):
    require_utc(now, "now")
    evidence_threshold = float(read_setting(repository, "brief_min_evidence_strength", 0.2))
    practical_threshold = float(read_setting(repository, "brief_min_practical_impact", 0.2))
    needs_review_limit = int(read_setting(repository, "brief_needs_review_limit", 3))
    window_hours = int(read_setting(repository, "briefing_window_hours", 48))
    watchlist_max_boost = float(read_setting(repository, "watchlist_max_boost", 0.5))
    feedback_max_effect = float(read_setting(repository, "feedback_max_effect", 0.5))
    interest_profile_max_boost = float(read_setting(repository, "interest_profile_max_boost", 0.35))
    exploration_capacity = int(read_setting(repository, "exploration_capacity", 0))
    exploration_base_rank_threshold = float(
        read_setting(repository, "exploration_base_rank_threshold", 3.0)
    )
    interest_profile_terms = [
        str(term).strip().lower()
        for term in read_setting(
            repository,
            "interest_profile_terms",
            ["agent", "rag", "llm", "model", "api", "tool", "paper"],
        )
        if str(term).strip()
    ]
    watchlist_entries = repository.list_watchlist_entries()
    watchlist_terms = [entry.term.lower() for entry in watchlist_entries]
    feedback_adjustments = build_feedback_adjustments(
        repository,
        max_effect=feedback_max_effect,
    )

    topic_snapshots = [
        build_topic_snapshot(repository, topic.topic_id, now=now, window_hours=window_hours)
        for topic in repository.list_intelligence_topics()
        if repository.list_topic_relationships(topic_id=topic.topic_id)
    ]
    topic_snapshots = [
        apply_personalization(
            topic,
            watchlist_terms=watchlist_terms,
            feedback_adjustments=feedback_adjustments,
            interest_profile_terms=interest_profile_terms,
            watchlist_max_boost=watchlist_max_boost,
            interest_profile_max_boost=interest_profile_max_boost,
        )
        for topic in topic_snapshots
    ]
    eligible_top = [
        topic
        for topic in topic_snapshots
        if topic["research_status"] == "completed"
        and topic["eligible"]
        and topic["dimensions"]["evidence_strength"] >= evidence_threshold
        and topic["dimensions"]["practical_impact"] >= practical_threshold
    ]
    top_limit = int(
        read_setting(repository, "brief_top_intelligence_limit", max(len(eligible_top), 1))
    )
    source_cap = int(read_setting(repository, "brief_source_cap", max(len(eligible_top), 1)))
    category_cap = int(
        read_setting(repository, "brief_category_cap", max(len(eligible_top), 1))
    )
    eligible_top.sort(key=lambda topic: topic["personalized_rank_score"], reverse=True)
    top_items = apply_diversity_caps(
        eligible_top,
        limit=top_limit,
        source_cap=source_cap,
        category_cap=category_cap,
    )
    top_items = apply_exploration_capacity(
        top_items,
        eligible_top=eligible_top,
        limit=top_limit,
        exploration_capacity=exploration_capacity,
        exploration_base_rank_threshold=exploration_base_rank_threshold,
    )

    needs_review = [
        topic
        for topic in topic_snapshots
        if topic["research_status"] == "needs_review"
        and topic["priority"]["score"] is not None
        and topic["priority"]["threshold"] is not None
        and topic["priority"]["score"] >= topic["priority"]["threshold"]
    ][:needs_review_limit]
    watchlist_developments = build_watchlist_developments(
        topic_snapshots,
        selected_topic_ids={item["topic_id"] for item in top_items},
        watchlist_terms=watchlist_terms,
        limit=3,
    )

    coverage_note = {
        "source_coverage": {
            "configured_sources": len(repository.list_sources()),
            "enabled_sources": len([source for source in repository.list_sources() if source.enabled]),
            "sources_in_brief": len({item["source_id"] for item in top_items}),
        },
        "research_coverage": {
            "completed": len([topic for topic in topic_snapshots if topic["research_status"] == "completed"]),
            "needs_review": len([topic for topic in topic_snapshots if topic["research_status"] == "needs_review"]),
            "failed": len([topic for topic in topic_snapshots if topic["research_status"] == "failed"]),
        },
        "material_failures": [
            {
                "operation_type": operation.operation_type,
                "status": operation.status,
            }
            for operation in repository.list_operations()
            if operation.status != "completed"
        ],
    }
    brief = repository.create_daily_brief(
        briefing_date=briefing_date,
        created_at=now,
        coverage_note=coverage_note,
        watchlist_state="configured",
    )
    for index, topic in enumerate(top_items, start=1):
        repository.add_daily_brief_item(
            brief_id=brief.brief_id,
            topic_id=topic["topic_id"],
            conclusion_id=topic["conclusion_id"],
            section="top_intelligence",
            rank_order=index,
            title=topic["title"],
            summary=topic["summary"],
            confidence_level=topic["confidence_level"],
            suggested_action=topic["suggested_action"],
            evidence_snapshot_ids=topic["evidence_snapshot_ids"],
            dimensions=topic["dimensions"],
            historical_relationships=topic["historical_relationships"],
            facts=topic["facts"],
        )
    for index, topic in enumerate(watchlist_developments, start=1):
        repository.add_daily_brief_item(
            brief_id=brief.brief_id,
            topic_id=topic["topic_id"],
            conclusion_id=None,
            section="watchlist_developments",
            rank_order=index,
            title=topic["title"],
            summary=topic["summary"],
            confidence_level=None,
            suggested_action=None,
            evidence_snapshot_ids=topic["evidence_snapshot_ids"],
            dimensions=topic["dimensions"],
            historical_relationships=topic["historical_relationships"],
            facts=topic["facts"],
        )
    for index, topic in enumerate(needs_review, start=1):
        repository.add_daily_brief_item(
            brief_id=brief.brief_id,
            topic_id=topic["topic_id"],
            conclusion_id=None,
            section="needs_review",
            rank_order=index,
            title=topic["topic_title"],
            summary="Research requires review before becoming AI Hotspot Intelligence.",
            confidence_level=None,
            suggested_action=None,
            evidence_snapshot_ids=topic["evidence_snapshot_ids"],
            dimensions=topic["dimensions"],
            historical_relationships=topic["historical_relationships"],
            facts=topic["facts"],
        )
    return brief


def build_topic_snapshot(
    repository: V2Repository,
    topic_id: int,
    *,
    now: datetime,
    window_hours: int,
) -> dict:
    topic = next(topic for topic in repository.list_intelligence_topics() if topic.topic_id == topic_id)
    relationships = repository.list_topic_relationships(topic_id=topic_id)
    research_runs = repository.list_research_runs(topic_id=topic_id)
    latest_run = research_runs[-1] if research_runs else None
    conclusions = (
        repository.list_research_conclusions(research_run_id=latest_run.research_run_id)
        if latest_run is not None
        else []
    )
    conclusion = conclusions[-1] if conclusions else None
    signals = [repository.get_candidate_signal(relationship.signal_id) for relationship in relationships]
    signal_eligibility = [
        evaluate_briefing_eligibility(
            repository,
            signal.signal_id,
            now=now,
            window_hours=window_hours,
        )
        for signal in signals
    ]
    latest_effective_at = max(decision.effective_at for decision in signal_eligibility)
    confirmed_count = len([relationship for relationship in relationships if relationship.review_status == "confirmed"])
    deterministic_facts = latest_run.deterministic_facts if latest_run is not None else []
    evidence_count = len(conclusion.evidence_snapshot_ids) if conclusion is not None else sum(
        len(fact["evidence_snapshot_ids"]) for fact in deterministic_facts
    )
    practical_impact = round(
        min(
            1.0,
            0.45 + confirmed_count * 0.2 + (0.2 if conclusion and conclusion.suggested_action else 0.0),
        ),
        2,
    )
    evidence_strength = round(min(1.0, 0.3 + evidence_count * 0.25 + confirmed_count * 0.2), 2)
    development_importance = round(
        min(1.0, 0.2 + max(len(repository.list_signal_developments(signal.signal_id)) for signal in signals) * 0.3),
        2,
    )
    hours_since = max((now - latest_effective_at).total_seconds() / 3600, 0)
    freshness = round(max(0.0, 1 - (hours_since / max(window_hours, 1))), 2)
    adoption_signal = round(min(1.0, 0.2 + max(len(relationships) - 1, 0) * 0.3), 2)
    dimensions = {
        "practical_impact": practical_impact,
        "evidence_strength": evidence_strength,
        "development_importance": development_importance,
        "freshness": freshness,
        "adoption_signal": adoption_signal,
    }
    first_signal = signals[0]
    developments = sorted(
        [
            development
            for signal in signals
            for development in repository.list_signal_developments(signal.signal_id)
        ],
        key=lambda development: (development.occurred_at, development.development_id),
    )
    return {
        "topic_id": topic.topic_id,
        "topic_title": topic.title,
        "research_status": latest_run.status if latest_run is not None else "not_started",
        "conclusion_id": conclusion.conclusion_id if conclusion is not None else None,
        "title": conclusion.title if conclusion is not None else topic.title,
        "summary": conclusion.summary if conclusion is not None else "",
        "confidence_level": conclusion.confidence_level if conclusion is not None else None,
        "suggested_action": conclusion.suggested_action if conclusion is not None else None,
        "evidence_snapshot_ids": (
            conclusion.evidence_snapshot_ids if conclusion is not None else flatten_evidence_ids(deterministic_facts)
        ),
        "facts": conclusion.facts if conclusion is not None else deterministic_facts,
        "dimensions": dimensions,
        "historical_relationships": [
            {
                "relationship_id": relationship.relationship_id,
                "signal_id": relationship.signal_id,
                "title": repository.get_candidate_signal(relationship.signal_id).title,
                "review_status": relationship.review_status,
                "method": relationship.method,
                "reason": relationship.reason,
            }
            for relationship in relationships
        ],
        "total_rank_score": round(sum(dimensions.values()), 2),
        "base_rank_score": round(sum(dimensions.values()), 2),
        "source_id": first_signal.source_id,
        "category": first_signal.categories[0] if first_signal.categories else "uncategorized",
        "eligible": any(decision.eligible for decision in signal_eligibility),
        "priority": {
            "score": latest_run.priority_score if latest_run is not None else None,
            "threshold": latest_run.priority_threshold if latest_run is not None else None,
        },
        "latest_development": developments[-1] if developments else None,
    }


def flatten_evidence_ids(facts: list[dict]) -> list[int]:
    evidence_ids: list[int] = []
    for fact in facts:
        for evidence_id in fact.get("evidence_snapshot_ids", []):
            if evidence_id not in evidence_ids:
                evidence_ids.append(evidence_id)
    return evidence_ids


def apply_diversity_caps(
    topics: list[dict],
    *,
    limit: int,
    source_cap: int,
    category_cap: int,
) -> list[dict]:
    selected: list[dict] = []
    source_counts: dict[str, int] = {}
    category_counts: dict[str, int] = {}
    for topic in topics:
        if len(selected) >= limit:
            break
        if source_counts.get(topic["source_id"], 0) >= source_cap:
            continue
        if category_counts.get(topic["category"], 0) >= category_cap:
            continue
        selected.append(topic)
        source_counts[topic["source_id"]] = source_counts.get(topic["source_id"], 0) + 1
        category_counts[topic["category"]] = category_counts.get(topic["category"], 0) + 1
    return selected


def build_feedback_adjustments(
    repository: V2Repository,
    *,
    max_effect: float,
) -> dict[int, float]:
    weights = {
        "useful": 1.5,
        "not_useful": -2.0,
        "read": 0.2,
        "read_later": 0.4,
        "watchlist": 0.8,
    }
    adjustments: dict[int, float] = {}
    for feedback in reversed(repository.list_feedback()):
        adjustments[feedback.topic_id] = adjustments.get(feedback.topic_id, 0.0) + weights.get(
            feedback.feedback_type,
            0.0,
        )
    for topic_id, value in list(adjustments.items()):
        adjustments[topic_id] = max(-max_effect, min(max_effect, round(value, 2)))
    return adjustments


def apply_personalization(
    topic: dict,
    *,
    watchlist_terms: list[str],
    feedback_adjustments: dict[int, float],
    interest_profile_terms: list[str],
    watchlist_max_boost: float,
    interest_profile_max_boost: float,
) -> dict:
    text = f"{topic['title']} {topic['summary']} {topic['category']}".lower()
    watchlist_matches = [term for term in watchlist_terms if term and term in text]
    interest_profile_matches = [term for term in interest_profile_terms if term and term in text]
    watchlist_boost = min(watchlist_max_boost, len(watchlist_matches) * watchlist_max_boost)
    feedback_boost = feedback_adjustments.get(topic["topic_id"], 0.0)
    interest_profile_boost = (
        interest_profile_max_boost if interest_profile_matches else 0.0
    )
    topic["watchlist_matches"] = watchlist_matches
    topic["matches_interest_profile"] = bool(interest_profile_matches)
    topic["feedback_adjustment"] = feedback_boost
    topic["personalized_rank_score"] = round(
        topic["base_rank_score"] + watchlist_boost + feedback_boost + interest_profile_boost,
        2,
    )
    return topic


def apply_exploration_capacity(
    selected: list[dict],
    *,
    eligible_top: list[dict],
    limit: int,
    exploration_capacity: int,
    exploration_base_rank_threshold: float,
) -> list[dict]:
    if exploration_capacity <= 0:
        return selected
    selected_topic_ids = {topic["topic_id"] for topic in selected}
    current_out_of_profile = [
        topic for topic in selected if not topic["matches_interest_profile"]
    ]
    remaining_slots = exploration_capacity - len(current_out_of_profile)
    if remaining_slots <= 0:
        return selected
    exploratory_candidates = [
        topic
        for topic in eligible_top
        if topic["topic_id"] not in selected_topic_ids
        and not topic["matches_interest_profile"]
        and topic["base_rank_score"] >= exploration_base_rank_threshold
    ]
    replacement_candidates = sorted(
        [
            topic
            for topic in selected
            if topic["matches_interest_profile"]
        ],
        key=lambda topic: topic["personalized_rank_score"],
    )
    for exploratory in exploratory_candidates[:remaining_slots]:
        if not replacement_candidates:
            break
        removed = replacement_candidates.pop(0)
        selected = [topic for topic in selected if topic["topic_id"] != removed["topic_id"]]
        selected.append(exploratory)
    selected.sort(key=lambda topic: topic["personalized_rank_score"], reverse=True)
    return selected[:limit]


def build_watchlist_developments(
    topic_snapshots: list[dict],
    *,
    selected_topic_ids: set[int],
    watchlist_terms: list[str],
    limit: int,
) -> list[dict]:
    if not watchlist_terms:
        return []
    candidates = [
        topic
        for topic in topic_snapshots
        if topic["topic_id"] not in selected_topic_ids
        and topic["eligible"]
        and topic["latest_development"] is not None
        and topic["watchlist_matches"]
    ]
    candidates.sort(
        key=lambda topic: (
            topic["latest_development"].occurred_at,
            topic["personalized_rank_score"],
        ),
        reverse=True,
    )
    items = []
    for topic in candidates[:limit]:
        development = topic["latest_development"]
        items.append(
            {
                "topic_id": topic["topic_id"],
                "title": topic["topic_title"],
                "summary": development.reason,
                "evidence_snapshot_ids": development.metadata.get("compared_snapshot_ids", []),
                "dimensions": topic["dimensions"],
                "historical_relationships": topic["historical_relationships"],
                "facts": topic["facts"],
            }
        )
    return items
