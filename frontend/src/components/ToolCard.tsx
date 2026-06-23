import { AITool } from "../types";

type ToolCardProps = {
  tool: AITool;
  featured?: boolean;
};

function formatNumber(value: number) {
  if (value >= 1_000_000) {
    return `${(value / 1_000_000).toFixed(1)}m`;
  }
  if (value >= 1000) {
    return `${(value / 1000).toFixed(1)}k`;
  }
  return String(value);
}

function formatDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return new Intl.DateTimeFormat("zh-CN", {
    year: "numeric",
    month: "short",
    day: "numeric"
  }).format(date);
}

export function ToolCard({ tool, featured = false }: ToolCardProps) {
  return (
    <article className={featured ? "tool-card tool-card-featured" : "tool-card"}>
      <div className="tool-card-bg-mark" aria-hidden="true">GH</div>
      <div className="tool-card-header">
        <img
          src={tool.ownerAvatar}
          alt={`${tool.fullName} owner`}
          className={featured ? "tool-avatar tool-avatar-large" : "tool-avatar"}
          loading="lazy"
        />
        <div className="tool-title-block">
          <h3 title={tool.name}>{tool.name}</h3>
          <p title={tool.fullName}>{tool.fullName}</p>
        </div>
        <a
          href={tool.url}
          target="_blank"
          rel="noopener noreferrer"
          className="repo-link"
          aria-label={`打开 GitHub 仓库 ${tool.fullName}`}
        >
          ↗
        </a>
      </div>

      <p className={featured ? "tool-description featured-description" : "tool-description"}>
        {tool.description || "该仓库暂未提供简介。"}
      </p>

      <div className="topic-row">
        {tool.topics.slice(0, featured ? 8 : 5).map((topic) => (
          <span key={topic} className="topic-pill">{topic}</span>
        ))}
        {tool.language ? <span className="topic-pill topic-language">{tool.language}</span> : null}
      </div>

      <footer className="tool-meta">
        <span title="Stars">★ {formatNumber(tool.stars)}</span>
        <span title="Forks">⑂ {formatNumber(tool.forks)}</span>
        <span title="Updated">更新 {formatDate(tool.updatedAt)}</span>
      </footer>
    </article>
  );
}
