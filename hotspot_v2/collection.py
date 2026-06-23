import json
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen

from pydantic import BaseModel, Field

from hotspot_v2.developments import detect_adoption_signal_growth_development
from hotspot_v2.developments import detect_material_content_development
from hotspot_v2.developments import detect_rank_change_development
from hotspot_v2.persistence import V2Repository, require_utc
from hotspot_v2.research import SecretResolutionError, resolve_secret_reference
from hotspot_v2.topics import propose_intelligence_topics


class CollectionResult(BaseModel):
    source_id: str
    counts: dict[str, int]
    affected_topic_ids: list[int] = Field(default_factory=list)


class SourceCollectionError(Exception):
    pass


def collect_source(
    repository: V2Repository,
    source_id: str,
    *,
    observed_at: datetime,
    rss_fetch_text=None,
    json_fetch=None,
    github_fetch=None,
    hackernews_fetch=None,
    arxiv_fetch=None,
    topic_embedding_provider=None,
) -> CollectionResult:
    source = repository.get_source(source_id)
    try:
        if source.kind == "rss":
            return collect_rss_source(
                repository,
                source_id,
                observed_at=observed_at,
                fetch_text=rss_fetch_text,
                topic_embedding_provider=topic_embedding_provider,
            )
        if source.kind == "json":
            return collect_json_source(
                repository,
                source_id,
                observed_at=observed_at,
                fetch_json=json_fetch,
                topic_embedding_provider=topic_embedding_provider,
            )
        if source.kind == "github":
            return collect_github_source(
                repository,
                source_id,
                observed_at=observed_at,
                fetch_json=github_fetch,
                topic_embedding_provider=topic_embedding_provider,
            )
        if source.kind == "github_search":
            return collect_github_search_source(
                repository,
                source_id,
                observed_at=observed_at,
                fetch_json=github_fetch,
                topic_embedding_provider=topic_embedding_provider,
            )
        if source.kind == "hackernews":
            return collect_hackernews_source(
                repository,
                source_id,
                observed_at=observed_at,
                fetch_items=hackernews_fetch,
                topic_embedding_provider=topic_embedding_provider,
            )
        if source.kind == "arxiv":
            return collect_arxiv_source(
                repository,
                source_id,
                observed_at=observed_at,
                fetch_text=arxiv_fetch,
                topic_embedding_provider=topic_embedding_provider,
            )
    except SourceCollectionError:
        raise
    raise SourceCollectionError(f"Unsupported source kind: {source.kind}")


def collect_rss_source(
    repository: V2Repository,
    source_id: str,
    *,
    observed_at: datetime,
    fetch_text=None,
    topic_embedding_provider=None,
) -> CollectionResult:
    require_utc(observed_at, "observed_at")
    source = repository.get_source(source_id)
    fetch_text = fetch_text or fetch_url_text
    try:
        root = ET.fromstring(fetch_text(source.url))
        items = [
            {
                "external_id": text_of(item, "guid") or text_of(item, "link"),
                "canonical_url": text_of(item, "link"),
                "title": text_of(item, "title"),
                "excerpt": unescape(text_of(item, "description")),
                "published_at": parse_source_time(text_of(item, "pubDate")),
                "categories": [
                    (category.text or "").strip()
                    for category in item.findall("category")
                    if (category.text or "").strip()
                ],
                "evidence_url": text_of(item, "link"),
                "adoption_signals": {},
            }
            for item in root.findall("./channel/item")
        ]
    except Exception as exc:
        raise handle_collection_failure(repository, source, observed_at, exc) from exc
    return record_normalized_items(
        repository,
        source_id=source_id,
        observed_at=observed_at,
        items=items,
        topic_embedding_provider=topic_embedding_provider,
    )


def collect_json_source(
    repository: V2Repository,
    source_id: str,
    *,
    observed_at: datetime,
    fetch_json=None,
    topic_embedding_provider=None,
) -> CollectionResult:
    require_utc(observed_at, "observed_at")
    source = repository.get_source(source_id)
    fetch_json = fetch_json or fetch_json_payload
    headers = build_secret_headers(source)
    try:
        payload = call_json_fetcher(fetch_json, source.url, headers)
        if isinstance(payload, dict) and "items" in payload:
            payload = payload["items"]
        if not isinstance(payload, list):
            raise SourceCollectionError("Unsupported JSON payload shape.")
        items = [
            normalize_json_item(item)
            for item in payload
        ]
    except Exception as exc:
        raise handle_collection_failure(repository, source, observed_at, exc) from exc
    return record_normalized_items(
        repository,
        source_id=source_id,
        observed_at=observed_at,
        items=items,
        topic_embedding_provider=topic_embedding_provider,
    )


