export type HealthResponse = {
  data: {
    service: string;
    status: string;
  };
};

export type ApiResponse<T> = {
  data: T;
};

export type AITool = {
  id: number;
  name: string;
  fullName: string;
  description: string;
  url: string;
  stars: number;
  forks: number;
  language: string | null;
  topics: string[];
  ownerAvatar: string;
  updatedAt: string;
  collectedAt: string;
};

export type SignalSummary = {
  signal_id: number;
  source_id: string;
  title: string;
  first_observed_at: string;
};

export type SignalSourceGroup = {
  sourceId: string;
  sourceName: string;
  signals: SignalSummary[];
};

export type SignalDateGroup = {
  dateKey: string;
  dateLabel: string;
  signalCount: number;
  sources: SignalSourceGroup[];
};

export type SignalDetail = {
  signal_id: number;
  title: string;
  latest_snapshot: {
    observed_at: string;
    adoption_signals: {
      stars?: number;
      forks?: number;
      updated_at?: string;
      rank?: number;
    };
  } | null;
  eligibility: {
    eligible: boolean;
    time_basis: string;
    confidence_reason: string;
    effective_at: string;
    window_hours: number;
  };
  developments: Array<{
    development_id: number;
    signal_id: number;
    rule_id: string;
    reason: string;
    occurred_at: string;
    metadata?: {
      compared_signal_ids?: number[];
      compared_snapshot_ids?: number[];
      thresholds?: Record<string, number>;
    };
  }>;
};

export type IntelligenceTopic = {
  topic_id: number;
  title: string;
  research_status: string;
  latest_conclusion: {
    title: string;
    summary: string;
    confidence_level?: string | null;
    suggested_action?: string | null;
    evidence_snapshot_ids: number[];
    facts: Array<{
      statement: string;
      evidence_snapshot_ids: number[];
    }>;
  } | null;
  latest_research: {
    deterministic_facts: Array<{
      statement: string;
      evidence_snapshot_ids: number[];
    }>;
  } | null;
  relationships: Array<{
    relationship_id: number;
    signal_id: number;
    method: string;
    review_status: string;
    reason: string;
    signal: {
      signal_id: number;
      source_id: string;
      title: string;
      canonical_url: string;
      evidence_url: string;
      latest_snapshot: {
        observed_at: string;
        excerpt: string;
        adoption_signals: {
          stars?: number;
          forks?: number;
          updated_at?: string;
          rank?: number;
        };
      } | null;
    };
  }>;
};

export type ResearchRun = {
  research_run_id: number;
  topic_title: string;
  status: string;
  provider: string | null;
  model_id: string | null;
  prompt_version: string | null;
  last_error?: string | null;
  priority: {
    score: number | null;
    threshold: number | null;
    decision: string | null;
  };
  conclusion: {
    title: string;
    summary: string;
    confidence_level?: string | null;
    suggested_action?: string | null;
  } | null;
  deterministic_facts: Array<{
    statement: string;
    evidence_snapshot_ids: number[];
  }>;
  llm_calls: Array<{
    llm_call_id: number;
    thinking_mode?: string | null;
    input_tokens?: number | null;
    output_tokens?: number | null;
  }>;
};

export type ResearchRunResponse = {
  data: Array<ResearchRun>;
  meta: {
    provider?: {
      name: string;
      credential_status: string;
    };
  };
};

export type DailyBrief = {
  brief_id: number;
  briefing_date: string;
  coverage_note: {
    source_coverage: {
      configured_sources: number;
      enabled_sources: number;
      sources_in_brief: number;
    };
    research_coverage: {
      completed: number;
      needs_review: number;
      failed: number;
    };
    material_failures: Array<{
      operation_type: string;
      status: string;
    }>;
  };
  sections: {
    top_intelligence: Array<{
      brief_item_id: number;
      topic_id: number;
      title: string;
      summary: string;
      project_url?: string | null;
      confidence_level?: string | null;
      suggested_action?: string | null;
      evidence_snapshot_ids: number[];
      dimensions: Record<string, number>;
      historical_relationships: Array<{
        title: string;
        review_status: string;
      }>;
      facts: Array<{
        statement: string;
        evidence_snapshot_ids: number[];
      }>;
    }>;
    watchlist_developments: {
      state: string;
      items: Array<unknown>;
    };
    needs_review: Array<{
      brief_item_id: number;
      topic_id: number;
      title: string;
      facts: Array<{
        statement: string;
        evidence_snapshot_ids: number[];
      }>;
    }>;
  };
};

export type DeepDive = {
  deep_dive_id: number;
  topic_id: number;
  version: number;
  status: string;
  query: string;
  last_error?: string | null;
  report: {
    title?: string;
    summary?: string;
    confirmed_facts?: Array<{
      statement: string;
      evidence_snapshot_ids: number[];
    }>;
    risks?: string[];
    unresolved_questions?: string[];
  };
};

export type SettingsResponse = {
  data: {
    briefing_window_hours: number;
    research_model_id: string;
    deep_dive_provider: string;
    deep_dive_model_id: string;
    brief_min_evidence_strength: number;
    brief_min_practical_impact: number;
    collection_schedules: Array<{
      source_id: string;
      enabled: boolean;
      run_at: string;
    }>;
    brief_schedule: {
      enabled: boolean;
      run_at: string;
    };
    github_search_auto_research: boolean;
    required_secrets: Array<{
      name: string;
      reference_name?: string | null;
      status: string;
    }>;
  };
};

export type OperationsResponse = {
  data: Array<{ operation_id: number; operation_type: string; status: string; details?: Record<string, number> }>;
  meta: {
    summary?: {
      collection_changes: { created: number; changed: number; unchanged: number };
      developments: { total: number };
      research_coverage: { completed: number; needs_review: number; failed: number };
      job_retries: { retried_jobs: number };
      model_usage: { total_estimated_cost_usd: number };
      retention_runs: { completed: number; skipped: number };
      failures: { count: number };
    };
  };
};

export type Workspace = "briefing" | "library" | "operations" | "settings";
