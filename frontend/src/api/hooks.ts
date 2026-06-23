import { useQuery } from "@tanstack/react-query";
import { fetchApi } from "./client";
import {
  HealthResponse,
  SignalSummary,
  SignalDetail,
  IntelligenceTopic,
  ResearchRunResponse,
  DailyBrief,
  DeepDive,
  SettingsResponse,
  OperationsResponse
} from "../types";

export function useHealthCheck() {
  return useQuery({
    queryKey: ["health"],
    queryFn: () => fetchApi<HealthResponse["data"]>("/api/v1/health")
  });
}

export function useSources() {
  return useQuery({
    queryKey: ["sources"],
    queryFn: () => fetchApi<Array<{
      source_id: string;
      name: string;
      kind?: string;
      url?: string;
      enabled: boolean;
      collection_count?: number;
      failure_count?: number;
      last_error?: string | null;
      secret_status?: string;
    }>>("/api/v1/sources"),
    refetchInterval: 3000
  });
}

export function useJobs() {
  return useQuery({
    queryKey: ["jobs"],
    queryFn: () => fetchApi<Array<{ job_id: number; job_type: string; status: string; last_error?: string | null }>>("/api/v1/jobs"),
    refetchInterval: 3000
  });
}

export function useSignals() {
  return useQuery({
    queryKey: ["candidate-signals"],
    queryFn: () => fetchApi<Array<SignalSummary>>("/api/v1/candidate-signals"),
    refetchInterval: 3000
  });
}

export function useSignalDetail(selectedSignalId: number | null) {
  return useQuery({
    queryKey: ["candidate-signal", selectedSignalId],
    enabled: selectedSignalId !== null,
    queryFn: () => fetchApi<SignalDetail>(`/api/v1/candidate-signals/${selectedSignalId}`)
  });
}

export function useTopics() {
  return useQuery({
    queryKey: ["intelligence-topics"],
    queryFn: () => fetchApi<Array<IntelligenceTopic>>("/api/v1/intelligence-topics"),
    refetchInterval: 3000
  });
}

export function useResearchRuns() {
  return useQuery({
    queryKey: ["research-runs"],
    queryFn: async () => {
      const response = await fetch("/api/v1/research-runs");
      if (!response.ok) {
        throw new Error("Request failed: /api/v1/research-runs");
      }
      return response.json() as Promise<ResearchRunResponse>;
    },
    refetchInterval: 3000
  });
}

export function useDailyBriefs() {
  return useQuery({
    queryKey: ["daily-briefs"],
    queryFn: () => fetchApi<Array<DailyBrief>>("/api/v1/daily-briefs"),
    refetchInterval: 3000
  });
}

export function useDeepDives() {
  return useQuery({
    queryKey: ["deep-dives"],
    queryFn: () => fetchApi<Array<DeepDive>>("/api/v1/deep-dives"),
    refetchInterval: 3000
  });
}

export function useSettings() {
  return useQuery({
    queryKey: ["settings"],
    queryFn: async () => {
      const response = await fetch("/api/v1/settings");
      if (!response.ok) {
        throw new Error("Request failed: /api/v1/settings");
      }
      return response.json() as Promise<SettingsResponse>;
    }
  });
}

export function useOperations() {
  return useQuery({
    queryKey: ["operations"],
    queryFn: async () => {
      const response = await fetch("/api/v1/operations");
      if (!response.ok) {
        throw new Error("Request failed: /api/v1/operations");
      }
      return response.json() as Promise<OperationsResponse>;
    },
    refetchInterval: 3000
  });
}
