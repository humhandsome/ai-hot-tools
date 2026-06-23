import { ApiResponse } from "../types";

export async function fetchApi<T>(path: string, init?: RequestInit): Promise<ApiResponse<T>> {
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
