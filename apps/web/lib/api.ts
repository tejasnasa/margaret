import type {
  DemoPayload,
  FeedbackResponse,
  SessionCreateResponse,
} from "@/lib/types";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE?.replace(/\/$/, "") ?? "";

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

interface RequestOptions {
  method?: "GET" | "POST";
  body?: unknown;
  signal?: AbortSignal;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = "GET", body, signal } = options;
  let response: Response;

  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
      cache: "no-store",
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }
    throw new ApiError("Could not reach the local practice API.", 0);
  }

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}.`;
    try {
      const payload = (await response.json()) as { detail?: unknown };
      if (typeof payload.detail === "string" && payload.detail.trim()) {
        detail = payload.detail;
      }
    } catch {
      // Keep the status-based message when the body is not JSON.
    }
    throw new ApiError(detail, response.status);
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ApiError("The local practice API returned an unreadable response.", response.status);
  }
}

export function createSession(signal?: AbortSignal): Promise<SessionCreateResponse> {
  return request<SessionCreateResponse>("/api/sessions", {
    method: "POST",
    body: { scenario: "margaret_shower" },
    signal,
  });
}

export function fetchDemo(signal?: AbortSignal): Promise<DemoPayload> {
  return request<DemoPayload>("/api/demo", { signal });
}

export function finishSession(
  sessionId: string,
  reason = "student_ended",
  signal?: AbortSignal,
): Promise<FeedbackResponse> {
  return request<FeedbackResponse>(`/api/sessions/${encodeURIComponent(sessionId)}/finish`, {
    method: "POST",
    body: { reason },
    signal,
  });
}

export function getFeedback(
  sessionId: string,
  signal?: AbortSignal,
): Promise<FeedbackResponse> {
  return request<FeedbackResponse>(
    `/api/sessions/${encodeURIComponent(sessionId)}/feedback`,
    { signal },
  );
}

export function liveKitTokenEndpoint(sessionId: string): string {
  return `${API_BASE}/api/livekit/token?session_id=${encodeURIComponent(sessionId)}`;
}
