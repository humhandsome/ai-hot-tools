import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import App from "./App";


const scrollIntoViewMock = vi.fn();
Object.defineProperty(HTMLElement.prototype, "scrollIntoView", {
  configurable: true,
  value: scrollIntoViewMock
});


afterEach(() => {
  scrollIntoViewMock.mockClear();
  vi.unstubAllGlobals();
});


test("shows the operational intelligence service status", async () => {
  const responses: Record<string, unknown> = {
    "/api/v1/health": {
      data: {
        service: "operational-intelligence-loop",
        status: "ok"
      },
      meta: {}
    },
    "/api/v1/sources": { data: [], meta: {} },
    "/api/v1/jobs": { data: [], meta: {} },
    "/api/v1/candidate-signals": { data: [], meta: {} },
    "/api/v1/operations": { data: [], meta: {} },
    "/api/v1/intelligence-topics": { data: [], meta: {} },
    "/api/v1/research-runs": { data: [], meta: { provider: { name: "fixture", credential_status: "not_required" } } },
    "/api/v1/daily-briefs": { data: [], meta: {} },
    "/api/v1/deep-dives": { data: [], meta: {} },
    "/api/v1/watchlist": { data: [], meta: {} },
    "/api/v1/settings": {
      data: {
        briefing_window_hours: 48,
        research_model_id: "deepseek-chat",
        deep_dive_provider: "fixture",
        deep_dive_model_id: "fixture-deep-dive",
        brief_min_evidence_strength: 0.2,
        brief_min_practical_impact: 0.2,
        collection_schedules: [],
        brief_schedule: { enabled: false, run_at: "09:30" },
        required_secrets: [{ name: "deepseek", reference_name: "env:DEEPSEEK_API_KEY", status: "missing" }]
      },
      meta: {}
    }
  };
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (input: string) => ({
      ok: true,
      json: async () => responses[input]
    }))
  );

  render(<App />);

  expect(
    await screen.findByText("情报闭环运行正常")
  ).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "今日简报" })).toHaveAttribute("aria-current", "page");
});


