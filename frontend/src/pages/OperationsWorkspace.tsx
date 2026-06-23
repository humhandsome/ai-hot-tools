import { useState, FormEvent } from "react";
import { useSources, useJobs, useOperations, useResearchRuns, useSettings, useSignals, useTopics } from "../api/hooks";
import { fetchApi } from "../api/client";
import { translateStatus, formatProviderStatus, buildGitHubSearchUrl } from "../utils";
import { PaginatedList } from "../components/PaginatedList";

export function OperationsWorkspace() {
  const sources = useSources();
  const jobs = useJobs();
  const operations = useOperations();
  const researchRuns = useResearchRuns();
  const settings = useSettings();
  const signals = useSignals();
  const topics = useTopics();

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

  const generatedGitHubSearchUrl = buildGitHubSearchUrl(
    githubSearch.keyword,
    githubSearch.topic,
    githubSearch.sort,
    githubSearch.order,
    githubSearch.recentDays,
    githubSearch.timeField
  );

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

  return (
    <div style={{ display: "block" }}>
      <section className="workspace-panel operations-panel source-panel" style={{ display: "block", marginBottom: "1rem" }}>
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
          <button className="primary-button" type="submit">添加来源</button>
        </form>
        <PaginatedList items={sources.data?.data ?? []} pageSize={4} renderItem={(source) => (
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
              className="primary-button"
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

      <section className="workspace-panel operations-panel" style={{ display: "block", marginBottom: "1rem" }}>
        <h2>任务队列</h2>
        <PaginatedList
          items={jobs.data?.data ?? []}
          pageSize={6}
          renderItem={(job) => <li key={job.job_id}>{translateStatus(job.job_type)}: <span>{translateStatus(job.status)}</span>{job.last_error ? ` - ${job.last_error}` : ""}</li>}
        />
      </section>

      <section className="workspace-panel operations-panel overview-panel" style={{ display: "block", marginBottom: "1rem" }}>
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

      <section className="workspace-panel operations-panel" style={{ display: "block", marginBottom: "1rem" }}>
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
    </div>
  );
}
