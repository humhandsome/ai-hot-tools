# AI Hotspot Intelligence Platform PRD

> Status: MVP product baseline. The active post-MVP expansion plan is defined in `PLAN.md`, `TASKS.md`, and `docs/implementation-contract-v2.md`.

## Problem Statement

As an AI practitioner, I need a reliable way to discover timely AI tooling and technical practice hotspots without manually scanning many fragmented sources every day. Current discovery is scattered across GitHub, technical communities, research indexes, official blogs, and documentation updates, which makes it easy to miss important tools, overreact to hype, or waste time reading duplicate and low-value content.

The platform should help one AI practitioner complete local validation first: prove that daily AI hotspot intelligence can be collected, evaluated, summarized, traced back to evidence, and improved through lightweight user feedback before any public web service is considered.

## Solution

Build a private local AI hotspot intelligence platform that collects candidate signals from high-signal sources, runs research processing, and produces a daily brief focused on tooling and technical practice hotspots.

The MVP loop is:

1. Configure high-signal sources.
2. Manually collect candidate signals.
3. Normalize each collected item into a candidate signal.
4. Run research processing: deduplication, clustering, importance scoring, background enrichment, and daily brief generation.
5. Review the daily brief.
6. Record user feedback.
7. Use feedback to improve future ranking.

The first user-facing views are:

- Daily Brief
- Signal Library
- Watchlist

The first source families are:

- GitHub Trending and project releases
- Technical communities such as Hacker News and Reddit
- Research sources such as arXiv and Papers with Code
- Official blogs, changelogs, and documentation updates

Local validation succeeds when daily briefs are generated reliably for 7 consecutive days, at least 7 of the top 10 daily items are useful, each brief item includes visible signal evidence, duplicate or low-quality items stay below 20%, daily review takes no more than 10 to 15 minutes, and core sources do not fail frequently.

## User Stories