test("shows sources jobs candidate signals briefs research and operations", async () => {
  const responses: Record<string, unknown> = {
    "/api/v1/health": {
      data: { service: "operational-intelligence-loop", status: "ok" },
      meta: {}
    },
    "/api/v1/sources": {
      data: [
        { source_id: "github-changelog", name: "GitHub Changelog", enabled: true, collection_count: 2, failure_count: 1, last_error: "Redacted adapter failure." },
        { source_id: "arxiv-ai", name: "arXiv AI", enabled: false, collection_count: 1, failure_count: 0, last_error: null }
      ],
      meta: {}
    },
    "/api/v1/jobs": {
      data: [{ job_id: 1, job_type: "collect_source", status: "completed", last_error: null }],
      meta: { pagination: { page: 1, page_size: 20, total_items: 1, total_pages: 1 } }
    },
    "/api/v1/candidate-signals": {
      data: [
        { signal_id: 1, source_id: "github-changelog", title: "Copilot adds agent capability", first_observed_at: "2026-06-09T10:00:00Z" },
        { signal_id: 2, source_id: "arxiv-ai", title: "Agent benchmark study", first_observed_at: "2026-06-09T11:00:00Z" },
        { signal_id: 3, source_id: "github-changelog", title: "VS Code adds Copilot agent edit loop", first_observed_at: "2026-06-09T09:00:00Z" },
        { signal_id: 4, source_id: "github-changelog", title: "Copilot coding agent CLI support", first_observed_at: "2026-06-09T08:30:00Z" },
        { signal_id: 5, source_id: "github-changelog", title: "Copilot workspace automation", first_observed_at: "2026-06-09T08:00:00Z" },
        { signal_id: 6, source_id: "github-changelog", title: "Earlier Copilot update", first_observed_at: "2026-06-08T10:00:00Z" },
        { signal_id: 7, source_id: "github-changelog", title: "Initial Copilot preview", first_observed_at: "2026-06-07T10:00:00Z" }
      ],
      meta: {}
    },
    "/api/v1/candidate-signals/1": {
      data: {
        signal_id: 1,
        title: "Copilot adds agent capability",
        eligibility: {
          eligible: true,
          time_basis: "source_publication",
          confidence_reason: "Reliable source publication time is available.",
          effective_at: "2026-06-09T10:00:00Z",
          window_hours: 48
        },
        developments: [
          {
            development_id: 1,
            signal_id: 1,
            rule_id: "material-content-change",
            reason: "Material content changed by 18 characters; configured threshold is 10.",
            occurred_at: "2026-06-09T10:00:00Z",
            metadata: {
              compared_snapshot_ids: [11, 12],
              thresholds: {
                minimum_changed_characters: 10
              }
            }
          }
        ]
      },
      meta: {}
    },
    "/api/v1/operations": {
      data: [{ operation_id: 1, operation_type: "collect_source", status: "completed", details: { created: 1, changed: 0, unchanged: 0 } }],
      meta: {
        summary: {
          collection_changes: { created: 1, changed: 0, unchanged: 0 },
          developments: { total: 2 },
          research_coverage: { completed: 1, needs_review: 1, failed: 0 },
          job_retries: { retried_jobs: 1 },
          model_usage: { total_estimated_cost_usd: 0.0021 },
          retention_runs: { completed: 1, skipped: 0 },
          failures: { count: 1 }
        }
      }
    },
    "/api/v1/research-runs": {
      data: [
        {
          research_run_id: 1,
          topic_title: "GitHub Copilot Agents",
          status: "completed",
          provider: "fixture",
          model_id: "fixture-research",
          prompt_version: "v1",
          priority: { score: 0.91, threshold: 0.6, decision: "needs_review_candidate" },
          conclusion: {
            title: "GitHub expands Copilot coding agent workflows",
            summary: "GitHub moved Copilot coding agents further into the VS Code workflow.",
            confidence_level: "high",
            suggested_action: "Evaluate the coding agent workflow in VS Code."
          },
          deterministic_facts: [],
          llm_calls: [{ llm_call_id: 1, thinking_mode: "standard", input_tokens: 120, output_tokens: 80 }],
          last_error: null
        },
        {
          research_run_id: 2,
          topic_title: "Claude API Limits",
          status: "needs_review",
          provider: "fixture",
          model_id: "fixture-research",
          prompt_version: "v1",
          priority: { score: 0.72, threshold: 0.6, decision: "needs_review_candidate" },
          conclusion: null,
          deterministic_facts: [
            { statement: "Anthropic expands Claude API context window limits.", evidence_snapshot_ids: [3] }
          ],
          llm_calls: [{ llm_call_id: 2, thinking_mode: "standard", input_tokens: 20, output_tokens: 5 }],
          last_error: "Unknown evidence snapshot id: 999"
        }
      ],
      meta: { provider: { name: "fixture", credential_status: "not_required" } }
    },
    "/api/v1/daily-briefs": {
      data: [
        {
          brief_id: 1,
          briefing_date: "2026-06-09",
          coverage_note: {
            source_coverage: { configured_sources: 2, enabled_sources: 2, sources_in_brief: 1 },
            research_coverage: { completed: 1, needs_review: 1, failed: 0 },
            material_failures: []
          },
          sections: {
            top_intelligence: [
              {
                brief_item_id: 1,
                topic_id: 1,
                title: "GitHub expands Copilot coding agent workflows",
                summary: "GitHub moved Copilot coding agents further into the VS Code workflow.",
                project_url: "https://example.com/copilot-agent",
                confidence_level: "high",
                suggested_action: "Evaluate the coding agent workflow in VS Code.",
                evidence_snapshot_ids: [1, 2],
                dimensions: {
                  practical_impact: 0.85,
                  evidence_strength: 1,
                  development_importance: 0.2,
                  freshness: 1,
                  adoption_signal: 0.5
                },
                historical_relationships: [
                  {
                    relationship_id: 1,
                    signal_id: 1,
                    title: "Copilot adds agent capability",
                    review_status: "confirmed",
                    method: "confirmed_research",
                    reason: "Research confirmed the topic."
                  }
                ],
                facts: [
                  {
                    statement: "Copilot coding agent support arrives in VS Code.",
                    evidence_snapshot_ids: [1]
                  }
                ]
              }
            ],
            watchlist_developments: {
              state: "not_configured",
              items: []
            },
            needs_review: [
              {
                brief_item_id: 2,
                topic_id: 2,
                title: "Claude API Limits",
                summary: "Research requires review before becoming AI Hotspot Intelligence.",
                confidence_level: null,
                suggested_action: null,
                evidence_snapshot_ids: [3],
                dimensions: {
                  practical_impact: 0.45,
                  evidence_strength: 0.55,
                  development_importance: 0.2,
                  freshness: 1,
                  adoption_signal: 0.2
                },
                historical_relationships: [
                  {
                    relationship_id: 3,
                    signal_id: 3,
                    title: "Claude API expands context window",
                    review_status: "seeded",
                    method: "seed_signal",
                    reason: "Seeded a new Intelligence Topic from the first Candidate Signal."
                  }
                ],
                facts: [
                  {
                    statement: "Anthropic expands Claude API context window limits.",
                    evidence_snapshot_ids: [3]
                  }
                ]
              }
            ]
          }
        }
      ],
      meta: {}
    },
    "/api/v1/deep-dives": {
      data: [
        {
          deep_dive_id: 1,
          topic_id: 1,
          version: 1,
          status: "completed",
          query: "official docs and benchmark comparisons",
          report: {
            title: "Deep Dive: GitHub Copilot Agents",
            summary: "Expanded context for the selected Intelligence Topic.",
            confirmed_facts: [
              {
                statement: "Copilot coding agent support arrives in VS Code.",
                evidence_snapshot_ids: [1]
              }
            ],
            risks: ["The workflow may still depend on evolving editor integrations."],
            unresolved_questions: ["How stable is the coding-agent tool execution interface?"]
          },
          last_error: null
        },
        {
          deep_dive_id: 2,
          topic_id: 2,
          version: 2,
          status: "failed",
          query: "unsupported source",
          report: {},
          last_error: "Unsupported deep-dive source kind: browser"
        }
      ],
      meta: {}
    },
    "/api/v1/watchlist": {
      data: [
        {
          entry_id: 1,
          term: "Copilot",
          kind: "keyword",
          topic_id: 1
        }
      ],
      meta: {}
    },
    "/api/v1/settings": {
      data: {
        briefing_window_hours: 48,
        research_model_id: "fixture-research",
        deep_dive_provider: "fixture",
        deep_dive_model_id: "fixture-deep-dive",
        brief_min_evidence_strength: 0.2,
        brief_min_practical_impact: 0.2,
        collection_schedules: [
          { source_id: "github-changelog", enabled: true, run_at: "09:30" }
        ],
        brief_schedule: { enabled: true, run_at: "10:00" },
        required_secrets: [{ name: "deepseek", reference_name: "env:DEEPSEEK_API_KEY", status: "configured" }]
      },
      meta: {}
    },
    "/api/v1/intelligence-topics": {
      data: [
        {
          topic_id: 1,
          title: "GitHub Copilot Agents",
          research_status: "completed",
          latest_conclusion: {
            title: "GitHub expands Copilot coding agent workflows",
            summary: "GitHub moved Copilot coding agents further into the VS Code workflow.",
            confidence_level: "high",
            suggested_action: "Evaluate the coding agent workflow in VS Code.",
            evidence_snapshot_ids: [1, 2],
            facts: []
          },
          latest_research: {
            deterministic_facts: []
          },
          relationships: [
            {
              relationship_id: 1,
              signal_id: 1,
              method: "seed_signal",
              review_status: "seeded",
              reason: "Seeded a new Intelligence Topic from the first Candidate Signal.",
              signal: {
                signal_id: 1,
                title: "Copilot adds agent capability",
                canonical_url: "https://example.com/copilot-agent"
              }
            },
            {
              relationship_id: 2,
              signal_id: 2,
              method: "deterministic_embedding",
              review_status: "proposed",
              reason: "shared_entities=agent,copilot; title_similarity=0.71; entity_overlap=0.62; embedding_similarity=1.00; threshold=0.45.",
              signal: {
                signal_id: 2,
                title: "VS Code adds Copilot agent edit loop",
                canonical_url: "https://example.com/copilot-agent-loop"
              }
            }
          ]
        },
        {
          topic_id: 2,
          title: "Claude API Limits",
          research_status: "needs_review",
          latest_conclusion: null,
          latest_research: {
            deterministic_facts: [
              {
                statement: "Anthropic expands Claude API context window limits.",
                evidence_snapshot_ids: [3]
              }
            ]
          },
          relationships: [
            {
              relationship_id: 3,
              signal_id: 3,
              method: "seed_signal",
              review_status: "seeded",
              reason: "Seeded a new Intelligence Topic from the first Candidate Signal.",
              signal: {
                signal_id: 3,
                title: "Claude API expands context window",
                canonical_url: "https://example.com/claude-api"
              }
            }
          ]
        }
      ],
      meta: {}
    }
  };
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (input: string) => ({
      ok: true,
      json: async () => responses[input]
    }))
  );

  render(<App />);

  expect(await screen.findByDisplayValue("GitHub Changelog")).toBeInTheDocument();
  expect(await screen.findByRole("button", { name: "查看详情 Copilot adds agent capability" })).toBeInTheDocument();
  const signalLibrary = screen.getByRole("heading", { name: "信号库" }).closest("section");
  expect(signalLibrary).not.toBeNull();
  const signalLibraryQueries = within(signalLibrary as HTMLElement);
  expect(await screen.findByRole("heading", { name: "2026年6月9日" })).toBeInTheDocument();
  expect(await screen.findByRole("heading", { name: "2026年6月8日" })).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "2026年6月7日" })).not.toBeInTheDocument();
  expect(await screen.findAllByRole("heading", { name: "GitHub Changelog" })).toHaveLength(2);
  expect(await screen.findByRole("heading", { name: "arXiv AI" })).toBeInTheDocument();
  expect(await screen.findByText("采集于 19:00")).toBeInTheDocument();
  expect(screen.queryByText("Copilot workspace automation")).not.toBeInTheDocument();
  fireEvent.click(await signalLibraryQueries.findByRole("button", { name: "展开剩余 1 条" }));
  expect(await screen.findByText("Copilot workspace automation")).toBeInTheDocument();
  expect(await screen.findAllByText("已完成")).toHaveLength(4);
  expect(await screen.findByText("已启用")).toBeInTheDocument();
  expect(await screen.findByText("采集次数 2，失败次数 1")).toBeInTheDocument();
  expect(await screen.findByText("Redacted adapter failure.")).toBeInTheDocument();
  expect(await screen.findByText("新增 1，变化 0，未变 0")).toBeInTheDocument();
  expect(await screen.findByText("发展事件 2")).toBeInTheDocument();
  expect(await screen.findByText("研究覆盖 1 已完成 / 1 待复核 / 0 失败")).toBeInTheDocument();
  expect(await screen.findByText("任务重试 1")).toBeInTheDocument();
  expect(await screen.findByText("模型成本 0.0021")).toBeInTheDocument();
  expect(await screen.findByText("归档清理 1 已完成 / 0 已跳过")).toBeInTheDocument();
  expect(await screen.findByText("失败数 1")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "查看详情 Copilot adds agent capability" }));
  expect(await screen.findByText("当前可进入简报")).toBeInTheDocument();
  expect(await screen.findByText("时间依据：来源发布时间")).toBeInTheDocument();
  expect(await screen.findByText("变化规则：material-content-change")).toBeInTheDocument();
  expect(await screen.findByText("Material content changed by 18 characters; configured threshold is 10.")).toBeInTheDocument();
  expect(await screen.findByText("对比快照：11 vs 12")).toBeInTheDocument();
  expect(await screen.findByText("阈值：minimum_changed_characters 10")).toBeInTheDocument();
  expect(scrollIntoViewMock).toHaveBeenCalledWith({ behavior: "smooth", block: "start" });
  expect(await screen.findByText("提供方 fixture: 不需要")).toBeInTheDocument();
  expect(await screen.findAllByText("GitHub moved Copilot coding agents further into the VS Code workflow.")).toHaveLength(3);
  expect(await screen.findByText("Unknown evidence snapshot id: 999")).toBeInTheDocument();
  expect(await screen.findAllByText("Anthropic expands Claude API context window limits.")).toHaveLength(1);
  expect(await screen.findByRole("option", { name: "2026-06-09 · #1" })).toBeInTheDocument();
  expect(await screen.findByRole("link", { name: "GitHub expands Copilot coding agent workflows" })).toHaveAttribute("target", "_blank");
  expect(screen.queryByText("Evaluate the coding agent workflow in VS Code.")).not.toBeInTheDocument();
  expect(screen.queryByText("证据：1, 2")).not.toBeInTheDocument();
  expect(await screen.findByText("观察列表：未配置")).toBeInTheDocument();
  expect(screen.queryByText("来源覆盖")).not.toBeInTheDocument();
  expect(await screen.findByText("Deep Dive: GitHub Copilot Agents")).toBeInTheDocument();
  expect(await screen.findByText("版本 1")).toBeInTheDocument();
  expect(await screen.findByText("official docs and benchmark comparisons")).toBeInTheDocument();
  expect(await screen.findByText("Unsupported deep-dive source kind: browser")).toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "观察列表" })).not.toBeInTheDocument();
  expect(await screen.findAllByText("系统设置")).not.toHaveLength(0);
  expect(await screen.findByDisplayValue("fixture-research")).toBeInTheDocument();
  expect(await screen.findByText("deepseek: 已配置")).toBeInTheDocument();
  expect(await screen.findAllByText("GitHub Copilot Agents")).toHaveLength(2);
  expect(await screen.findByText("研究状态：已完成")).toBeInTheDocument();
  expect(await screen.findAllByText("VS Code adds Copilot agent edit loop")).not.toHaveLength(0);
  expect(await screen.findByText("项目地址：https://example.com/copilot-agent-loop")).toBeInTheDocument();
  fireEvent.click(signalLibraryQueries.getByRole("button", { name: "下一页" }));
  expect(await screen.findByRole("heading", { name: "2026年6月7日" })).toBeInTheDocument();
}, 20000);


