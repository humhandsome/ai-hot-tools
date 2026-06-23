from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlsplit
from difflib import SequenceMatcher

from pydantic import BaseModel

from hotspot_v2.persistence import SignalDevelopment, V2Repository, require_utc


class EligibilityDecision(BaseModel):
    signal_id: int
    eligible: bool
    effective_at: datetime
    time_basis: str
    confidence_reason: str


def detect_material_content_development(
    repository: V2Repository,
    signal_id: int,
    *,
    min_changed_characters: int,
) -> SignalDevelopment | None:
    snapshots = repository.list_source_snapshots(signal_id)
    if len(snapshots) < 2:
        return None
    previous = normalize_text(snapshots[-2].excerpt)
    current = normalize_text(snapshots[-1].excerpt)
    if previous == current:
        return None
    matching_characters = sum(
        block.size for block in SequenceMatcher(None, previous, current).get_matching_blocks()
    )
    changed_characters = max(len(previous), len(current)) - matching_characters
    if changed_characters < min_changed_characters:
        return None
    return repository.create_signal_development(
        signal_id=signal_id,
        rule_id="material-content-change",
        reason=(
            f"Material content changed by {changed_characters} characters; "
            f"configured threshold is {min_changed_characters}."
        ),
        occurred_at=snapshots[-1].observed_at,
        metadata={
            "compared_snapshot_ids": [snapshots[-2].snapshot_id, snapshots[-1].snapshot_id],
            "thresholds": {"minimum_changed_characters": min_changed_characters},
        },
    )


def detect_cross_source_corroboration_developments(
    repository: V2Repository,
    newly_confirmed_relationship_ids: list[int],
    *,
    minimum_independent_sources: int,
) -> list[SignalDevelopment]:
    created: list[SignalDevelopment] = []
    for relationship_id in newly_confirmed_relationship_ids:
        relationship = repository.get_topic_relationship(relationship_id)
        if relationship.review_status != "confirmed":
            continue
        signal = repository.get_candidate_signal(relationship.signal_id)
        existing = [
            development
            for development in repository.list_signal_developments(signal.signal_id)
            if development.rule_id == "new-corroboration"
        ]
        if existing:
            continue
        confirmed_relationships = [
            confirmed
            for confirmed in repository.list_topic_relationships(topic_id=relationship.topic_id)
            if confirmed.review_status == "confirmed"
        ]
        same_source_confirmed = [
            confirmed
            for confirmed in confirmed_relationships
            if confirmed.relationship_id != relationship.relationship_id
            and repository.get_candidate_signal(confirmed.signal_id).source_id == signal.source_id
        ]
        if same_source_confirmed:
            continue
        independent = [
            confirmed
            for confirmed in confirmed_relationships
            if repository.get_candidate_signal(confirmed.signal_id).source_id != signal.source_id
        ]
        if len({repository.get_candidate_signal(item.signal_id).source_id for item in confirmed_relationships}) < minimum_independent_sources:
            continue
        if not independent:
            continue
        compared = sorted(independent, key=lambda item: item.relationship_id)[0]
        compared_signal = repository.get_candidate_signal(compared.signal_id)
        compared_snapshots = repository.list_source_snapshots(compared_signal.signal_id)
        current_snapshots = repository.list_source_snapshots(signal.signal_id)
        created.append(
            repository.create_signal_development(
                signal_id=signal.signal_id,
                rule_id="new-corroboration",
                reason=(
                    f"Independent source corroboration reached {minimum_independent_sources} confirmed sources "
                    f"across {compared_signal.source_id} and {signal.source_id}."
                ),
                occurred_at=current_snapshots[-1].observed_at,
                metadata={
                    "compared_signal_ids": [compared_signal.signal_id, signal.signal_id],
                    "compared_snapshot_ids": [compared_snapshots[-1].snapshot_id, current_snapshots[-1].snapshot_id],
                    "thresholds": {"minimum_independent_sources": minimum_independent_sources},
                },
            )
        )
    return created


