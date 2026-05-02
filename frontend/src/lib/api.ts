import type {
  AuthPayload,
  ChatHistoryItem,
  ChatRequest,
  ChatResponse,
  RegisterPayload,
  Thread,
  User,
} from "../types/chat";

const API_BASE_URL = "http://localhost:8000/api";
const REQUEST_TIMEOUT_MS = 6000;

let authToken: string | null = null;

function getErrorMessageFromResponseBody(body: unknown): string | null {
  if (!body || typeof body !== "object") {
    return null;
  }

  const detail = (body as { detail?: unknown }).detail;
  if (typeof detail === "string") {
    return detail;
  }

  if (detail && typeof detail === "object") {
    const nestedMessage = (detail as { message?: unknown }).message;
    if (typeof nestedMessage === "string") {
      return nestedMessage;
    }
  }

  const message = (body as { message?: unknown }).message;
  return typeof message === "string" ? message : null;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  let response: Response;
  try {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      ...(init?.headers as Record<string, string> ?? {}),
    };

    if (authToken) {
      headers["Authorization"] = `Bearer ${authToken}`;
    }

    response = await fetch(`${API_BASE_URL}${path}`, {
      credentials: "include",
      headers,
      signal: controller.signal,
      ...init,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new Error("Backend timeout: could not reach API at http://localhost:8000");
    }
    throw error;
  } finally {
    window.clearTimeout(timeoutId);
  }

  if (!response.ok) {
    let errorMessage = `Request failed with status ${response.status}`;

    try {
      const responseBody = (await response.json()) as unknown;
      const parsedMessage = getErrorMessageFromResponseBody(responseBody);
      if (parsedMessage) {
        errorMessage = parsedMessage;
      }
    } catch {
      // Ignore parse errors and keep fallback status-based message.
    }

    throw new Error(errorMessage);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function sendChatMessage(payload: ChatRequest): Promise<ChatResponse> {
  return apiFetch<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function register(payload: RegisterPayload): Promise<User> {
  return apiFetch<User>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function login(payload: AuthPayload): Promise<User> {
  const response = await apiFetch<{ user: User; token: string }>("/auth/login", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  authToken = response.token;
  return response.user;
}

export async function logout(): Promise<void> {
  authToken = null;
  return apiFetch<void>("/auth/logout", { method: "POST" });
}

export async function me(): Promise<User> {
  return apiFetch<User>("/auth/me", { method: "GET" });
}

export async function getChatHistory(threadId?: string): Promise<ChatHistoryItem[]> {
  const qs = threadId ? `?thread_id=${threadId}` : "";
  return apiFetch<ChatHistoryItem[]>(`/chat/history${qs}`, { method: "GET" });
}

// ── Thread API ──────────────────────────────────────────────────────────────

export interface ThreadMeta {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export async function getThreads(): Promise<ThreadMeta[]> {
  return apiFetch<ThreadMeta[]>("/threads", { method: "GET" });
}

export async function createThreadApi(title = "New Thread"): Promise<ThreadMeta> {
  return apiFetch<ThreadMeta>("/threads", {
    method: "POST",
    body: JSON.stringify({ title }),
  });
}

export async function renameThreadApi(threadId: string, title: string): Promise<ThreadMeta> {
  return apiFetch<ThreadMeta>(`/threads/${threadId}`, {
    method: "PATCH",
    body: JSON.stringify({ title }),
  });
}

export async function deleteThreadApi(threadId: string): Promise<void> {
  return apiFetch<void>(`/threads/${threadId}`, { method: "DELETE" });
}

/** Redirect the browser to the backend Google OAuth entry point. */
export function loginWithGoogle(): void {
  window.location.href = `${API_BASE_URL}/auth/google`;
}
