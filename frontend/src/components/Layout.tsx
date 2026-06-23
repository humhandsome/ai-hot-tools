import { ReactNode } from "react";
import { useHealthCheck } from "../api/hooks";
import { Workspace } from "../types";

export function Layout({ 
  activeWorkspace, 
  switchWorkspace, 
  children 
}: { 
  activeWorkspace: Workspace;
  switchWorkspace: (workspace: Workspace) => void;
  children: ReactNode;
}) {
  const health = useHealthCheck();

  return (
    <div className={`workspace-${activeWorkspace}`}>
      <header className="app-header">
        <div className="brand-section">
          <span className="eyebrow">AI Hotspot</span>
          <h1 className="brand">Intelligence Platform</h1>
        </div>
        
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

        <div className="status-section">
          <p className={`service-status ${health.isError ? "is-error" : ""}`}>
            <span aria-hidden="true" />
            {health.isSuccess
              ? "🟢 运行正常"
              : health.isError
                ? "🔴 服务中断"
                : "⚪ 检查中..."}
          </p>
        </div>
      </header>
      <main>
        {children}
      </main>
    </div>
  );
}