def detect_adoption_signal_growth_development(
    repository: V2Repository,
    signal_id: int,
    *,
    metric_key: str,
    min_absolute_growth: int,
    min_relative_growth: float,
) -> SignalDevelopment | None:
    snapshots = repository.list_source_snapshots(signal_id)
    if len(snapshots) < 2:
        return None
    previous = snapshots[-2].adoption_signals.get(metric_key)
    current = snapshots[-1].adoption_signals.get(metric_key)
    if not isinstance(previous, (int, float)) or not isinstance(current, (int, float)):
        return None
    existing = [
        development
        for development in repository.list_signal_developments(signal_id)
        if development.rule_id == "adoption-signal-growth"
        and development.metadata.get("compared_snapshot_ids") == [snapshots[-2].snapshot_id, snapshots[-1].snapshot_id]
        and development.metadata.get("metric_key") == metric_key
    ]
    if existing:
        return None
    absolute_growth = current - previous
    relative_growth = 0.0 if previous <= 0 else absolute_growth / previous
    if absolute_growth < min_absolute_growth:
        return None
    if relative_growth < min_relative_growth:
        return None
    return repository.create_signal_development(
        signal_id=signal_id,
        rule_id="adoption-signal-growth",
        reason=(
            f"Adoption signal '{metric_key}' grew by {absolute_growth} "
            f"({relative_growth:.2f} relative growth); configured thresholds are "
            f"{min_absolute_growth} absolute and {min_relative_growth:.2f} relative."
        ),
        occurred_at=snapshots[-1].observed_at,
        metadata={
            "metric_key": metric_key,
            "previous_value": previous,
            "current_value": current,
            "compared_snapshot_ids": [snapshots[-2].snapshot_id, snapshots[-1].snapshot_id],
            "thresholds": {
                "minimum_absolute_growth": min_absolute_growth,
                "minimum_relative_growth": min_relative_growth,
            },
        },
    )


def detect_rank_change_development(
    repository: V2Repository,
    signal_id: int,
) -> SignalDevelopment | None:
    snapshots = repository.list_source_snapshots(signal_id)
    if len(snapshots) < 2:
        return None
    previous = snapshots[-2].adoption_signals.get("rank")
    current = snapshots[-1].adoption_signals.get("rank")
    if not isinstance(previous, int) or not isinstance(current, int) or previous == current:
        return None
    compared_snapshot_ids = [snapshots[-2].snapshot_id, snapshots[-1].snapshot_id]
    existing = [
        development
        for development in repository.list_signal_developments(signal_id)
        if development.rule_id == "ranking-change"
        and development.metadata.get("compared_snapshot_ids") == compared_snapshot_ids
    ]
    if existing:
        return None
    direction = "rose" if current < previous else "fell"
    return repository.create_signal_development(
        signal_id=signal_id,
        rule_id="ranking-change",
        reason=f"Search ranking {direction} from {previous} to {current}.",
        occurred_at=snapshots[-1].observed_at,
        metadata={
            "previous_rank": previous,
            "current_rank": current,
            "rank_change": previous - current,
            "compared_snapshot_ids": compared_snapshot_ids,
        },
    )


def evaluate_briefing_eligibility(
    repository: V2Repository,
    signal_id: int,
    *,
    now: datetime,
    window_hours: int,
) -> EligibilityDecision:
    require_utc(now, "now")
    signal = repository.get_candidate_signal(signal_id)
    source = repository.get_source(signal.source_id)
    snapshots = repository.list_source_snapshots(signal_id)
    latest_snapshot = snapshots[-1] if snapshots else None
    developments = repository.list_signal_developments(signal_id)
    if developments:
        effective_at = developments[-1].occurred_at
        time_basis = "signal_development"
        confidence_reason = "A deterministic Signal Development occurred."
    elif (
        source.kind == "github_search"
        and latest_snapshot is not None
        and github_search_time_field(source.url) == "pushed"
        and parse_iso_time(latest_snapshot.adoption_signals.get("updated_at")) is not None
    ):
        effective_at = parse_iso_time(latest_snapshot.adoption_signals.get("updated_at"))
        time_basis = "repository_update"
        confidence_reason = "GitHub repository search is configured to use the latest repository update time."
    elif signal.published_at is not None:
        effective_at = signal.published_at
        time_basis = "source_publication"
        confidence_reason = "Reliable source publication time is available."
    else:
        effective_at = signal.first_observed_at
        time_basis = "first_observation"
        confidence_reason = "Source publication time is unavailable; confidence is lower."
    cutoff = now - timedelta(hours=window_hours)
    return EligibilityDecision(
        signal_id=signal_id,
        eligible=cutoff <= effective_at <= now,
        effective_at=effective_at,
        time_basis=time_basis,
        confidence_reason=confidence_reason,
    )


def github_search_time_field(source_url: str) -> str:
    query = dict(parse_qsl(urlsplit(source_url).query, keep_blank_values=True))
    time_field = query.get("time_field", "pushed").strip().lower()
    return time_field if time_field in {"pushed", "created"} else "pushed"


def parse_iso_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def normalize_text(value: str) -> str:
    return " ".join(value.split())