1. As an AI practitioner, I want to configure high-signal sources, so that the platform collects from places likely to contain useful AI tooling and technical practice signals.
2. As an AI practitioner, I want the first version to prioritize GitHub activity, technical communities, research indexes, and official updates, so that source coverage starts with high signal instead of broad noise.
3. As an AI practitioner, I want each source to produce normalized candidate signals, so that research processing can evaluate items consistently.
4. As an AI practitioner, I want source collection to prefer APIs, RSS, Atom, feeds, and structured endpoints, so that collection is reliable during local validation.
5. As an AI practitioner, I want browser automation to be a last resort, so that fragile scraping does not dominate the MVP.
6. As an AI practitioner, I want to manually trigger collection, so that I can debug sources and iterate without waiting for a scheduler.
7. As an AI practitioner, I want daily automatic collection to be possible later, so that the platform can become a daily routine after manual validation.
8. As an AI practitioner, I want source health to show recent failures and last successful collection time, so that I can understand coverage gaps.
9. As an AI practitioner, I want failed source collection to be recorded without blocking the whole daily brief, so that one broken source does not stop the platform.
10. As an AI practitioner, I want source snapshots to preserve lightweight traceability, so that I can understand what was collected without storing full webpage archives.
11. As an AI practitioner, I want collected items to include original URLs and source metadata, so that every conclusion can be traced back to evidence.
12. As an AI practitioner, I want candidate signals to be deduplicated, so that repeated mentions do not crowd out genuinely distinct hotspots.
13. As an AI practitioner, I want related candidate signals to be clustered, so that multiple sources discussing the same tool, model, paper, or workflow are evaluated together.
14. As an AI practitioner, I want clustering to preserve source evidence, so that corroboration increases confidence instead of hiding where information came from.
15. As an AI practitioner, I want importance scoring to consider freshness, practical impact, evidence strength, interest profile relevance, and adoption signals, so that ranking reflects usefulness rather than raw popularity.
16. As an AI practitioner, I want practical impact to carry high weight, so that the daily brief emphasizes signals that may affect my workflow or technical choices.
17. As an AI practitioner, I want evidence strength to carry high weight, so that unsupported hype is less likely to dominate the brief.
18. As an AI practitioner, I want personal relevance to affect ranking but not act as a hard filter, so that I still see important unfamiliar developments.
19. As an AI practitioner, I want the platform to recognize adoption signals such as GitHub activity, releases, integrations, benchmarks, and serious community discussion, so that it can distinguish momentum from empty buzz.
20. As an AI practitioner, I want the platform to state a confidence level for each conclusion, so that official confirmation, community propagation, research publication, and unconfirmed claims are not treated the same.
21. As an AI practitioner, I want the agent to enrich important signals with background context, so that I can quickly understand why a hotspot matters.
22. As an AI practitioner, I want the agent to explain why each selected item matters, so that the daily brief supports judgment rather than merely summarizing content.
23. As an AI practitioner, I want each brief item to include a suggested action, so that I know whether to try, read, watch, compare, or ignore a signal.
24. As an AI practitioner, I want the daily brief to use Chinese as the primary output language while preserving English proper nouns and original titles, so that it is easy to read without losing technical precision.
25. As an AI practitioner, I want the daily brief to avoid marketing language, so that it reads like engineering judgment rather than promotion.
26. As an AI practitioner, I want the daily brief to focus on a 24 to 48 hour briefing window, so that time zone differences and delayed source updates do not hide relevant signals.
27. As an AI practitioner, I want the daily brief to be the default view, so that the first screen answers what matters today.
28. As an AI practitioner, I want the signal library to be searchable, so that I can revisit candidate signals and evaluated AI hotspot intelligence later.
29. As an AI practitioner, I want the signal library to preserve more context than the daily brief, so that I can compare related signals over time.
30. As an AI practitioner, I want a watchlist for projects, models, authors, companies, and keywords, so that explicit interests raise the priority of matching signals.
31. As an AI practitioner, I want adding an item to the watchlist to influence ranking rather than create an alert subscription, so that the MVP stays focused on brief quality.
32. As an AI practitioner, I want to mark items as useful or not useful, so that future ranking can better reflect my preferences.
33. As an AI practitioner, I want to mark items as read or read later, so that daily review is manageable.
34. As an AI practitioner, I want to add a signal directly to the watchlist from the brief, so that recurring topics become easier to track.
35. As an AI practitioner, I want user feedback to improve personal ranking without implying model training, so that the feedback loop stays lightweight.
36. As an AI practitioner, I want agent processing failures to preserve candidate signals and allow retry, so that temporary LLM or enrichment failures do not lose collected data.
37. As an AI practitioner, I want daily brief generation to skip failed items when necessary, so that a partial useful brief is still available.
38. As an AI practitioner, I want deep dive reports to be generated only on demand, so that daily processing cost and latency stay controlled.
39. As an AI practitioner, I want a deep dive report to include background, related projects or papers, practical value, risks, and suggested follow-up, so that I can investigate selected hotspots more deeply.
40. As an AI practitioner, I want the platform to run locally during the first stage, so that I can validate content quality privately before considering a public web service.
41. As an AI practitioner, I want local validation metrics to be visible, so that I know whether the platform is ready to move beyond the local stage.
42. As an AI practitioner, I want duplicate and low-quality item rates to be observable, so that I can tune sources, scoring, and prompts.
43. As an AI practitioner, I want the platform to keep review time under 10 to 15 minutes per day, so that it saves time rather than creating a new reading burden.
44. As an AI practitioner, I want the platform to avoid claiming final truth, so that evidence-backed confidence is clear and overstatement is avoided.
45. As an AI practitioner, I want the platform to keep business, funding, policy, and general industry news secondary unless they affect technical choices, so that the brief remains useful for AI work.

## Implementation Decisions

