import { FormEvent, useEffect, useRef, useState, type ReactNode } from "react";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";

import "./styles.css";


type HealthResponse = {
  data: {
    service: string;
    status: string;
  };
};


type ApiResponse<T> = {
  data: T;
};


type SignalSummary = {
  signal_id: number;
  source_id: string;
  title: string;
  first_observed_at: string;
};

type SignalSourceGroup = {
  sourceId: string;
  sourceName: string;
  signals: SignalSummary[];
};

type SignalDateGroup = {
  dateKey: string;
  dateLabel: string;
  signalCount: number;
  sources: SignalSourceGroup[];
};


type SignalDetail = {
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

type IntelligenceTopic = {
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

type ResearchRun = {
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

type ResearchRunResponse = {
  data: Array<ResearchRun>;
  meta: {
    provider?: {
      name: string;
      credential_status: string;
    };
  };
};

type DailyBrief = {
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

type DeepDive = {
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

type SettingsResponse = {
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

type OperationsResponse = {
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

type Workspace = "briefing" | "library" | "operations" | "settings";


async function fetchApi<T>(path: string, init?: RequestInit): Promise<ApiResponse<T>> {
  const response = await fetch(path, init);
  if (!response.ok) {
    const payload = await response.json().catch(() => null) as {
      detail?: string;
      error?: { message?: string };
    } | null;
    throw new Error(
      payload?.detail
      ?? payload?.error?.message
      ?? `请求失败（HTTP ${response.status}）：${path}`
    );
  }
  return response.json();
}


function translateStatus(value: string | null | undefined): string {
  const mapping: Record<string, string> = {
    queued: "排队中",
    running: "运行中",
    completed: "已完成",
    failed: "失败",
    needs_review: "待复核",
    not_started: "未开始",
    proposed: "待确认",
    confirmed: "已确认",
    seeded: "初始种子",
    standalone_signal: "独立来源信息",
    rejected: "已拒绝",
    enabled: "已启用",
    disabled: "已停用",
    configured: "已配置",
    not_configured: "未配置",
    missing: "缺失",
    unknown: "未知",
    not_required: "不需要",
    source_publication: "来源发布时间",
    first_observation: "首次观测时间",
    deterministic_embedding: "确定性嵌入",
    confirmed_research: "研究确认",
    seed_signal: "首条信号建题",
    needs_review_candidate: "待复核候选",
    standard_priority: "常规优先级",
    collect_source: "采集来源",
    research_topic: "主题研究",
    generate_daily_brief: "生成每日报告",
    generate_deep_dive: "生成深度研判",
    cleanup_retention: "清理归档",
    useful: "有帮助",
    not_useful: "帮助不大",
    read: "已读",
    read_later: "稍后阅读",
    watchlist: "加入观察"
  };
  if (!value) {
    return "未知";
  }
  return mapping[value] ?? value;
}


function formatProviderStatus(name: string, status: string): string {
  return `提供方 ${name}: ${translateStatus(status)}`;
}


function buildGitHubSearchUrl(
  keyword: string,
  topic: string,
  sort: string,
  order: string,
  recentDays: string,
  timeField: string
): string {
  const query = [keyword.trim(), topic.trim() ? `topic:${topic.trim()}` : ""].filter(Boolean).join(" ");
  const parameters = new URLSearchParams({
    q: query,
    sort,
    order,
    per_page: "10"
  });
  const normalizedRecentDays = Number(recentDays);
  if (Number.isFinite(normalizedRecentDays) && normalizedRecentDays > 0) {
    parameters.set("recent_days", String(Math.trunc(normalizedRecentDays)));
    parameters.set("time_field", timeField || "pushed");
  }
  return `https://api.github.com/search/repositories?${parameters.toString()}`;
}


const collectionDateFormatter = new Intl.DateTimeFormat("zh-CN", {
  timeZone: "Asia/Shanghai",
  year: "numeric",
  month: "2-digit",
  day: "2-digit"
});

const collectionTimeFormatter = new Intl.DateTimeFormat("zh-CN", {
  timeZone: "Asia/Shanghai",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false
});

const maxVisibleSignalsPerSource = 3;


function collectionDateParts(value: string): { key: string; label: string } {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return { key: "unknown", label: "采集日期未知" };
  }
  const parts = Object.fromEntries(
    collectionDateFormatter.formatToParts(date).map((part) => [part.type, part.value])
  );
  return {
    key: `${parts.year}-${parts.month}-${parts.day}`,
    label: `${parts.year}年${Number(parts.month)}月${Number(parts.day)}日`
  };
}


function groupSignalsByCollectionDate(
  signals: SignalSummary[],
  sourceNames: Map<string, string>
): SignalDateGroup[] {
  const dateGroups = new Map<string, SignalDateGroup>();
  const sortedSignals = [...signals].sort((left, right) => (
    new Date(right.first_observed_at).getTime() - new Date(left.first_observed_at).getTime()
  ));

  for (const signal of sortedSignals) {
    const { key, label } = collectionDateParts(signal.first_observed_at);
    let dateGroup = dateGroups.get(key);
    if (!dateGroup) {
      dateGroup = { dateKey: key, dateLabel: label, signalCount: 0, sources: [] };
      dateGroups.set(key, dateGroup);
    }
    let sourceGroup = dateGroup.sources.find((group) => group.sourceId === signal.source_id);
    if (!sourceGroup) {
      sourceGroup = {
        sourceId: signal.source_id,
        sourceName: sourceNames.get(signal.source_id) ?? signal.source_id,
        signals: []
      };
      dateGroup.sources.push(sourceGroup);
      dateGroup.sources.sort((left, right) => left.sourceName.localeCompare(right.sourceName, "zh-CN"));
    }
    sourceGroup.signals.push(signal);
    dateGroup.signalCount += 1;
  }

  return [...dateGroups.values()];
}

function SignalSourceGroupSection({
  sourceGroup,
  onSelectSignal
}: {
  sourceGroup: SignalSourceGroup;
  onSelectSignal: (signalId: number) => void;
}) {
  const [isExpanded, setIsExpanded] = useState(false);
  const hiddenSignalCount = Math.max(0, sourceGroup.signals.length - maxVisibleSignalsPerSource);
  const visibleSignals = isExpanded
    ? sourceGroup.signals
    : sourceGroup.signals.slice(0, maxVisibleSignalsPerSource);

  return (
    <section className="signal-source-group">
      <div className="signal-source-heading">
        <h4>{sourceGroup.sourceName}</h4>
        <span>{`${sourceGroup.signals.length} 条`}</span>
      </div>
      <ul className="signal-items">
        {visibleSignals.map((signal) => (
          <li key={signal.signal_id}>
            <div>
              <strong>{signal.title}</strong>
              <span>{`采集于 ${collectionTimeFormatter.format(new Date(signal.first_observed_at))}`}</span>
            </div>
            <button
              type="button"
              aria-label={`查看详情 ${signal.title}`}
              onClick={() => onSelectSignal(signal.signal_id)}
            >
              查看详情
            </button>
          </li>
        ))}
      </ul>
      {hiddenSignalCount > 0 ? (
        <button
          type="button"
          className="signal-source-toggle"
          aria-expanded={isExpanded}
          onClick={() => setIsExpanded((current) => !current)}
        >
          {isExpanded ? "收起" : `展开剩余 ${hiddenSignalCount} 条`}
        </button>
      ) : null}
    </section>
  );
}


function PaginatedList<T>({
  items,
  renderItem,
  pageSize = 5,
  emptyText = "暂无数据",
  listClassName = "item-list"
}: {
  items: T[];
  renderItem: (item: T) => ReactNode;
  pageSize?: number;
  emptyText?: string;
  listClassName?: string;
}) {
  const [page, setPage] = useState(1);
  const [pageInput, setPageInput] = useState("1");
  const totalPages = Math.max(1, Math.ceil(items.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const visibleItems = items.slice((currentPage - 1) * pageSize, currentPage * pageSize);

  useEffect(() => {
    if (page > totalPages) {
      setPage(totalPages);
    }
    setPageInput(String(currentPage));
  }, [currentPage, page, totalPages]);

  function goToPage(targetPage: number) {
    const boundedPage = Math.min(Math.max(targetPage, 1), totalPages);
    setPage(boundedPage);
    setPageInput(String(boundedPage));
  }

  if (items.length === 0) {
    return <p className="empty-state">{emptyText}</p>;
  }
  return (
    <>
      <ul className={listClassName}>{visibleItems.map(renderItem)}</ul>
      {totalPages > 1 ? (
        <nav className="pagination" aria-label="列表分页">
          <button type="button" disabled={currentPage === 1} onClick={() => goToPage(currentPage - 1)}>上一页</button>
          <span>{`${currentPage} / ${totalPages}，共 ${items.length} 条`}</span>
          <div className="pagination-jump">
            <label>
              跳转页码
              <input
                type="number"
                min="1"
                max={totalPages}
                value={pageInput}
                onChange={(event) => setPageInput(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    goToPage(Number(pageInput) || 1);
                  }
                }}
              />
            </label>
            <button type="button" onClick={() => goToPage(Number(pageInput) || 1)}>跳转</button>
          </div>
          <button type="button" disabled={currentPage === totalPages} onClick={() => goToPage(currentPage + 1)}>下一页</button>
        </nav>
      ) : null}
    </>
  );
}


function AppShell() {
  const [activeWorkspace, setActiveWorkspace] = useState<Workspace>("briefing");
  const [selectedBriefId, setSelectedBriefId] = useState<number | null>(null);
  const [newSource, setNewSource] = useState({ source_id: "", name: "", kind: "rss", url: "", secret_reference: "" });
  const [githubSearch, setGitHubSearch] = useState({
    keyword: "",
    topic: "",
    sort: "stars",
    order: "desc",
    recentDays: "1",
    timeField: "pushed"
  });
  const [draftNames, setDraftNames] = useState<Record<string, string>>({});
  const [draftSecretReferences, setDraftSecretReferences] = useState<Record<string, string>>({});
  const [deepDiveQueries, setDeepDiveQueries] = useState<Record<number, string>>({});
  const [selectedSignalId, setSelectedSignalId] = useState<number | null>(null);
  const signalDetailRef = useRef<HTMLElement | null>(null);
  const [briefGenerationStatus, setBriefGenerationStatus] = useState("");
  const [actionNotice, setActionNotice] = useState<{ message: string; error: boolean } | null>(null);
  const [deletingBriefId, setDeletingBriefId] = useState<number | null>(null);
  const [deletingTopicId, setDeletingTopicId] = useState<number | null>(null);
  const [isGeneratingBrief, setIsGeneratingBrief] = useState(false);
  const health = useQuery({
    queryKey: ["health"],
    queryFn: () => fetchApi<HealthResponse["data"]>("/api/v1/health")
  });
  const sources = useQuery({
    queryKey: ["sources"],
    queryFn: () => fetchApi<Array<{
      source_id: string;
      name: string;
      kind?: string;
      url?: string;
      enabled: boolean;
      collection_count?: number;
      failure_count?: number;
      last_error?: string | null;
      secret_status?: string;
    }>>("/api/v1/sources"),
    refetchInterval: 3000
  });
  const jobs = useQuery({
    queryKey: ["jobs"],
    queryFn: () => fetchApi<Array<{ job_id: number; job_type: string; status: string; last_error?: string | null }>>("/api/v1/jobs"),
    refetchInterval: 3000
  });
  const signals = useQuery({
    queryKey: ["candidate-signals"],
    queryFn: () => fetchApi<Array<SignalSummary>>("/api/v1/candidate-signals"),
    refetchInterval: 3000
  });
  const signalDetail = useQuery({
    queryKey: ["candidate-signal", selectedSignalId],
    enabled: selectedSignalId !== null,
    queryFn: () => fetchApi<SignalDetail>(`/api/v1/candidate-signals/${selectedSignalId}`)
  });
  useEffect(() => {
    if (signalDetail.data?.data) {
      signalDetailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [signalDetail.data]);
  const topics = useQuery({
    queryKey: ["intelligence-topics"],
    queryFn: () => fetchApi<Array<IntelligenceTopic>>("/api/v1/intelligence-topics"),
    refetchInterval: 3000
  });
  const researchRuns = useQuery({
    queryKey: ["research-runs"],
    queryFn: async () => {
      const response = await fetch("/api/v1/research-runs");
      if (!response.ok) {
        throw new Error("Request failed: /api/v1/research-runs");
      }
      return response.json() as Promise<ResearchRunResponse>;
    },
    refetchInterval: 3000
  });
  const dailyBriefs = useQuery({
    queryKey: ["daily-briefs"],
    queryFn: () => fetchApi<Array<DailyBrief>>("/api/v1/daily-briefs"),
    refetchInterval: 3000
  });
  const deepDives = useQuery({
    queryKey: ["deep-dives"],
    queryFn: () => fetchApi<Array<DeepDive>>("/api/v1/deep-dives"),
    refetchInterval: 3000
  });
  const deepDiveItems = deepDives.data?.data ?? [];
  const settings = useQuery({
    queryKey: ["settings"],
    queryFn: async () => {
      const response = await fetch("/api/v1/settings");
      if (!response.ok) {
        throw new Error("Request failed: /api/v1/settings");
      }
      return response.json() as Promise<SettingsResponse>;
    }
  });
  const operations = useQuery({
    queryKey: ["operations"],
    queryFn: async () => {
      const response = await fetch("/api/v1/operations");
      if (!response.ok) {
        throw new Error("Request failed: /api/v1/operations");
      }
      return response.json() as Promise<OperationsResponse>;
    },
    refetchInterval: 3000
  });
  const sourceItems = sources.data?.data ?? [];
  const sourceNames = new Map(sourceItems.map((source) => [source.source_id, source.name]));
  const signalDateGroups = groupSignalsByCollectionDate(signals.data?.data ?? [], sourceNames);
  const settingsData = settings.data?.data;
  const briefItems = dailyBriefs.data?.data ?? [];
  const latestBrief = [...briefItems].sort((left, right) => right.briefing_date.localeCompare(left.briefing_date))[0];
  const selectedBrief = briefItems.find((brief) => brief.brief_id === selectedBriefId) ?? latestBrief;
  const generatedGitHubSearchUrl = buildGitHubSearchUrl(
    githubSearch.keyword,
    githubSearch.topic,
    githubSearch.sort,
    githubSearch.order,
    githubSearch.recentDays,
    githubSearch.timeField
  );

  function switchWorkspace(workspace: Workspace) {
    setActiveWorkspace(workspace);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  async function addSource(event: FormEvent) {
    event.preventDefault();
    const source = newSource.kind === "github_search"
      ? { ...newSource, url: generatedGitHubSearchUrl }
      : newSource;
    await fetchApi("/api/v1/sources", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(source)
    });
    setNewSource({ source_id: "", name: "", kind: "rss", url: "", secret_reference: "" });
    setGitHubSearch({ keyword: "", topic: "", sort: "stars", order: "desc", recentDays: "1", timeField: "pushed" });
    await sources.refetch();
  }

  async function updateSource(sourceId: string, values: object) {
    await fetchApi(`/api/v1/sources/${sourceId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(values)
    });
    await sources.refetch();
  }

  async function collectSource(sourceId: string) {
    await fetchApi(`/api/v1/sources/${sourceId}/collect`, { method: "POST" });
    await jobs.refetch();
  }

  async function deleteSource(sourceId: string) {
    await fetchApi(`/api/v1/sources/${sourceId}`, { method: "DELETE" });
    await sources.refetch();
    await settings.refetch();
  }

  async function forceDeleteSource(sourceId: string) {
    const confirmed = window.confirm(
      `确定强制删除来源 ${sourceId} 吗？该来源的候选信号、快照、发展记录、主题关联和采集任务将被永久删除。`
    );
    if (!confirmed) {
      return;
    }
    await fetchApi(`/api/v1/sources/${sourceId}?force=true`, { method: "DELETE" });
    await Promise.all([
      sources.refetch(),
      settings.refetch(),
      signals.refetch(),
      topics.refetch(),
      jobs.refetch()
    ]);
  }

  async function deleteDailyBrief(briefId: number, briefingDate: string) {
    const confirmed = window.confirm(
      `确定删除 ${briefingDate} 的每日简报 #${briefId} 吗？该简报中的所有条目及其反馈将被永久删除。`
    );
    if (!confirmed) {
      return;
    }
    setDeletingBriefId(briefId);
    setActionNotice(null);
    try {
      await fetchApi(`/api/v1/daily-briefs/${briefId}`, { method: "DELETE" });
      setSelectedBriefId(null);
      await dailyBriefs.refetch();
      setActionNotice({ message: `${briefingDate} 的每日简报 #${briefId} 已删除。`, error: false });
    } catch (error) {
      setActionNotice({
        message: `删除简报失败：${error instanceof Error ? error.message : "未知错误"}`,
        error: true
      });
    } finally {
      setDeletingBriefId(null);
    }
  }

  async function deleteTopic(topicId: number, title: string) {
    const confirmed = window.confirm(
      `确定删除主题“${title}”吗？相关研究、结论、深度研判、简报条目和反馈将被永久删除，原始采集信号会保留。`
    );
    if (!confirmed) {
      return;
    }
    setDeletingTopicId(topicId);
    setActionNotice(null);
    try {
      await fetchApi(`/api/v1/intelligence-topics/${topicId}`, { method: "DELETE" });
      await Promise.all([
        topics.refetch(),
        researchRuns.refetch(),
        dailyBriefs.refetch(),
        deepDives.refetch(),
        jobs.refetch(),
        settings.refetch()
      ]);
      setActionNotice({ message: `主题“${title}”已删除。`, error: false });
    } catch (error) {
      setActionNotice({
        message: `删除主题失败：${error instanceof Error ? error.message : "未知错误"}`,
        error: true
      });
    } finally {
      setDeletingTopicId(null);
    }
  }

  async function runResearch(topicId: number) {
    await fetchApi("/api/v1/research-runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic_id: topicId })
    });
    await jobs.refetch();
    await researchRuns.refetch();
  }

  async function generateTodayBrief() {
    setIsGeneratingBrief(true);
    setBriefGenerationStatus("正在提交今日简报生成任务...");
    try {
      await fetchApi("/api/v1/daily-briefs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ briefing_date: new Date().toISOString().slice(0, 10) })
      });
      setBriefGenerationStatus("今日简报生成任务已提交，请稍候。");
      await Promise.all([jobs.refetch(), dailyBriefs.refetch()]);
    } catch {
      setBriefGenerationStatus("今日简报生成任务提交失败，请查看任务队列。");
    } finally {
      setIsGeneratingBrief(false);
    }
  }

  async function generateDeepDive(topicId: number) {
    const query = deepDiveQueries[topicId]?.trim();
    if (!query) {
      return;
    }
    await fetchApi("/api/v1/deep-dives", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ topic_id: topicId, query })
    });
    await jobs.refetch();
    await deepDives.refetch();
  }

  async function saveSettings(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const collectionSchedules = (settings.data?.data.collection_schedules ?? []).map((schedule) => ({
      source_id: schedule.source_id,
      enabled: form.get(`collection_enabled_${schedule.source_id}`) === "on",
      run_at: String(form.get(`collection_run_at_${schedule.source_id}`) ?? schedule.run_at)
    }));
    await fetchApi("/api/v1/settings", {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        briefing_window_hours: Number(form.get("briefing_window_hours")),
        research_model_id: String(form.get("research_model_id") ?? ""),
        deep_dive_provider: String(form.get("deep_dive_provider") ?? "fixture"),
        deep_dive_model_id: String(form.get("deep_dive_model_id") ?? ""),
        brief_min_evidence_strength: Number(form.get("brief_min_evidence_strength")),
        brief_min_practical_impact: Number(form.get("brief_min_practical_impact")),
        collection_schedules: collectionSchedules,
        brief_schedule: {
          enabled: form.get("brief_schedule_enabled") === "on",
          run_at: String(form.get("brief_schedule_run_at") ?? "09:30")
        },
        github_search_auto_research: form.get("github_search_auto_research") === "on",
        deepseek_secret_reference: String(form.get("deepseek_secret_reference") ?? "")
      })
    });
    await settings.refetch();
  }

  return (
    <main className={`workspace-${activeWorkspace}`}>
      <header className="app-header">
        <div className="brand">
          <p className="eyebrow">AI 热点情报</p>
          <h1>今日技术情报</h1>
          <p className="header-summary">从高信号来源中提炼值得行动的 AI 工具与技术变化。</p>
        </div>
        <p className={`service-status ${health.isError ? "is-error" : ""}`}>
          <span aria-hidden="true" />
          {health.isSuccess
            ? "情报闭环运行正常"
            : health.isError
              ? "情报闭环当前不可用"
              : "正在检查运行状态"}
        </p>
        <nav className="workspace-nav" aria-label="主要工作区">
          {([
            ["briefing", "今日简报"],
            ["library", "情报库"],
            ["operations", "运营管理"],
            ["settings", "系统设置"]
          ] as Array<[Workspace, string]>).map(([workspace, label]) => (
            <button
              key={workspace}
              type="button"
              className={activeWorkspace === workspace ? "is-active" : ""}
              aria-current={activeWorkspace === workspace ? "page" : undefined}
              onClick={() => switchWorkspace(workspace)}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>
      {actionNotice ? (
        <p className={`notice ${actionNotice.error ? "notice-error" : ""}`} role="status">
          {actionNotice.message}
        </p>
      ) : null}
      <section className="workspace-panel operations-panel source-panel">
        <h2>来源配置</h2>
        <p>先添加来源，保持 worker 运行，再点击采集。</p>
        <form onSubmit={addSource}>
          <label>新来源 ID <input required value={newSource.source_id} onChange={(event) => setNewSource({ ...newSource, source_id: event.target.value })} /></label>
          <label>新来源名称 <input required value={newSource.name} onChange={(event) => setNewSource({ ...newSource, name: event.target.value })} /></label>
          <label>
            新来源类型
            <select value={newSource.kind} onChange={(event) => setNewSource({ ...newSource, kind: event.target.value })}>
              <option value="rss">RSS</option>
              <option value="github">GitHub 发布 API</option>
              <option value="github_search">GitHub 仓库搜索</option>
              <option value="json">JSON API</option>
              <option value="hackernews">Hacker News</option>
              <option value="arxiv">arXiv</option>
            </select>
          </label>
          {newSource.kind === "github_search" ? (
            <>
              <label>搜索关键词 <input required value={githubSearch.keyword} onChange={(event) => setGitHubSearch({ ...githubSearch, keyword: event.target.value })} /></label>
              <label>GitHub topic <input value={githubSearch.topic} onChange={(event) => setGitHubSearch({ ...githubSearch, topic: event.target.value })} /></label>
              <label>
                排序条件
                <select value={githubSearch.sort} onChange={(event) => setGitHubSearch({ ...githubSearch, sort: event.target.value })}>
                  <option value="stars">Star</option>
                  <option value="forks">Fork</option>
                  <option value="updated">更新时间</option>
                  <option value="help-wanted-issues">Help Wanted Issues</option>
                </select>
              </label>
              <label>
                排序顺序
                <select value={githubSearch.order} onChange={(event) => setGitHubSearch({ ...githubSearch, order: event.target.value })}>
                  <option value="desc">降序</option>
                  <option value="asc">升序</option>
                </select>
              </label>
              <label>最近几天 <input type="number" min="0" value={githubSearch.recentDays} onChange={(event) => setGitHubSearch({ ...githubSearch, recentDays: event.target.value })} /></label>
              <label>
                时间依据
                <select value={githubSearch.timeField} onChange={(event) => setGitHubSearch({ ...githubSearch, timeField: event.target.value })}>
                  <option value="pushed">按最近更新</option>
                  <option value="created">按最近创建</option>
                </select>
              </label>
              <label>自动生成查询 URL <input readOnly type="url" value={generatedGitHubSearchUrl} /></label>
            </>
          ) : (
            <label>新来源 URL <input required type="url" value={newSource.url} onChange={(event) => setNewSource({ ...newSource, url: event.target.value })} /></label>
          )}
          <label>新来源密钥引用 <input placeholder="例如 dotenv:.env:github_token" value={newSource.secret_reference} onChange={(event) => setNewSource({ ...newSource, secret_reference: event.target.value })} /></label>
          <button type="submit">添加来源</button>
        </form>
        <PaginatedList items={sourceItems} pageSize={4} renderItem={(source) => (
          <li key={source.source_id}>
            <label>
              来源名称 {source.source_id}
              <input
                value={draftNames[source.source_id] ?? source.name}
                onChange={(event) => setDraftNames({ ...draftNames, [source.source_id]: event.target.value })}
              />
            </label>
            <span>{source.enabled ? "已启用" : "已停用"}</span>
            {source.kind === "github_search" ? <details><summary>查看查询 URL</summary><p>{source.url}</p></details> : null}
            <label>
              密钥引用
              <input
                placeholder="例如 dotenv:.env:github_token"
                value={draftSecretReferences[source.source_id] ?? ""}
                onChange={(event) => setDraftSecretReferences({ ...draftSecretReferences, [source.source_id]: event.target.value })}
              />
            </label>
            <span>{source.secret_status === "configured" ? "密钥已配置" : source.secret_status === "missing" ? "密钥引用无效" : "未配置密钥"}</span>
            <p>{`采集次数 ${source.collection_count ?? 0}，失败次数 ${source.failure_count ?? 0}`}</p>
            {source.last_error ? <p>{source.last_error}</p> : null}
            <button
              type="button"
              aria-label={`保存 ${source.source_id}`}
              onClick={() => updateSource(source.source_id, {
                name: draftNames[source.source_id] ?? source.name,
                ...(draftSecretReferences[source.source_id] ? { secret_reference: draftSecretReferences[source.source_id] } : {})
              })}
            >
              保存
            </button>
            <button type="button" aria-label={`${source.enabled ? "停用" : "启用"} ${source.source_id}`} onClick={() => updateSource(source.source_id, { enabled: !source.enabled })}>{source.enabled ? "停用" : "启用"}</button>
            <button type="button" disabled={!source.enabled} aria-label={`采集 ${source.source_id}`} onClick={() => collectSource(source.source_id)}>采集</button>
            <button
              type="button"
              disabled={source.enabled || (source.collection_count ?? 0) > 0}
              aria-label={`删除 ${source.source_id}`}
              onClick={() => deleteSource(source.source_id)}
            >
              删除
            </button>
            {(source.collection_count ?? 0) > 0 ? (
              <button
                type="button"
                disabled={source.enabled}
                aria-label={`强制删除 ${source.source_id}`}
                onClick={() => forceDeleteSource(source.source_id)}
              >
                强制删除
              </button>
            ) : null}
          </li>
        )} />
      </section>
      <section className="workspace-panel operations-panel">
        <h2>任务队列</h2>
        <PaginatedList
          items={jobs.data?.data ?? []}
          pageSize={6}
          renderItem={(job) => <li key={job.job_id}>{translateStatus(job.job_type)}: <span>{translateStatus(job.status)}</span>{job.last_error ? ` - ${job.last_error}` : ""}</li>}
        />
      </section>
      <section className="workspace-panel library-panel">
        <h2>信号库</h2>
        <PaginatedList
          items={signalDateGroups}
          pageSize={2}
          listClassName="signal-date-list"
          renderItem={(dateGroup) => (
            <li key={dateGroup.dateKey} className="signal-date-group">
              <div className="signal-date-heading">
                <h3>{dateGroup.dateLabel}</h3>
                <span>{`${dateGroup.signalCount} 条信号`}</span>
              </div>
              <div className="signal-source-groups">
                {dateGroup.sources.map((sourceGroup) => (
                  <SignalSourceGroupSection
                    key={sourceGroup.sourceId}
                    sourceGroup={sourceGroup}
                    onSelectSignal={(signalId) => {
                      if (signalId === selectedSignalId && signalDetail.data?.data) {
                        signalDetailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
                        return;
                      }
                      setSelectedSignalId(signalId);
                    }}
                  />
                ))}
              </div>
            </li>
          )}
        />
        {signalDetail.data?.data ? (
          <article className="signal-detail" ref={signalDetailRef}>
            <h3>{signalDetail.data.data.title}</h3>
            <p>{signalDetail.data.data.eligibility.eligible ? "当前可进入简报" : "当前不可进入简报"}</p>
            <p>{`时间依据：${translateStatus(signalDetail.data.data.eligibility.time_basis)}`}</p>
            <p>{signalDetail.data.data.eligibility.confidence_reason}</p>
            <p>{`生效时间：${signalDetail.data.data.eligibility.effective_at}`}</p>
            {signalDetail.data.data.latest_snapshot?.adoption_signals ? (
              <p>{`热度指标：Star ${signalDetail.data.data.latest_snapshot.adoption_signals.stars ?? 0}，Fork ${signalDetail.data.data.latest_snapshot.adoption_signals.forks ?? 0}，排名 ${signalDetail.data.data.latest_snapshot.adoption_signals.rank ?? "-"}，仓库更新时间 ${signalDetail.data.data.latest_snapshot.adoption_signals.updated_at ?? "-"}`}</p>
            ) : null}
            <ul>{signalDetail.data.data.developments.map((development) => (
              <li key={development.development_id}>
                <p>{`变化规则：${development.rule_id}`}</p>
                <p>{development.reason}</p>
                {development.metadata?.compared_snapshot_ids ? (
                  <p>{`对比快照：${development.metadata.compared_snapshot_ids.join(" vs ")}`}</p>
                ) : null}
                {development.metadata?.thresholds ? (
                  <p>{`阈值：${Object.entries(development.metadata.thresholds).map(([key, value]) => `${key} ${value}`).join(", ")}`}</p>
                ) : null}
              </li>
            ))}</ul>
          </article>
        ) : null}
      </section>
      <section className="workspace-panel operations-panel overview-panel">
        <h2>运行概况</h2>
        {operations.data?.meta.summary ? (
          <>
            <p>{`发展事件 ${operations.data.meta.summary.developments.total}`}</p>
            <p>{`研究覆盖 ${operations.data.meta.summary.research_coverage.completed} 已完成 / ${operations.data.meta.summary.research_coverage.needs_review} 待复核 / ${operations.data.meta.summary.research_coverage.failed} 失败`}</p>
            <p>{`任务重试 ${operations.data.meta.summary.job_retries.retried_jobs}`}</p>
            <p>{`模型成本 ${operations.data.meta.summary.model_usage.total_estimated_cost_usd}`}</p>
            <p>{`归档清理 ${operations.data.meta.summary.retention_runs.completed} 已完成 / ${operations.data.meta.summary.retention_runs.skipped} 已跳过`}</p>
            <p>{`失败数 ${operations.data.meta.summary.failures.count}`}</p>
          </>
        ) : null}
        <PaginatedList items={operations.data?.data ?? []} pageSize={5} renderItem={(operation) => <li key={operation.operation_id}>
          {translateStatus(operation.operation_type)}: <span>{translateStatus(operation.status)}</span>
          {operation.details ? <p>{`新增 ${operation.details.created ?? 0}，变化 ${operation.details.changed ?? 0}，未变 ${operation.details.unchanged ?? 0}`}</p> : null}
        </li>} />
      </section>
      <section className="workspace-panel operations-panel">
        <h2>研究任务</h2>
        {researchRuns.data?.meta.provider ? (
          <p>{formatProviderStatus(researchRuns.data.meta.provider.name, researchRuns.data.meta.provider.credential_status)}</p>
        ) : null}
        <PaginatedList items={researchRuns.data?.data ?? []} pageSize={5} renderItem={(run) => (
          <li key={run.research_run_id}>
            <p>{run.topic_title}</p>
            <p>{translateStatus(run.status)}</p>
            <p>{`${run.provider ?? "unknown"} / ${run.model_id ?? "unknown"} / ${run.prompt_version ?? "unknown"}`}</p>
            <p>{`优先级 ${run.priority.score ?? "n/a"} / ${run.priority.threshold ?? "n/a"} (${translateStatus(run.priority.decision)})`}</p>
            {run.conclusion ? <details><summary>查看研究结论</summary><p>{run.conclusion.summary}</p></details> : null}
            {run.last_error ? <p>{run.last_error}</p> : null}
            {run.llm_calls[0] ? <p>{`LLM ${run.llm_calls[0].thinking_mode ?? "unknown"}，Token ${run.llm_calls[0].input_tokens ?? 0}/${run.llm_calls[0].output_tokens ?? 0}`}</p> : null}
          </li>
        )} />
      </section>
      <section className="workspace-panel briefing-panel brief-panel">
        <div className="section-heading">
          <div>
            <p className="section-kicker">Daily Brief</p>
            <h2>今日简报</h2>
            <p>优先阅读实际影响明确、证据充分的技术变化。</p>
          </div>
          <div className="brief-toolbar">
            {briefItems.length ? (
              <label>
                简报日期
                <select
                  value={selectedBrief?.brief_id ?? ""}
                  onChange={(event) => setSelectedBriefId(Number(event.target.value))}
                >
                  {[...briefItems]
                    .sort((left, right) => right.briefing_date.localeCompare(left.briefing_date))
                    .map((brief) => <option key={brief.brief_id} value={brief.brief_id}>{`${brief.briefing_date} · #${brief.brief_id}`}</option>)}
                </select>
              </label>
            ) : null}
            <button className="primary-button" type="button" disabled={isGeneratingBrief} onClick={generateTodayBrief}>
              {isGeneratingBrief ? "正在提交..." : "生成今日简报"}
            </button>
          </div>
        </div>
        {briefGenerationStatus ? <p className="notice" role="status">{briefGenerationStatus}</p> : null}
        <PaginatedList items={selectedBrief ? [selectedBrief] : []} pageSize={1} emptyText="尚未生成简报" renderItem={(brief) => (
          <li className="brief-timeline" key={brief.brief_id}>
            <div className="brief-date-row">
              <h3>{`${brief.briefing_date} · 简报 #${brief.brief_id}`}</h3>
              <div className="heading-actions">
                <span className="status-badge">{`观察列表：${translateStatus(brief.sections.watchlist_developments.state)}`}</span>
                <button
                  className="danger-button"
                  type="button"
                  disabled={deletingBriefId === brief.brief_id}
                  aria-label={`删除简报 ${brief.briefing_date}`}
                  onClick={() => deleteDailyBrief(brief.brief_id, brief.briefing_date)}
                >
                  {deletingBriefId === brief.brief_id ? "删除中..." : "删除"}
                </button>
              </div>
            </div>
            {brief.sections.top_intelligence.length ? (
              <ul className="intelligence-timeline-list">
                {brief.sections.top_intelligence.map((item) => (
                  <li className="intelligence-timeline-item" key={item.brief_item_id}>
                    <h4>
                      {item.project_url ? (
                        <a href={item.project_url} target="_blank" rel="noopener noreferrer">
                          {item.title}
                        </a>
                      ) : item.title}
                    </h4>
                    <p>{item.summary}</p>
                  </li>
                ))}
              </ul>
            ) : <p className="empty-state">暂无重点情报</p>}
          </li>
        )} />
      </section>
      {deepDiveItems.length ? (
        <section className="workspace-panel library-panel">
          <h2>深度研判</h2>
          <PaginatedList items={deepDiveItems} pageSize={4} renderItem={(deepDive) => (
            <li key={deepDive.deep_dive_id}>
              <p>{`版本 ${deepDive.version}`}</p>
              <p>{translateStatus(deepDive.status)}</p>
              <p>{deepDive.query}</p>
              {deepDive.report.title ? <p>{deepDive.report.title}</p> : null}
              {deepDive.report.summary ? <details><summary>查看研判内容</summary><p>{deepDive.report.summary}</p>{deepDive.report.confirmed_facts?.map((fact) => <p key={`${deepDive.deep_dive_id}-${fact.statement}`}>{fact.statement}</p>)}</details> : null}
              {deepDive.last_error ? <p>{deepDive.last_error}</p> : null}
            </li>
          )} />
        </section>
      ) : null}
      <section className="workspace-panel settings-panel">
        <h2>系统设置</h2>
        {settingsData ? (
          <form onSubmit={saveSettings}>
            <label>
              简报时间窗口
              <input name="briefing_window_hours" defaultValue={settingsData.briefing_window_hours} />
            </label>
            <label>
              研究模型
              <input name="research_model_id" defaultValue={settingsData.research_model_id} />
            </label>
            <label>
              深度研判提供方
              <select name="deep_dive_provider" defaultValue={settingsData.deep_dive_provider}>
                <option value="fixture">本地 Fixture</option>
                <option value="deepseek">DeepSeek</option>
              </select>
            </label>
            <label>
              深度研判模型
              <input name="deep_dive_model_id" defaultValue={settingsData.deep_dive_model_id} />
            </label>
            <label>
              最低证据强度
              <input name="brief_min_evidence_strength" defaultValue={settingsData.brief_min_evidence_strength} />
            </label>
            <label>
              最低实际影响
              <input name="brief_min_practical_impact" defaultValue={settingsData.brief_min_practical_impact} />
            </label>
            <label>
              DeepSeek 密钥引用
              <input name="deepseek_secret_reference" defaultValue={settingsData.required_secrets[0]?.reference_name ?? ""} />
            </label>
            {settingsData.required_secrets.map((secret) => (
              <p key={secret.name}>{`${secret.name}: ${translateStatus(secret.status)}`}</p>
            ))}
            {settingsData.collection_schedules.map((schedule) => (
              <div key={schedule.source_id}>
                <label>
                  <input
                    type="checkbox"
                    name={`collection_enabled_${schedule.source_id}`}
                    defaultChecked={schedule.enabled}
                  />
                  {`采集计划 ${schedule.source_id}`}
                </label>
                <input
                  name={`collection_run_at_${schedule.source_id}`}
                  defaultValue={schedule.run_at}
                />
              </div>
            ))}
            <label>
              <input
                type="checkbox"
                name="github_search_auto_research"
                defaultChecked={settingsData.github_search_auto_research}
              />
              GitHub 搜索结果自动逐仓库研究
            </label>
            <p>开启后，每个新增或发生变化的 GitHub 仓库都会创建独立主题，并分别调用研究模型生成摘要。</p>
            <label>
              <input
                type="checkbox"
                name="brief_schedule_enabled"
                defaultChecked={settingsData.brief_schedule.enabled}
              />
              启用简报计划
            </label>
            <label>
              简报计划时间
              <input
                name="brief_schedule_run_at"
                defaultValue={settingsData.brief_schedule.run_at}
              />
            </label>
            <button type="submit">保存设置</button>
          </form>
        ) : null}
      </section>
      <section className="workspace-panel library-panel">
        <h2>独立主题</h2>
        <PaginatedList items={topics.data?.data ?? []} pageSize={4} renderItem={(topic) => (
          <li key={topic.topic_id}>
            <div className="card-heading-row">
              <h3>{topic.title}</h3>
              <button
                className="danger-button"
                type="button"
                disabled={deletingTopicId === topic.topic_id}
                aria-label={`删除主题 ${topic.title}`}
                onClick={() => deleteTopic(topic.topic_id, topic.title)}
              >
                {deletingTopicId === topic.topic_id ? "删除中..." : "删除"}
              </button>
            </div>
            <p>{`研究状态：${translateStatus(topic.research_status)}`}</p>
            <button type="button" aria-label={`运行研究 ${topic.title}`} onClick={() => runResearch(topic.topic_id)}>运行研究</button>
            <label>
              深度研判问题
              <input
                value={deepDiveQueries[topic.topic_id] ?? ""}
                onChange={(event) => setDeepDiveQueries({
                  ...deepDiveQueries,
                  [topic.topic_id]: event.target.value
                })}
              />
            </label>
            <button
              type="button"
              disabled={!deepDiveQueries[topic.topic_id]?.trim()}
              aria-label={`生成深度研判 ${topic.title}`}
              onClick={() => generateDeepDive(topic.topic_id)}
            >
              生成深度研判
            </button>
            {topic.latest_conclusion ? (
              <>
                <p>{topic.latest_conclusion.summary}</p>
                <p>{topic.latest_conclusion.confidence_level ?? "未知置信度"}</p>
              </>
            ) : null}
            {!topic.latest_conclusion && topic.latest_research ? (
              <details><summary>查看确定性事实</summary><ul>{topic.latest_research.deterministic_facts.map((fact) => (
                <li key={`${topic.topic_id}-${fact.statement}`}>
                  <p>{fact.statement}</p>
                </li>
              ))}</ul></details>
            ) : null}
            <details>
              <summary>{`查看来源信息（${topic.relationships.length}）`}</summary>
              <ul className="source-detail-list">{topic.relationships.map((relationship) => (
                <li key={relationship.relationship_id}>
                  <p><strong>{relationship.signal.title}</strong></p>
                  <p>{`来源 ID：${relationship.signal.source_id}`}</p>
                  <p>{`项目地址：${relationship.signal.evidence_url || relationship.signal.canonical_url}`}</p>
                  {relationship.signal.latest_snapshot?.adoption_signals ? (
                    <p>{`热度指标：Star ${relationship.signal.latest_snapshot.adoption_signals.stars ?? 0}，Fork ${relationship.signal.latest_snapshot.adoption_signals.forks ?? 0}，排名 ${relationship.signal.latest_snapshot.adoption_signals.rank ?? "-"}，更新时间 ${relationship.signal.latest_snapshot.adoption_signals.updated_at ?? "-"}`}</p>
                  ) : null}
                  {relationship.signal.latest_snapshot?.excerpt ? <p>{`摘要：${relationship.signal.latest_snapshot.excerpt}`}</p> : null}
                  <p>{`状态：${translateStatus(relationship.method)} / ${translateStatus(relationship.review_status)}`}</p>
                  <p>{`说明：${relationship.reason}`}</p>
                </li>
              ))}</ul>
            </details>
          </li>
        )} />
      </section>
    </main>
  );
}


export default function App() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } }
  });

  return (
    <QueryClientProvider client={queryClient}>
      <AppShell />
    </QueryClientProvider>
  );
}