def collect_github_source(
    repository: V2Repository,
    source_id: str,
    *,
    observed_at: datetime,
    fetch_json=None,
    topic_embedding_provider=None,
) -> CollectionResult:
    require_utc(observed_at, "observed_at")
    source = repository.get_source(source_id)
    fetch_json = fetch_json or fetch_json_payload
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "operational-intelligence-loop",
        **build_secret_headers(source),
    }
    try:
        payload = call_json_fetcher(fetch_json, source.url, headers)
        if not isinstance(payload, list):
            raise SourceCollectionError("Unsupported GitHub payload shape.")
        items = [normalize_github_release(release) for release in payload]
    except Exception as exc:
        raise handle_collection_failure(repository, source, observed_at, exc) from exc
    return record_normalized_items(
        repository,
        source_id=source_id,
        observed_at=observed_at,
        items=items,
        topic_embedding_provider=topic_embedding_provider,
    )


def collect_github_search_source(
    repository: V2Repository,
    source_id: str,
    *,
    observed_at: datetime,
    fetch_json=None,
    topic_embedding_provider=None,
) -> CollectionResult:
    require_utc(observed_at, "observed_at")
    source = repository.get_source(source_id)
    fetch_json = fetch_json or fetch_json_payload
    request_url = build_github_search_request_url(source.url, observed_at=observed_at)
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "operational-intelligence-loop",
        "X-GitHub-Api-Version": "2022-11-28",
        **build_secret_headers(source),
    }
    try:
        payload = call_json_fetcher(fetch_json, request_url, headers)
        if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
            raise SourceCollectionError("Unsupported GitHub repository search payload shape.")
        items = [
            normalize_github_repository(repository_item, rank=index)
            for index, repository_item in enumerate(payload["items"], start=1)
        ]
    except Exception as exc:
        raise handle_collection_failure(repository, source, observed_at, exc) from exc
    return record_normalized_items(
        repository,
        source_id=source_id,
        observed_at=observed_at,
        items=items,
        topic_embedding_provider=topic_embedding_provider,
    )


def collect_hackernews_source(
    repository: V2Repository,
    source_id: str,
    *,
    observed_at: datetime,
    fetch_items=None,
    topic_embedding_provider=None,
) -> CollectionResult:
    require_utc(observed_at, "observed_at")
    source = repository.get_source(source_id)
    fetch_items = fetch_items or fetch_hackernews_items
    try:
        payload = fetch_items(source.url)
        if not isinstance(payload, list):
            raise SourceCollectionError("Unsupported Hacker News payload shape.")
        items = [normalize_hackernews_item(item) for item in payload]
    except Exception as exc:
        raise handle_collection_failure(repository, source, observed_at, exc) from exc
    return record_normalized_items(
        repository,
        source_id=source_id,
        observed_at=observed_at,
        items=items,
        topic_embedding_provider=topic_embedding_provider,
    )


def collect_arxiv_source(
    repository: V2Repository,
    source_id: str,
    *,
    observed_at: datetime,
    fetch_text=None,
    topic_embedding_provider=None,
) -> CollectionResult:
    require_utc(observed_at, "observed_at")
    source = repository.get_source(source_id)
    fetch_text = fetch_text or fetch_url_text
    try:
        root = ET.fromstring(fetch_text(source.url))
        namespace = {"atom": "http://www.w3.org/2005/Atom"}
        items = [
            normalize_arxiv_entry(entry, namespace)
            for entry in root.findall("atom:entry", namespace)
        ]
    except Exception as exc:
        raise handle_collection_failure(repository, source, observed_at, exc) from exc
    return record_normalized_items(
        repository,
        source_id=source_id,
        observed_at=observed_at,
        items=items,
        topic_embedding_provider=topic_embedding_provider,
    )


