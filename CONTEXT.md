# AI Hotspot Intelligence Platform

This context defines the language for a personal platform that tracks timely AI technology and tooling signals for an AI practitioner.

## Language

**AI Hotspot Intelligence**:
A source-backed research conclusion about an intelligence topic within a briefing window that may matter to an AI practitioner. It is not a source item or general AI news unless it has practical technical or tooling relevance.
_Avoid_: AI news, AI gossip, generic trending content

**AI Practitioner**:
The primary user of the platform: a person working hands-on with AI technology who needs to discover useful tools, technical shifts, and applied knowledge.
_Avoid_: general reader, casual user, mass audience

**Tooling and Technical Practice Hotspot**:
An AI hotspot focused on open-source projects, developer tools, model or API capabilities, Agent/RAG workflows, or engineering implications of important papers. Business, funding, policy, and general industry news are secondary unless they directly affect technical choices.
_Avoid_: business news, policy tracking, product gossip

**High-Signal Source**:
A source likely to produce actionable AI tooling or technical practice signals, such as open-source project activity, technical communities, research indexes, official blogs, or documentation updates. Noisy social, video, and domestic content platforms are outside the first scope unless they become necessary for a specific signal type.
_Avoid_: broad web source, all social media, generic crawler target

**Source Health**:
The visible reliability state of a high-signal source, based on recent collection success, failure reasons, and last successful collection time. It helps diagnose coverage gaps without turning failures into daily brief content.
_Avoid_: uptime monitoring, alert status, crawler metric

**Operations Record**:
A time-bounded execution record that explains collection, jobs, research processing, model usage, cost, coverage, and failures. It supports diagnosis and governance but is not signal evidence or long-term intelligence history.
_Avoid_: source health, signal evidence, application log dump

**Candidate Signal**:
A persistent source item that may become AI hotspot intelligence after evaluation. Its identity remains stable across repeated collection, while its observed content and adoption signals may change over time.
_Avoid_: final hotspot, article, raw news

**Research Processing**:
The evidence-constrained evaluation of candidate signals and signal developments, including topic association, importance judgment, context enrichment, and explanation of why a conclusion matters. Deterministic processing establishes time, identity, change, and evidence boundaries; research processing does not replace them.
_Avoid_: autonomous browsing, crawler logic, generic summarization

**Research Status**:
The visible lifecycle state of research processing for an intelligence topic, such as pending, completed, failed, or needs review. It preserves processing coverage and retryability without treating failures as research conclusions.
_Avoid_: source health, confidence level, hidden error

**Daily Brief**:
A limited-capacity daily curated summary of the most important AI hotspot intelligence for quick review by the AI practitioner. It contains top intelligence, relevant watchlist developments, needs-review items, and a coverage note, and does not fill space with ineligible content.
_Avoid_: news feed, raw digest, dashboard

**Briefing Workspace**:
The default reading workspace where the AI practitioner reviews today's Daily Brief, understands why each item matters, and chooses a next action. Operational configuration and processing diagnostics are secondary to this workspace.
_Avoid_: dashboard, operations console, administration home

**Intelligence Library Workspace**:
The lookup and investigation workspace that brings together Intelligence Topics, Candidate Signals, Deep Dive Reports, and the Watchlist. It supports revisiting and extending intelligence beyond today's brief.
_Avoid_: daily brief, operations console, raw archive

**Operations Workspace**:
The secondary maintenance workspace for configuring sources and settings, monitoring processing, and diagnosing failures. It supports the Operational Intelligence Loop but is not the default reading experience.
_Avoid_: default home, daily brief, signal library

**Settings Workspace**:
The workspace for changing schedules, model choices, ranking thresholds, and secret references. It contains product configuration rather than operational status or intelligence content.
_Avoid_: operations workspace, source configuration, daily brief

**Daily Brief Item**:
The presentation of one AI hotspot intelligence conclusion in a particular daily brief. It preserves what was shown and ranked at that time without becoming the persistent research topic itself.
_Avoid_: intelligence topic, candidate signal, live hotspot

**Needs Review Item**:
A high-priority intelligence topic shown separately when research processing could not produce a valid evidence-backed conclusion. It contains only retained deterministic facts, evidence, and processing status, and is not AI hotspot intelligence.
_Avoid_: failed hotspot, partial conclusion, low-confidence brief item

**Deep Dive Report**:
A versioned on-demand research product created for selected AI hotspot intelligence when the AI practitioner wants more context. It may expand the evidence base through additional research, but every cited source must first be retained as a candidate signal and source snapshot, and facts, inference, risks, and unresolved questions remain distinct.
_Avoid_: daily brief item, default summary, long-form news

