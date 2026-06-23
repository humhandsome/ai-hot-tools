import { useState } from "react";
import { useDailyBriefs, useJobs } from "../api/hooks";
import { fetchApi } from "../api/client";
import { translateStatus } from "../utils";
import { PaginatedList } from "../components/PaginatedList";

export function BriefingWorkspace() {
  const dailyBriefs = useDailyBriefs();
  const jobs = useJobs();
  
  const [selectedBriefId, setSelectedBriefId] = useState<number | null>(null);
  const [briefGenerationStatus, setBriefGenerationStatus] = useState("");
  const [isGeneratingBrief, setIsGeneratingBrief] = useState(false);
  const [deletingBriefId, setDeletingBriefId] = useState<number | null>(null);
  const [actionNotice, setActionNotice] = useState<{ message: string; error: boolean } | null>(null);

  const briefItems = dailyBriefs.data?.data ?? [];
  const latestBrief = [...briefItems].sort((left, right) => right.briefing_date.localeCompare(left.briefing_date))[0];
  const selectedBrief = briefItems.find((brief) => brief.brief_id === selectedBriefId) ?? latestBrief;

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

  return (
    <div className="workspace-panel briefing-panel brief-panel" style={{ display: "block" }}>
      {actionNotice ? (
        <p className={`notice ${actionNotice.error ? "notice-error" : ""}`} role="status">
          {actionNotice.message}
        </p>
      ) : null}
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
        <div className="brief-content" key={brief.brief_id}>
          <div className="brief-date-row" style={{ borderBottom: "1px solid var(--color-border)", paddingBottom: "var(--spacing-md)", marginBottom: "var(--spacing-lg)" }}>
            <h3 style={{ color: "var(--color-text)", margin: 0, fontSize: "1.25rem" }}>{`${brief.briefing_date} · 简报 #${brief.brief_id}`}</h3>
            <div className="heading-actions">
              <span className="status-badge">{`观察列表：${translateStatus(brief.sections.watchlist_developments.state)}`}</span>
              <button
                className="danger-button"
                type="button"
                disabled={deletingBriefId === brief.brief_id}
                aria-label={`删除简报 ${brief.briefing_date}`}
                onClick={() => deleteDailyBrief(brief.brief_id, brief.briefing_date)}
              >
                {deletingBriefId === brief.brief_id ? "删除中..." : "删除简报"}
              </button>
            </div>
          </div>
          {brief.sections.top_intelligence.length ? (
            <div className="bento-grid">
              {brief.sections.top_intelligence.map((item) => (
                <div className="bento-item" key={item.brief_item_id}>
                  <h4>
                    {item.project_url ? (
                      <a href={item.project_url} target="_blank" rel="noopener noreferrer" style={{ color: "var(--color-primary-hover)", textDecoration: "none" }}>
                        {item.title}
                      </a>
                    ) : item.title}
                  </h4>
                  <p>{item.summary}</p>
                </div>
              ))}
            </div>
          ) : <p className="empty-state" style={{ color: "var(--color-text-muted)" }}>暂无重点情报</p>}
        </div>
      )} />
    </div>
  );
}
