import { useState, useRef, useEffect } from "react";
import { useSignals, useSignalDetail, useDeepDives, useTopics, useJobs, useResearchRuns, useSettings, useDailyBriefs } from "../api/hooks";
import { fetchApi } from "../api/client";
import { translateStatus, groupSignalsByCollectionDate } from "../utils";
import { PaginatedList } from "../components/PaginatedList";
import { SignalSourceGroupSection } from "../components/SignalSourceGroupSection";
import { useSources } from "../api/hooks";

export function LibraryWorkspace() {
  const sources = useSources();
  const signals = useSignals();
  const topics = useTopics();
  const deepDives = useDeepDives();
  const jobs = useJobs();
  const researchRuns = useResearchRuns();
  const settings = useSettings();
  const dailyBriefs = useDailyBriefs();

  const [selectedSignalId, setSelectedSignalId] = useState<number | null>(null);
  const signalDetailRef = useRef<HTMLElement | null>(null);
  const [deepDiveQueries, setDeepDiveQueries] = useState<Record<number, string>>({});
  const [deletingTopicId, setDeletingTopicId] = useState<number | null>(null);
  const [actionNotice, setActionNotice] = useState<{ message: string; error: boolean } | null>(null);

  const signalDetail = useSignalDetail(selectedSignalId);
  const sourceItems = sources.data?.data ?? [];
  const sourceNames = new Map(sourceItems.map((source) => [source.source_id, source.name]));
  const signalDateGroups = groupSignalsByCollectionDate(signals.data?.data ?? [], sourceNames);
  const deepDiveItems = deepDives.data?.data ?? [];

  useEffect(() => {
    if (signalDetail.data?.data) {
      signalDetailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [signalDetail.data]);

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

  return (
    <div style={{ display: "block" }}>
      {actionNotice ? (
        <p className={`notice ${actionNotice.error ? "notice-error" : ""}`} role="status">
          {actionNotice.message}
        </p>
      ) : null}
      
      <section className="workspace-panel library-panel" style={{ display: "block" }}>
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

      {deepDiveItems.length ? (
        <section className="workspace-panel library-panel" style={{ display: "block" }}>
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

      <section className="workspace-panel library-panel" style={{ display: "block" }}>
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
            <button className="primary-button" type="button" aria-label={`运行研究 ${topic.title}`} onClick={() => runResearch(topic.topic_id)}>运行研究</button>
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
              className="primary-button"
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
    </div>
  );
}
