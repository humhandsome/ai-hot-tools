import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import App from "./App";

afterEach(() => {
  vi.unstubAllGlobals();
});

const tool = {
  id: 1,
  name: "ai-tool",
  fullName: "example/ai-tool",
  description: "A useful AI tool directory.",
  url: "https://github.com/example/ai-tool",
  stars: 1200,
  forks: 88,
  language: "TypeScript",
  topics: ["ai-agents", "ai-directory"],
  ownerAvatar: "https://github.com/example.png?size=96",
  updatedAt: "2026-06-22T12:00:00Z",
  collectedAt: "2026-06-23T04:21:00Z"
};

test("runs one default live GitHub search on first load instead of reading local database tools", async () => {
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({
      data: {
        tools: [tool],
        query: {
          created_since: "2026-06-16",
          per_page: 100,
          url: "https://api.github.com/search/repositories?q=AI+tool"
        }
      },
      meta: {}
    })
  });
  vi.stubGlobal("fetch", fetchMock);

  render(<App />);

  expect(await screen.findByText("Daily AI Recommendations")).toBeInTheDocument();
  expect(screen.getByLabelText("创建时间不早于")).toBeInTheDocument();
  expect(screen.getByLabelText("每次拉取数量")).toHaveValue("100");
  expect(await screen.findByText("example/ai-tool")).toBeInTheDocument();
  expect(fetchMock).toHaveBeenCalledWith(
    "/api/v1/trending-tools/search",
    expect.objectContaining({
      method: "POST",
      body: expect.stringContaining("\"per_page\":100")
    })
  );
  expect(fetchMock).not.toHaveBeenCalledWith("/api/v1/trending-tools", expect.anything());
});

test("renders only the projects returned by the clicked GitHub search", async () => {
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({
      data: {
        tools: [tool],
        query: {
          created_since: "2026-06-16",
          per_page: 100,
          url: "https://api.github.com/search/repositories?q=AI+tool"
        }
      },
      meta: {}
    })
  });
  vi.stubGlobal("fetch", fetchMock);

  render(<App />);

  fireEvent.change(screen.getByLabelText("创建时间不早于"), {
    target: { value: "2026-06-15" }
  });
  fireEvent.click(await screen.findByRole("button", { name: "搜索 GitHub 热门 AI 工具" }));

  await waitFor(() => {
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/trending-tools/search",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({
          created_since: "2026-06-15",
          per_page: 100
        })
      })
    );
  });
  expect(await screen.findByText("example/ai-tool")).toBeInTheDocument();
  expect(screen.getByText("A useful AI tool directory.")).toBeInTheDocument();
  expect(screen.getByRole("link", { name: "打开 GitHub 仓库 example/ai-tool" })).toHaveAttribute(
    "href",
    "https://github.com/example/ai-tool"
  );
  expect(screen.getByText(/本次返回 1 个项目/)).toBeInTheDocument();
});

test("uses cached results when the same GitHub search parameters are repeated", async () => {
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({
      data: {
        tools: [tool],
        query: {
          created_since: "2026-06-16",
          per_page: 100,
          url: "https://api.github.com/search/repositories?q=AI+tool"
        }
      },
      meta: {}
    })
  });
  vi.stubGlobal("fetch", fetchMock);

  render(<App />);

  expect(await screen.findByText("example/ai-tool")).toBeInTheDocument();
  expect(fetchMock).toHaveBeenCalledTimes(1);

  fireEvent.click(screen.getByRole("button", { name: "搜索 GitHub 热门 AI 工具" }));

  expect(fetchMock).toHaveBeenCalledTimes(1);
  expect(screen.getByText(/已使用缓存结果/)).toBeInTheDocument();
});

test("filters the current search result set without reading the database", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        data: {
          tools: [
            tool,
            {
              ...tool,
              id: 2,
              name: "vision-model",
              fullName: "example/vision-model",
              description: "Vision model toolkit.",
              url: "https://github.com/example/vision-model",
              topics: ["computer-vision"],
              language: "Python"
            }
          ],
          query: {
            created_since: "2026-06-16",
            per_page: 100,
            url: "https://api.github.com/search/repositories?q=AI+tool"
          }
        },
        meta: {}
      })
    })
  );

  render(<App />);

  expect(await screen.findByText("example/ai-tool")).toBeInTheDocument();

  fireEvent.change(screen.getByLabelText("搜索工具、主题、语言或简介"), {
    target: { value: "vision" }
  });

  expect(screen.getByText("example/vision-model")).toBeInTheDocument();
  expect(screen.queryByText("example/ai-tool")).not.toBeInTheDocument();
});