def record_normalized_items(
    repository: V2Repository,
    *,
    source_id: str,
    observed_at: datetime,
    items: list[dict],
    topic_embedding_provider=None,
) -> CollectionResult:
    counts = {"discovered": 0, "created": 0, "changed": 0, "unchanged": 0}
    affected_signal_ids: list[int] = []
    source = repository.get_source(source_id)
    for item in items:
        counts["discovered"] += 1
        result = repository.observe_candidate_signal(
            source_id=source_id,
            external_id=item["external_id"],
            canonical_url=item["canonical_url"],
            title=item["title"],
            excerpt=item["excerpt"],
            published_at=item["published_at"],
            observed_at=observed_at,
            categories=item["categories"],
            evidence_url=item["evidence_url"],
            adoption_signals=item["adoption_signals"],
        )
        counts[result.change_type] += 1
        if result.change_type in {"created", "changed"}:
            affected_signal_ids.append(result.candidate_signal.signal_id)
        if result.change_type == "changed":
            try:
                threshold = int(repository.get_setting("material_change_min_characters"))
            except KeyError:
                threshold = 10
            detect_material_content_development(
                repository,
                result.candidate_signal.signal_id,
                min_changed_characters=threshold,
            )
        try:
            metric_keys = repository.get_setting("adoption_signal_metric_keys")
            if not isinstance(metric_keys, list):
                metric_keys = ["stars", "score", "comments"]
        except KeyError:
            metric_keys = ["stars", "score", "comments"]
        try:
            min_absolute_growth = int(repository.get_setting("adoption_signal_min_absolute_growth"))
        except KeyError:
            min_absolute_growth = 1 if source.kind == "github_search" else 20
        try:
            min_relative_growth = float(repository.get_setting("adoption_signal_min_relative_growth"))
        except KeyError:
            min_relative_growth = 0.0 if source.kind == "github_search" else 0.2
        for metric_key in metric_keys:
            development = detect_adoption_signal_growth_development(
                repository,
                result.candidate_signal.signal_id,
                metric_key=metric_key,
                min_absolute_growth=min_absolute_growth,
                min_relative_growth=min_relative_growth,
            )
            if development is not None:
                break
        detect_rank_change_development(
            repository,
            result.candidate_signal.signal_id,
        )
    if counts["created"] or counts["changed"]:
        propose_intelligence_topics(
            repository,
            embedding_provider=topic_embedding_provider,
        )
    affected_topic_ids = sorted(
        {
            relationship.topic_id
            for signal_id in affected_signal_ids
            for relationship in repository.list_topic_relationships(signal_id=signal_id)
        }
    )
    repository.record_source_collection_success(source_id, occurred_at=observed_at)
    repository.record_operation(
        operation_type="collect_source",
        status="completed",
        occurred_at=observed_at,
        details={"source_id": source_id, **counts},
    )
    return CollectionResult(
        source_id=source_id,
        counts=counts,
        affected_topic_ids=affected_topic_ids,
    )


def handle_collection_failure(
    repository: V2Repository,
    source,
    observed_at: datetime,
    exc: Exception,
) -> SourceCollectionError:
    error = redact_secret_value(str(exc), source.secret_reference)
    repository.record_source_collection_failure(source.source_id, error=error)
    repository.record_operation(
        operation_type="collect_source",
        status="failed",
        occurred_at=observed_at,
        details={"source_id": source.source_id, "error": error},
    )
    return SourceCollectionError(error)


def build_secret_headers(source) -> dict[str, str]:
    if not source.secret_reference:
        return {}
    secret_value = resolve_secret_reference(source.secret_reference)
    return {"Authorization": f"Bearer {secret_value}"}


def build_github_search_request_url(source_url: str, *, observed_at: datetime) -> str:
    require_utc(observed_at, "observed_at")
    parts = urlsplit(source_url)
    query_pairs = parse_qsl(parts.query, keep_blank_values=True)
    query_map = dict(query_pairs)
    recent_days_raw = query_map.pop("recent_days", "")
    time_field = query_map.pop("time_field", "pushed").strip().lower() or "pushed"
    if time_field not in {"pushed", "created"}:
        time_field = "pushed"
    try:
        recent_days = max(0, int(recent_days_raw))
    except (TypeError, ValueError):
        recent_days = 0
    search_query = query_map.get("q", "")
    if recent_days > 0 and f"{time_field}:>=" not in search_query:
        cutoff_date = (observed_at.date() - timedelta(days=recent_days - 1)).isoformat()
        search_query = " ".join(
            part for part in (search_query.strip(), f"{time_field}:>={cutoff_date}") if part
        )
        query_map["q"] = search_query
    normalized_query = urlencode(query_map)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, normalized_query, parts.fragment))


def call_json_fetcher(fetch_json, url: str, headers: dict[str, str]):
    try:
        return fetch_json(url, headers=headers)
    except TypeError as exc:
        if "unexpected keyword argument 'headers'" not in str(exc):
            raise
        return fetch_json(url, headers)


def redact_secret_value(error: str, secret_reference: str | None) -> str:
    if not secret_reference:
        return error
    try:
        secret_value = resolve_secret_reference(secret_reference)
    except SecretResolutionError:
        return error
    if not secret_value:
        return error
    return error.replace(secret_value, "[redacted]")


