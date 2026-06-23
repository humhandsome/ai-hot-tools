import { useEffect, useMemo, useRef, useState } from "react";

import { ToolCard } from "./components/ToolCard";
import { ApiResponse, AITool } from "./types";
import "./styles.css";

type SearchResponse = {
  tools: AITool[];
  query: {
    topic: string;
    created_since: string;
    per_page: number;
    url: string;
  };
};

async function fetchApi<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init);
  if (!response.ok) {
    const payload = await response.json().catch(() => null) as {
      detail?: string;
      error?: { message?: string };
    } | null;
    throw new Error(
      payload?.detail
      ?? payload?.error?.message
      ?? `请求失败：HTTP ${response.status}`
    );
  }
  return response.json() as Promise<T>;
}

function formatToday() {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "long",
    day: "numeric",
    weekday: "long"
  }).format(new Date());
}

function defaultCreatedSince() {
  const date = new Date();
  date.setDate(date.getDate() - 7);
  return date.toISOString().slice(0, 10);
}

export default function App() {
  const searchCache = useRef(new Map<string, SearchResponse>());
  const [tools, setTools] = useState<AITool[]>([]);
  const [searching, setSearching] = useState(false);
  const [showSearchConfig, setShowSearchConfig] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [topic, setTopic] = useState("ai");
  const [createdSince, setCreatedSince] = useState(defaultCreatedSince);
  const [perPage, setPerPage] = useState(30);

  function searchCacheKey() {
    return JSON.stringify({
      topic: topic.trim() || "ai",
      created_since: createdSince || null,
      per_page: perPage
    });
  }

  async function searchTrendingTools(options?: { silent?: boolean }) {
    const cacheKey = searchCacheKey();
    const cached = searchCache.current.get(cacheKey);
    if (cached) {
      setTools(cached.tools);
      setError(null);
      setNotice(
        `已使用缓存结果：主题 ${cached.query.topic}，创建时间不早于 ${cached.query.created_since}，共 ${cached.tools.length} 个项目。`
      );
      return;
    }

    setSearching(true);
    setError(null);
    if (!options?.silent) {
      setNotice(null);
    }
    try {
      const payload = await fetchApi<ApiResponse<SearchResponse>>("/api/v1/trending-tools/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic: topic.trim() || "ai",
          created_since: createdSince || null,
          per_page: perPage
        })
      });
      searchCache.current.set(cacheKey, payload.data);
      setTools(payload.data.tools);
      setNotice(
        `${options?.silent ? "已自动完成默认搜索" : "已完成 GitHub 搜索"}：主题 ${payload.data.query.topic}，创建时间不早于 ${payload.data.query.created_since}，本次返回 ${payload.data.tools.length} 个项目。`
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "搜索 GitHub 项目失败。");
    } finally {
      setSearching(false);
    }
  }

  useEffect(() => {
    void searchTrendingTools({ silent: true });
  }, []);

  const filteredTools = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) {
      return tools;
    }
    return tools.filter((tool) => (
      tool.name.toLowerCase().includes(query)
      || tool.fullName.toLowerCase().includes(query)
      || tool.description.toLowerCase().includes(query)
      || tool.topics.some((topic) => topic.toLowerCase().includes(query))
      || (tool.language ?? "").toLowerCase().includes(query)
    ));
  }, [searchQuery, tools]);

  const featuredTools = searchQuery ? [] : filteredTools.slice(0, 3);
  const otherTools = filteredTools.slice(featuredTools.length);

  return (
    <div className="app-shell">
      <div className="hero-glow" aria-hidden="true" />
      <header className="hero">
        <div className="date-pill">
          <span aria-hidden="true">◇</span>
          <span>{formatToday()}</span>
        </div>
        <p className="eyebrow">GitHub AI Hotspot</p>
        <h1>Daily AI Recommendations</h1>
        <p className="hero-copy">
          使用 GitHub 仓库搜索能力，按创建时间筛选最近出现的热门 AI 工具、Agent、导航与开发资源。
        </p>

        <div className="hero-actions">
          <label className="search-box">
            <span aria-hidden="true">⌕</span>
            <input
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              placeholder="搜索工具、主题、语言或简介..."
              aria-label="搜索工具、主题、语言或简介"
            />
          </label>
          <button
            type="button"
            className="secondary-action"
            aria-expanded={showSearchConfig}
            aria-controls="search-config-panel"
            onClick={() => {
              setShowSearchConfig((value) => !value);
            }}
          >
            {showSearchConfig ? "收起搜索配置" : "搜索配置"}
          </button>
          <button
            type="button"
            className="primary-action"
            onClick={() => {
              void searchTrendingTools();
            }}
            disabled={searching}
          >
            {searching ? "搜索中..." : "搜索 GitHub 热门 AI 工具"}
          </button>
          <button
            type="button"
            className="secondary-action"
            onClick={() => {
              setTools([]);
              setNotice(null);
              setError(null);
              setSearchQuery("");
            }}
            disabled={searching}
          >
            清空结果
          </button>
        </div>

        {showSearchConfig ? (
          <div
            className="collect-controls"
            id="search-config-panel"
            aria-label="GitHub 搜索参数"
          >
            <label>
              <span>主题关键词</span>
              <input
                type="text"
                value={topic}
                onChange={(event) => setTopic(event.target.value)}
                placeholder="例如 ai"
                aria-label="主题关键词"
              />
            </label>
            <label>
              <span>创建时间不早于</span>
              <input
                type="date"
                value={createdSince}
                onChange={(event) => setCreatedSince(event.target.value)}
                aria-label="创建时间不早于"
              />
            </label>
            <label>
              <span>每次拉取数量</span>
              <select
                value={perPage}
                onChange={(event) => setPerPage(Number(event.target.value))}
                aria-label="每次拉取数量"
              >
                <option value={10}>10</option>
                <option value={30}>30</option>
                <option value={50}>50</option>
                <option value={100}>100</option>
              </select>
            </label>
          </div>
        ) : null}
      </header>

      <main className="content">
        {error ? (
          <section className="alert alert-error" role="alert">
            <strong>加载失败</strong>
            <p>{error}</p>
          </section>
        ) : null}

        {notice ? (
          <section className="alert alert-info" role="status">
            <strong>搜索完成</strong>
            <p>{notice}</p>
          </section>
        ) : null}

        {searching ? (
          <section className="skeleton-grid" aria-label="正在加载热门工具">
            {Array.from({ length: 8 }, (_, index) => (
              <div className="skeleton-card" key={index} />
            ))}
          </section>
        ) : (
          <>
            {featuredTools.length > 0 ? (
              <section className="featured-section" aria-labelledby="featured-heading">
                <div className="section-title">
                  <span aria-hidden="true">✦</span>
                  <h2 id="featured-heading">Today's Top Picks</h2>
                </div>
                <div className="featured-list">
                  {featuredTools.map((tool) => (
                    <ToolCard key={tool.id} tool={tool} featured />
                  ))}
                </div>
              </section>
            ) : null}

            {otherTools.length > 0 ? (
              <section aria-labelledby="tools-heading">
                <div className="section-title">
                  <span aria-hidden="true">#</span>
                  <h2 id="tools-heading">{searchQuery ? "Search Results" : "More Trending Tools"}</h2>
                </div>
                <div className="tool-grid">
                  {otherTools.map((tool) => (
                    <ToolCard key={tool.id} tool={tool} />
                  ))}
                </div>
              </section>
            ) : null}

            {filteredTools.length === 0 ? (
              <section className="empty-state">
                <div className="empty-icon" aria-hidden="true">GH</div>
                <h2>暂无工具</h2>
                <p>
                  {searchQuery
                    ? `没有找到与“${searchQuery}”匹配的工具。`
                    : "还没有搜索结果。点击上方按钮搜索 GitHub 热门 AI 工具。"}
                </p>
              </section>
            ) : null}
          </>
        )}
      </main>
    </div>
  );
}
