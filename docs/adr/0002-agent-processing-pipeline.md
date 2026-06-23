# Agent Processing Pipeline

The platform processes candidate signals through a staged pipeline: source-level deduplication, standalone topic creation, importance scoring, background enrichment, and daily brief generation. Every distinct Candidate Signal receives its own Intelligence Topic. Cross-signal clustering is disabled so each collected item can be researched, summarized, deleted, and audited independently. LLM or agent reasoning remains reserved for importance judgment, context enrichment, and source-backed brief writing.