- The platform is built first as a private local product for one AI practitioner.
- The first version optimizes for local validation of content quality, not public distribution.
- The platform uses the project vocabulary: AI hotspot intelligence, candidate signal, high-signal source, research processing, daily brief, signal library, watchlist, source health, signal evidence, practical impact, evidence strength, confidence level, adoption signal, source snapshot, suggested action, user feedback, and local validation.
- Collection uses independent source adapters. Each adapter normalizes its source into the same candidate signal shape.
- Source adapters prefer stable interfaces such as official APIs, RSS, Atom, feeds, and structured endpoints before webpage scraping.
- Browser automation is allowed only as a last resort for sources that cannot be collected through more stable means.
- Each candidate signal should retain enough source metadata and source snapshot information for traceability.
- Source health should track collection success, failure reason, and last successful collection time.
- Research processing is a staged pipeline: deduplication, clustering, importance scoring, background enrichment, and daily brief generation.
- Deduplication and clustering should use deterministic rules and embeddings where practical.
- LLM or agent reasoning should be reserved for importance judgment, context enrichment, confidence explanation, suggested actions, and source-backed brief writing.
- Importance scoring uses freshness, practical impact, evidence strength, interest profile relevance, and adoption signals.
- Practical impact and evidence strength should have higher influence than raw popularity.
- Interest profile relevance changes ranking but does not exclude important signals.
- Confidence level should distinguish official confirmation, community propagation, research publication, and unconfirmed claims.
- The daily brief is a synthesized reading product, not a raw feed or dashboard.
- Each daily brief item should include title, source evidence, summary, why it matters, tags, confidence or evidence notes, personal relevance, and suggested action.
- The primary daily brief language is Chinese, while English titles and technical proper nouns are preserved.
- The signal library stores candidate signals and evaluated AI hotspot intelligence for search and review.
- The watchlist stores manually chosen projects, models, authors, companies, and keywords that influence ranking.
- User feedback supports useful, not useful, read, read later, and add to watchlist.
- User feedback improves personal ranking and review workflow but is not treated as a model training dataset.
- Deep dive reports are generated on demand from selected AI hotspot intelligence, not as part of every daily brief.
- The first version should support manual trigger of collection and brief generation before relying on scheduled automation.
- Scheduled daily operation may be added after the manual loop works reliably.
- Failed source collection should not block the full brief.
- Failed agent processing should preserve candidate signals and allow retry.
- Brief content should not surface backend failure details unless a core source failure affects result quality.
- The MVP should not depend on multi-user permission design, public subscriptions, complex alerting, or public web deployment.
- External high-quality LLM APIs may be used for the first validation stage because judgment quality matters more than minimizing inference cost at the start.
- A future public web service should be considered only after local validation criteria are met.

## Testing Decisions

- Tests should verify external behavior at the highest practical seam instead of asserting internal implementation details.
- The highest MVP seam is the complete loop from configured high-signal source through candidate signal creation, research processing, daily brief generation, user feedback, and adjusted future ranking.
- Source adapter tests should verify that raw source items normalize into valid candidate signals with required metadata, source evidence, and source snapshot fields.
- Source health tests should verify that successful and failed collections update health state correctly without blocking unrelated sources.
- Research processing tests should verify that duplicate and related candidate signals are deduplicated or clustered while preserving evidence.
- Scoring tests should verify that practical impact, evidence strength, interest profile relevance, freshness, and adoption signals affect ranking as intended.
- Confidence tests should verify that different evidence types produce distinct confidence levels without claiming final truth.
- Daily brief generation tests should verify that selected items include evidence, why-it-matters explanations, tags, personal relevance, confidence notes, and suggested actions.
- User feedback tests should verify that useful, not useful, read, read later, and add-to-watchlist actions change item state and future ranking behavior.
- Watchlist tests should verify that matching projects, models, authors, companies, or keywords raise priority without excluding unrelated high-impact signals.
- Failure handling tests should verify that source failures, agent failures, and partial processing failures are visible, retryable, and do not prevent a partial useful brief.
- Local validation tests or evaluation checks should track 7-day brief reliability, top-10 usefulness, duplicate or low-quality item rate, source evidence coverage, review time, and source failure frequency.
- Since the current workspace has no existing implementation, there is no prior test pattern to reuse yet. The first implementation should create high-level integration tests around the MVP loop before adding narrow unit tests.
- Prompt and LLM behavior should be evaluated against fixed fixture candidate signals so quality changes can be detected without relying only on live sources.

## Out of Scope

- Multi-user accounts and permissions
- Public subscriptions
- Public web service launch before local validation succeeds
- Complex alerting or notification workflows
- Broad web search
- Video content parsing
- Domestic social-platform scraping
- Automatic posting or sharing
- Investment, trading, or financial advice
- Final truth adjudication for claims
- Full webpage archival
- Treating user feedback as a model training dataset
- Making deep dive reports part of the default daily brief
- Complex dashboards, heatmaps, team collaboration pages, or marketing landing pages
- Business, funding, policy, and general industry news unless directly relevant to technical choices

## Further Notes

- This PRD follows the existing ADRs: source adapters for collection, staged agent processing, and local validation scope limits.
- The platform should avoid becoming a generic AI news aggregator. Its value is source-backed technical judgment for one AI practitioner.
- The first implementation should be small enough to run locally and strict enough to measure whether the daily brief is actually useful.
- The core quality question is whether the platform can repeatedly surface useful AI tooling and technical practice hotspots faster than manual daily scanning.
