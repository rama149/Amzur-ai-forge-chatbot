export interface ChatRequest {
  message: string;
  thread_id?: string;
}

export interface ChatResponse {
  reply: string;
  thread_title?: string | null;
}

export interface AuthPayload {
  email: string;
  password: string;
}

export interface RegisterPayload extends AuthPayload {
  full_name: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
}

export interface ChatHistoryItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  created_at: string;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
}

export interface Thread {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  messages: Message[];
}
