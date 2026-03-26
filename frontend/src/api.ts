import type { AgentState, AccessRequest, PrerequisiteEdge, TopicNode } from "./types";

const API_BASE_URL = (import.meta as any).env.VITE_BASE_URL || "http://localhost:8000";

async function requestJson<T>(url: string, options?: RequestInit): Promise<T> {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers ?? {}),
    },
    ...options,
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(errorText || `Request failed (${response.status})`);
  }

  return response.json() as Promise<T>;
}

export async function postAgentRoute(payload: AccessRequest): Promise<AgentState> {
  return requestJson<AgentState>(`${API_BASE_URL}/agent/route`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchKnowledgeGraph(): Promise<{
  nodes: TopicNode[];
  edges: PrerequisiteEdge[];
}> {
  return requestJson<{ nodes: TopicNode[]; edges: PrerequisiteEdge[] }>(
    `${API_BASE_URL}/graph`
  );
}