test("switches between the four workspaces", async () => {
  vi.stubGlobal("fetch", vi.fn().mockImplementation(async (input: string) => {
    if (input === "/api/v1/health") {
      return { ok: true, json: async () => ({ data: { status: "ok" }, meta: {} }) };
    }
    if (input === "/api/v1/research-runs") {
      return { ok: true, json: async () => ({ data: [], meta: { provider: { name: "fixture", credential_status: "not_required" } } }) };
    }
    if (input === "/api/v1/settings") {
      return {
        ok: true,
        json: async () => ({
          data: {
            briefing_window_hours: 48,
            research_model_id: "deepseek-chat",
            deep_dive_provider: "fixture",
            deep_dive_model_id: "fixture-deep-dive",
            brief_min_evidence_strength: 0.2,
            brief_min_practical_impact: 0.2,
            collection_schedules: [],
            brief_schedule: { enabled: false, run_at: "09:30" },
            required_secrets: []
          },
          meta: {}
        })
      };
    }
    return { ok: true, json: async () => ({ data: [], meta: {} }) };
  }));
  render(<App />);

  fireEvent.click(await screen.findByRole("button", { name: "情报库" }));
  expect(screen.getByRole("button", { name: "情报库" })).toHaveAttribute("aria-current", "page");
  expect(screen.queryByRole("heading", { name: "深度研判" })).not.toBeInTheDocument();
  expect(screen.queryByRole("heading", { name: "观察列表" })).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "运营管理" }));
  expect(screen.getByRole("button", { name: "运营管理" })).toHaveAttribute("aria-current", "page");
  fireEvent.click(screen.getByRole("button", { name: "系统设置" }));
  expect(screen.getByRole("button", { name: "系统设置" })).toHaveAttribute("aria-current", "page");
});


