import type { AskResponse, Evaluation, Health, Overview, ProductReport, Segmentation } from "./types";

const BASE = import.meta.env.VITE_API_BASE ?? "";

export class ApiError extends Error {
  constructor(message: string, readonly status: number) {
    super(message);
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, { headers: { "Content-Type": "application/json" }, ...init });
  } catch {
    throw new ApiError("Can't reach the analytics service. Start the backend on port 8001.", 0);
  }
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`;
    try {
      const body = (await res.json()) as { detail?: unknown };
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) detail = "Check the question: it needs 3 to 500 characters.";
    } catch {
      /* not JSON */
    }
    throw new ApiError(detail, res.status);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<Health>("/api/health"),
  overview: () => request<Overview>("/api/overview"),
  product: (id: string) => request<ProductReport>(`/api/products/${encodeURIComponent(id)}`),
  segments: () => request<Segmentation>("/api/segments"),
  evaluation: () => request<Evaluation>("/api/evaluation"),
  ask: (question: string, offline = false) =>
    request<AskResponse>("/api/ask", { method: "POST", body: JSON.stringify({ question, offline }) }),
  askHistory: (limit = 20) => request<AskResponse[]>(`/api/ask/history?limit=${limit}`),
};