**Signal Library**:
A searchable collection of candidate signals and evaluated AI hotspot intelligence kept for later lookup and comparison. It preserves more context than the daily brief.
_Avoid_: crawler database, archive, bookmark list

**Practical Impact**:
The primary standard for deciding whether a candidate signal becomes AI hotspot intelligence. A signal has practical impact when it is timely, technically relevant, independently corroborated, connected to important AI work, or likely to affect the AI practitioner's workflow or technical choices.
_Avoid_: raw popularity, clickbait heat, social buzz

**Evidence Strength**:
The degree to which a signal is supported by reliable sources, corroborating mentions, official releases, papers, documentation, or observable adoption. Strong evidence raises confidence that the signal is real and worth attention.
_Avoid_: citation count, popularity score, source count alone

**Confidence Level**:
The stated certainty of an AI hotspot intelligence conclusion based on signal evidence and source type. It distinguishes official confirmation, community propagation, research publication, and unconfirmed claims.
_Avoid_: truth label, fact verdict, binary correctness

**Adoption Signal**:
Observable evidence that an AI technology or tool is spreading or gaining serious attention, such as GitHub activity, releases, community discussion, integrations, benchmarks, or repeated mentions from high-signal sources.
_Avoid_: virality, hype, raw mentions

**Signal Development**:
A meaningful new development observed for an existing candidate signal, such as a release, official confirmation, important integration, benchmark result, new independent corroboration, or substantial adoption change. It is detected from comparable facts and explicit thresholds before its importance is interpreted, and may re-enter the briefing window even when the underlying candidate signal first appeared earlier.
_Avoid_: refreshed item, recrawl, any metadata change

**Intelligence Topic**:
A persistent technical subject or development thread that connects related candidate signals and signal developments across sources and time. It provides continuity for research and comparison without implying that every related source item describes the same event.
_Avoid_: duplicate cluster, candidate signal, daily brief item

**Briefing Window**:
The recent time span considered for a daily brief, normally the last 24 to 48 hours. Entry is based on reliable source publication time or the time of a meaningful signal development; first collection time is only a lower-confidence fallback when source time is unavailable.
_Avoid_: exact day, scrape interval, trend period

**Interest Profile**:
The AI practitioner's preferred AI domains used to rank candidate signals, not to exclude important signals outright. The first profile emphasizes Agent/RAG, LLM application development, new models and APIs, open-source AI tools, developer productivity tools, and engineering-relevant papers.
_Avoid_: hard filter, user segment, recommendation persona

**Signal Evidence**:
The retained source links, snapshots, corroborating mentions, release notes, papers, or documentation that justify why an intelligence conclusion is credible and relevant. Research processing may interpret this evidence but may not invent or silently alter it.
_Avoid_: citation filler, source dump, scraped metadata

**Source Snapshot**:
A lightweight observation of a candidate signal at a particular collection time, preserving enough source details, excerpts, and adoption signals to understand what was observed. It is not a full webpage archive or the candidate signal itself.
_Avoid_: full HTML archive, web cache, raw page dump

**Suggested Action**:
A concise next step attached to AI hotspot intelligence, such as trying a tool, reading a paper, watching a project, comparing an API, or ignoring the signal for now. It helps the AI practitioner convert a signal into a decision.
_Avoid_: generic takeaway, summary sentence, call to action

**Watchlist**:
A manually maintained set of projects, models, authors, companies, or keywords that should raise the priority of matching candidate signals. It influences relevance ranking but is not an alert subscription.
_Avoid_: alert list, subscription, hard filter

**User Feedback**:
A lightweight response from the AI practitioner about a signal or brief item, such as useful, not useful, read, read later, or add to watchlist. It improves personal ranking and review workflow without implying model training.
_Avoid_: training label, rating dataset, moderation signal

**Local Validation**:
The period in which the platform is used privately to prove daily brief quality before any public web service is considered. Validation succeeds when briefs are reliable, useful, source-backed, low-duplicate, quick to review, and based on sources that do not frequently fail.
_Avoid_: beta launch, production readiness, deployment test

**Operational Intelligence Loop**:
The private end-to-end capability that turns real high-signal source activity into retained candidate signals, researched AI hotspot intelligence, daily briefs, and on-demand deep dives. It describes a functioning intelligence workflow without implying public deployment or completed local validation.
_Avoid_: production system, public launch, feature-complete MVP