test("renders a project title link without brief feedback controls", async () => {
  const fetchMock = vi.fn().mockImplementation(async (input: string, init?: RequestInit) => {
      if (!init || init.method === "GET") {
        if (input === "/api/v1/health") {
          return { ok: true, json: async () => ({ data: { service: "operational-intelligence-loop", status: "ok" }, meta: {} }) };
        }
        if (input === "/api/v1/research-runs") {
          return { ok: true, json: async () => ({ data: [], meta: { provider: { name: "fixture", credential_status: "not_required" } } }) };
        }
        if (input === "/api/v1/settings") {
          return {
            ok: true,
            json: async () => ({
              data: {
                briefing_window_hours: 48,
                research_model_id: "deepseek-chat",
                deep_dive_provider: "fixture",
                deep_dive_model_id: "fixture-deep-dive",
                brief_min_evidence_strength: 0.2,
                brief_min_practical_impact: 0.2,
                collection_schedules: [],
                brief_schedule: { enabled: false, run_at: "09:30" },
                required_secrets: [{ name: "deepseek", reference_name: "env:DEEPSEEK_API_KEY", status: "missing" }]
              },
              meta: {}
            })
          };
        }
        if (input === "/api/v1/daily-briefs") {
          return {
            ok: true,
            json: async () => ({
            data: [
              {
                brief_id: 1,
                briefing_date: "2026-06-09",
                coverage_note: {
                  source_coverage: { configured_sources: 1, enabled_sources: 1, sources_in_brief: 1 },
                  research_coverage: { completed: 1, needs_review: 0, failed: 0 },
                  material_failures: []
                },
                sections: {
                  top_intelligence: [
                    {
                      brief_item_id: 1,
                      topic_id: 1,
                      title: "GitHub expands Copilot coding agent workflows",
                      summary: "Summary.",
                      project_url: "https://github.com/example/copilot-agent",
                      confidence_level: "high",
                      suggested_action: "Evaluate it.",
                      evidence_snapshot_ids: [1],
                      dimensions: {
                        practical_impact: 0.8,
                        evidence_strength: 1,
                        development_importance: 0.2,
                        freshness: 1,
                        adoption_signal: 0.5
                      },
                      historical_relationships: [],
                      facts: []
                    }
                  ],
                  watchlist_developments: { state: "configured", items: [] },
                  needs_review: []
                }
              }
            ],
            meta: {}
          })
        };
      }
      return { ok: true, json: async () => ({ data: [], meta: {} }) };
    }
    return { ok: true, json: async () => ({ data: {}, meta: {} }) };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  const titleLink = await screen.findByRole("link", { name: "GitHub expands Copilot coding agent workflows" });
  expect(titleLink).toHaveAttribute("href", "https://github.com/example/copilot-agent");
  expect(titleLink).toHaveAttribute("target", "_blank");
  expect(titleLink).toHaveAttribute("rel", "noopener noreferrer");
  expect(screen.getByText("Summary.")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: /有帮助/ })).not.toBeInTheDocument();
  expect(screen.queryByText("建议动作")).not.toBeInTheDocument();
  expect(screen.queryByText("查看依据")).not.toBeInTheDocument();
});