def normalize_json_item(item: dict) -> dict:
    return {
        "external_id": str(item["id"]),
        "canonical_url": item["url"],
        "title": item["title"],
        "excerpt": item.get("summary", ""),
        "published_at": parse_iso_time(item.get("published_at")),
        "categories": item.get("categories", []),
        "evidence_url": item.get("evidence_url") or item["url"],
        "adoption_signals": item.get("adoption_signals") or {},
    }


def normalize_github_release(release: dict) -> dict:
    title = release.get("name") or release.get("tag_name") or release["html_url"]
    summary = " ".join(
        part
        for part in [release.get("tag_name"), release.get("body", "").strip()]
        if part
    ).strip()
    return {
        "external_id": release.get("tag_name") or release["html_url"],
        "canonical_url": release["html_url"],
        "title": title,
        "excerpt": summary,
        "published_at": parse_iso_time(
            release.get("published_at") or release.get("created_at")
        ),
        "categories": ["GitHub Release"],
        "evidence_url": release["html_url"],
        "adoption_signals": {},
    }


def normalize_github_repository(repository: dict, *, rank: int) -> dict:
    topics = repository.get("topics") or []
    description = (repository.get("description") or "").strip()
    details = [
        description,
        f"Language: {repository['language']}" if repository.get("language") else "",
        f"Topics: {', '.join(topics)}" if topics else "",
    ]
    return {
        "external_id": str(repository["id"]),
        "canonical_url": repository["html_url"],
        "title": repository["full_name"],
        "excerpt": " ".join(part for part in details if part),
        "published_at": parse_iso_time(repository.get("created_at")),
        "categories": ["GitHub Repository", *topics],
        "evidence_url": repository["html_url"],
        "adoption_signals": {
            "stars": repository.get("stargazers_count", 0),
            "forks": repository.get("forks_count", 0),
            "watchers": repository.get("watchers_count", 0),
            "open_issues": repository.get("open_issues_count", 0),
            "updated_at": repository.get("updated_at"),
            "rank": rank,
        },
    }


def normalize_hackernews_item(item: dict) -> dict:
    canonical_url = item.get("url") or f"https://news.ycombinator.com/item?id={item['id']}"
    return {
        "external_id": str(item["id"]),
        "canonical_url": canonical_url,
        "title": item["title"],
        "excerpt": item.get("text", "") or "Technical discussion from Hacker News.",
        "published_at": datetime.fromtimestamp(item["time"], tz=timezone.utc),
        "categories": ["Hacker News"],
        "evidence_url": canonical_url,
        "adoption_signals": {
            "score": item.get("score", 0),
            "comments": item.get("descendants", 0),
        },
    }


def normalize_arxiv_entry(entry: ET.Element, namespace: dict[str, str]) -> dict:
    authors = [
        author.findtext("atom:name", default="", namespaces=namespace)
        for author in entry.findall("atom:author", namespace)
    ]
    external_id = text_of_ns(entry, "atom:id", namespace)
    return {
        "external_id": external_id,
        "canonical_url": external_id,
        "title": text_of_ns(entry, "atom:title", namespace),
        "excerpt": " ".join(text_of_ns(entry, "atom:summary", namespace).split()),
        "published_at": parse_iso_time(text_of_ns(entry, "atom:published", namespace)),
        "categories": ["arXiv"],
        "evidence_url": external_id,
        "adoption_signals": {"authors": len([author for author in authors if author])},
    }


def text_of(element: ET.Element, child_name: str) -> str:
    child = element.find(child_name)
    return (child.text or "").strip() if child is not None else ""


def text_of_ns(element: ET.Element, child_name: str, namespace: dict[str, str]) -> str:
    return (element.findtext(child_name, default="", namespaces=namespace) or "").strip()


def parse_source_time(value: str) -> datetime | None:
    if not value:
        return None
    parsed = parsedate_to_datetime(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def parse_iso_time(value: str | None) -> datetime | None:
    if not value:
        return None
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def fetch_url_text(url: str) -> str:
    request = Request(url, headers={"User-Agent": "operational-intelligence-loop"})
    with urlopen(request, timeout=15) as response:
        return response.read().decode("utf-8")


def fetch_json_payload(url: str, headers: dict[str, str] | None = None):
    request = Request(
        url,
        headers=headers or {"User-Agent": "operational-intelligence-loop"},
    )
    with urlopen(request, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def fetch_hackernews_items(url: str):
    return fetch_json_payload(url)
