import { SignalSummary, SignalDateGroup } from "../types";

export function translateStatus(value: string | null | undefined): string {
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

export function formatProviderStatus(name: string, status: string): string {
  return `提供方 ${name}: ${translateStatus(status)}`;
}

export function buildGitHubSearchUrl(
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

export const collectionDateFormatter = new Intl.DateTimeFormat("zh-CN", {
  timeZone: "Asia/Shanghai",
  year: "numeric",
  month: "2-digit",
  day: "2-digit"
});

export const collectionTimeFormatter = new Intl.DateTimeFormat("zh-CN", {
  timeZone: "Asia/Shanghai",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false
});

export const maxVisibleSignalsPerSource = 3;

export function collectionDateParts(value: string): { key: string; label: string } {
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

export function groupSignalsByCollectionDate(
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