test("updates settings and schedule configuration", async () => {
  const fetchMock = vi.fn().mockImplementation(async (input: string, init?: RequestInit) => {
    if (!init || init.method === "GET") {
      if (input === "/api/v1/health") {
        return { ok: true, json: async () => ({ data: { service: "operational-intelligence-loop", status: "ok" }, meta: {} }) };
      }
      if (input === "/api/v1/research-runs") {
        return {
          ok: true,
          json: async () => ({ data: [], meta: { provider: { name: "fixture", credential_status: "not_required" } } })
        };
      }
      if (input === "/api/v1/settings") {
        return {
          ok: true,
          json: async () => ({
            data: {
              briefing_window_hours: 48,
              research_model_id: "deepseek-chat",
              deep_dive_provider: "fixture",
              deep_dive_model_id: "fixture-deep-dive",
              brief_min_evidence_strength: 0.2,
              brief_min_practical_impact: 0.2,
              collection_schedules: [{ source_id: "github-changelog", enabled: true, run_at: "09:30" }],
              brief_schedule: { enabled: false, run_at: "09:30" },
              required_secrets: [{ name: "deepseek", reference_name: "env:DEEPSEEK_API_KEY", status: "missing" }]
            },
            meta: {}
          })
        };
      }
      return { ok: true, json: async () => ({ data: [], meta: {} }) };
    }
    return { ok: true, json: async () => ({ data: {}, meta: {} }) };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  await screen.findByDisplayValue("deepseek-chat");
  fireEvent.change(screen.getByLabelText("简报时间窗口"), { target: { value: "24" } });
  fireEvent.change(screen.getByLabelText("研究模型"), { target: { value: "deepseek-v4-flash" } });
  fireEvent.change(screen.getByLabelText("深度研判模型"), { target: { value: "deepseek-v4-flash" } });
  fireEvent.change(screen.getByLabelText("最低证据强度"), { target: { value: "0.7" } });
  fireEvent.change(screen.getByLabelText("最低实际影响"), { target: { value: "0.6" } });
  fireEvent.change(screen.getByLabelText("DeepSeek 密钥引用"), { target: { value: "env:DEEPSEEK_API_KEY" } });
  fireEvent.click(screen.getByLabelText("启用简报计划"));
  fireEvent.change(screen.getByLabelText("简报计划时间"), { target: { value: "10:00" } });
  fireEvent.click(screen.getByRole("button", { name: "保存设置" }));

  expect(fetchMock).toHaveBeenCalledWith("/api/v1/settings", expect.objectContaining({
    method: "PATCH",
    body: expect.stringContaining("\"research_model_id\":\"deepseek-v4-flash\"")
  }));
  expect(fetchMock).toHaveBeenCalledWith("/api/v1/settings", expect.objectContaining({
    method: "PATCH",
    body: expect.stringContaining("\"brief_schedule\":{\"enabled\":true,\"run_at\":\"10:00\"}")
  }));
});


test("creates edits disables collects and deletes a source", async () => {
  const fetchMock = vi.fn().mockImplementation(async (input: string, init?: RequestInit) => {
    if (!init || init.method === "GET") {
      const data = input === "/api/v1/sources"
        ? [
            { source_id: "github-changelog", name: "GitHub Changelog", enabled: true, collection_count: 0, failure_count: 0, last_error: null },
            { source_id: "stale-source", name: "Stale Source", enabled: false, collection_count: 0, failure_count: 0, last_error: null },
            { source_id: "collected-source", name: "Collected Source", enabled: false, collection_count: 1, failure_count: 0, last_error: null }
          ]
        : [];
      if (input === "/api/v1/health") {
        return { ok: true, json: async () => ({ data: { status: "ok" }, meta: {} }) };
      }
      if (input === "/api/v1/research-runs") {
        return {
          ok: true,
          json: async () => ({ data: [], meta: { provider: { name: "fixture", credential_status: "not_required" } } })
        };
      }
      if (input === "/api/v1/deep-dives") {
        return { ok: true, json: async () => ({ data: [], meta: {} }) };
      }
      if (input === "/api/v1/watchlist") {
        return { ok: true, json: async () => ({ data: [], meta: {} }) };
      }
      if (input === "/api/v1/settings") {
        return {
          ok: true,
          json: async () => ({
            data: {
              briefing_window_hours: 48,
              research_model_id: "deepseek-chat",
              deep_dive_provider: "fixture",
              deep_dive_model_id: "fixture-deep-dive",
              brief_min_evidence_strength: 0.2,
              brief_min_practical_impact: 0.2,
              collection_schedules: [],
              brief_schedule: { enabled: false, run_at: "09:30" },
              required_secrets: [{ name: "deepseek", reference_name: "env:DEEPSEEK_API_KEY", status: "missing" }]
            },
            meta: {}
          })
        };
      }
      return { ok: true, json: async () => ({ data, meta: {} }) };
    }
    return { ok: true, json: async () => ({ data: {}, meta: {} }) };
  });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("confirm", vi.fn(() => true));
  render(<App />);
  await screen.findByDisplayValue("GitHub Changelog");

  fireEvent.change(screen.getByLabelText("新来源 ID"), { target: { value: "new-source" } });
  fireEvent.change(screen.getByLabelText("新来源名称"), { target: { value: "New Source" } });
  fireEvent.change(screen.getByLabelText("新来源 URL"), { target: { value: "https://example.com/feed" } });
  fireEvent.change(screen.getByLabelText("新来源密钥引用"), { target: { value: "dotenv:.env:github_token" } });
  fireEvent.click(screen.getByRole("button", { name: "添加来源" }));
  fireEvent.change(screen.getByLabelText("来源名称 github-changelog"), { target: { value: "GitHub Product Changelog" } });
  fireEvent.change(screen.getAllByLabelText("密钥引用")[0], { target: { value: "dotenv:.env:github_token" } });
  fireEvent.click(screen.getByRole("button", { name: "保存 github-changelog" }));
  fireEvent.click(screen.getByRole("button", { name: "停用 github-changelog" }));
  fireEvent.click(screen.getByRole("button", { name: "采集 github-changelog" }));
  fireEvent.click(screen.getByRole("button", { name: "删除 stale-source" }));
  fireEvent.click(screen.getByRole("button", { name: "强制删除 collected-source" }));

  expect(fetchMock).toHaveBeenCalledWith("/api/v1/sources", expect.objectContaining({ method: "POST" }));
  expect(fetchMock).toHaveBeenCalledWith("/api/v1/sources", expect.objectContaining({
    body: expect.stringContaining("\"secret_reference\":\"dotenv:.env:github_token\"")
  }));
  expect(fetchMock).toHaveBeenCalledWith("/api/v1/sources/github-changelog", expect.objectContaining({ method: "PATCH" }));
  expect(fetchMock).toHaveBeenCalledWith("/api/v1/sources/github-changelog", expect.objectContaining({
    body: expect.stringContaining("\"secret_reference\":\"dotenv:.env:github_token\"")
  }));
  expect(fetchMock).toHaveBeenCalledWith("/api/v1/sources/github-changelog/collect", expect.objectContaining({ method: "POST" }));
  expect(fetchMock).toHaveBeenCalledWith("/api/v1/sources/stale-source", expect.objectContaining({ method: "DELETE" }));
  expect(fetchMock).toHaveBeenCalledWith("/api/v1/sources/collected-source?force=true", expect.objectContaining({ method: "DELETE" }));
});


test("builds a GitHub repository search URL from search fields", async () => {
  const fetchMock = vi.fn().mockImplementation(async (input: string, init?: RequestInit) => {
    if (!init || init.method === "GET") {
      if (input === "/api/v1/health") {
        return { ok: true, json: async () => ({ data: { status: "ok" }, meta: {} }) };
      }
      if (input === "/api/v1/research-runs") {
        return { ok: true, json: async () => ({ data: [], meta: { provider: { name: "fixture", credential_status: "not_required" } } }) };
      }
      if (input === "/api/v1/settings") {
        return {
          ok: true,
          json: async () => ({
            data: {
              briefing_window_hours: 48,
              research_model_id: "deepseek-chat",
              deep_dive_provider: "fixture",
              deep_dive_model_id: "fixture-deep-dive",
              brief_min_evidence_strength: 0.2,
              brief_min_practical_impact: 0.2,
              collection_schedules: [],
              brief_schedule: { enabled: false, run_at: "09:30" },
              required_secrets: []
            },
            meta: {}
          })
        };
      }
      return { ok: true, json: async () => ({ data: [], meta: {} }) };
    }
    return { ok: true, json: async () => ({ data: {}, meta: {} }) };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<App />);

  fireEvent.change(screen.getByLabelText("新来源 ID"), { target: { value: "github-ai-tools" } });
  fireEvent.change(screen.getByLabelText("新来源名称"), { target: { value: "GitHub AI Tools" } });
  fireEvent.change(screen.getByLabelText("新来源类型"), { target: { value: "github_search" } });
  fireEvent.change(screen.getByLabelText("搜索关键词"), { target: { value: "AI tool" } });
  fireEvent.change(screen.getByLabelText("GitHub topic"), { target: { value: "agents" } });
  fireEvent.change(screen.getByLabelText("排序条件"), { target: { value: "updated" } });

  expect(screen.getByLabelText("自动生成查询 URL")).toHaveValue(
    "https://api.github.com/search/repositories?q=AI+tool+topic%3Aagents&sort=updated&order=desc&per_page=10&recent_days=1&time_field=pushed"
  );
  fireEvent.click(screen.getByRole("button", { name: "添加来源" }));

  expect(fetchMock).toHaveBeenCalledWith("/api/v1/sources", expect.objectContaining({
    method: "POST",
    body: expect.stringContaining("\"kind\":\"github_search\"")
  }));
  expect(fetchMock).toHaveBeenCalledWith("/api/v1/sources", expect.objectContaining({
    body: expect.stringContaining("search/repositories?q=AI+tool+topic%3Aagents")
  }));
});


test("paginates long task lists", async () => {
  const jobs = Array.from({ length: 8 }, (_, index) => ({
    job_id: index + 1,
    job_type: `task-${index + 1}`,
    status: "completed"
  }));
  vi.stubGlobal("fetch", vi.fn().mockImplementation(async (input: string) => {
    if (input === "/api/v1/health") {
      return { ok: true, json: async () => ({ data: { status: "ok" }, meta: {} }) };
    }
    if (input === "/api/v1/jobs") {
      return { ok: true, json: async () => ({ data: jobs, meta: {} }) };
    }
    if (input === "/api/v1/research-runs") {
      return { ok: true, json: async () => ({ data: [], meta: { provider: { name: "fixture", credential_status: "not_required" } } }) };
    }
    if (input === "/api/v1/settings") {
      return {
        ok: true,
        json: async () => ({
          data: {
            briefing_window_hours: 48,
            research_model_id: "deepseek-chat",
            deep_dive_provider: "fixture",
            deep_dive_model_id: "fixture-deep-dive",
            brief_min_evidence_strength: 0.2,
            brief_min_practical_impact: 0.2,
            collection_schedules: [],
            brief_schedule: { enabled: false, run_at: "09:30" },
            required_secrets: []
          },
          meta: {}
        })
      };
    }
    return { ok: true, json: async () => ({ data: [], meta: {} }) };
  }));
  render(<App />);

  expect(await screen.findByText("task-1", { exact: false })).toBeInTheDocument();
  expect(screen.queryByText("task-7", { exact: false })).not.toBeInTheDocument();
  fireEvent.click(screen.getAllByRole("button", { name: "下一页" })[0]);
  expect(await screen.findByText("task-7", { exact: false })).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("跳转页码"), { target: { value: "1" } });
  fireEvent.click(screen.getByRole("button", { name: "跳转" }));
  expect(await screen.findByText("task-1", { exact: false })).toBeInTheDocument();
});


test("deletes a daily brief and an intelligence topic after confirmation", async () => {
  const emptyResponse = { data: [], meta: {} };
  const responses: Record<string, unknown> = {
    "/api/v1/health": { data: { service: "operational-intelligence-loop", status: "ok" }, meta: {} },
    "/api/v1/sources": emptyResponse,
    "/api/v1/jobs": emptyResponse,
    "/api/v1/candidate-signals": emptyResponse,
    "/api/v1/operations": emptyResponse,
    "/api/v1/research-runs": { data: [], meta: { provider: { name: "fixture", credential_status: "not_required" } } },
    "/api/v1/deep-dives": emptyResponse,
    "/api/v1/watchlist": emptyResponse,
    "/api/v1/settings": {
      data: {
        briefing_window_hours: 48,
        research_model_id: "deepseek-chat",
        deep_dive_provider: "fixture",
        deep_dive_model_id: "fixture-deep-dive",
        brief_min_evidence_strength: 0.2,
        brief_min_practical_impact: 0.2,
        collection_schedules: [],
        brief_schedule: { enabled: false, run_at: "09:30" },
        required_secrets: []
      },
      meta: {}
    },
    "/api/v1/daily-briefs": {
      data: [{
        brief_id: 7,
        briefing_date: "2026-06-15",
        coverage_note: {
          source_coverage: { configured_sources: 1, enabled_sources: 1, sources_in_brief: 0 },
          research_coverage: { completed: 0, needs_review: 0, failed: 0 },
          material_failures: []
        },
        sections: {
          top_intelligence: [],
          watchlist_developments: { state: "not_configured", items: [] },
          needs_review: []
        }
      }],
      meta: {}
    },
    "/api/v1/intelligence-topics": {
      data: [{
        topic_id: 9,
        title: "AI Tool Topic",
        research_status: "completed",
        latest_conclusion: null,
        latest_research: null,
        relationships: []
      }],
      meta: {}
    }
  };
  const fetchMock = vi.fn().mockImplementation(async (input: string, init?: RequestInit) => {
    if (init?.method === "DELETE") {
      return { ok: true, json: async () => ({ data: { deleted: true }, meta: {} }) };
    }
    return { ok: true, json: async () => responses[input] ?? emptyResponse };
  });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("confirm", vi.fn(() => true));
  vi.stubGlobal("scrollTo", vi.fn());
  render(<App />);

  fireEvent.click(await screen.findByRole("button", { name: "删除简报 2026-06-15" }));
  expect(await screen.findByText("2026-06-15 的每日简报 #7 已删除。")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "情报库" }));
  fireEvent.click(await screen.findByRole("button", { name: "删除主题 AI Tool Topic" }));

  expect(fetchMock).toHaveBeenCalledWith("/api/v1/daily-briefs/7", expect.objectContaining({ method: "DELETE" }));
  expect(fetchMock).toHaveBeenCalledWith("/api/v1/intelligence-topics/9", expect.objectContaining({ method: "DELETE" }));
  expect(await screen.findByText("主题“AI Tool Topic”已删除。")).toBeInTheDocument();
});
