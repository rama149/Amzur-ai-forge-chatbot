import { FormEvent, KeyboardEvent, useEffect, useMemo, useRef, useState } from "react";

import {
  createThreadApi,
  deleteThreadApi,
  getChatHistory,
  getThreads,
  login,
  loginWithGoogle,
  logout,
  me,
  register,
  renameThreadApi,
  sendChatMessage,
} from "../lib/api";
import type { Thread, User } from "../types/chat";

function makeMessage(role: "user" | "assistant", content: string) {
  return { id: `${Date.now()}-${Math.random()}`, role, content };
}

export function ChatWindow(): JSX.Element {
  const [user, setUser] = useState<User | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [isRegisterMode, setIsRegisterMode] = useState(false);
  const [authError, setAuthError] = useState("");
  const [isAuthLoading, setIsAuthLoading] = useState(true);

  const [threads, setThreads] = useState<Thread[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [renamingId, setRenamingId] = useState<string | null>(null);
  const [renameValue, setRenameValue] = useState("");

  const [input, setInput] = useState("");
  const [isSending, setIsSending] = useState(false);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  const activeThread = threads.find((t) => t.id === activeThreadId) ?? null;
  const messages = activeThread?.messages ?? [];

  const canSubmitAuth = useMemo(() => {
    if (isRegisterMode) return Boolean(email.trim() && password.trim() && fullName.trim());
    return Boolean(email.trim() && password.trim());
  }, [email, password, fullName, isRegisterMode]);

  // ── auto-scroll ────────────────────────────────────────────────────────────
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  // ── load threads + history ─────────────────────────────────────────────────
  const loadThreadsForUser = async () => {
    const metas = await getThreads();
    if (metas.length === 0) {
      const newMeta = await createThreadApi("New Thread");
      const thread: Thread = { ...newMeta, messages: [] };
      setThreads([thread]);
      setActiveThreadId(thread.id);
      return;
    }
    const loaded: Thread[] = await Promise.all(
      metas.map(async (meta) => {
        const history = await getChatHistory(meta.id);
        return {
          ...meta,
          messages: history.map((h) => ({ id: h.id, role: h.role, content: h.content })),
        };
      })
    );
    setThreads(loaded);
    setActiveThreadId(loaded[0].id);
  };

  // ── session bootstrap ──────────────────────────────────────────────────────
  useEffect(() => {
    const bootstrap = async () => {
      try {
        const currentUser = await me();
        setUser(currentUser);
        await loadThreadsForUser();
      } catch {
        setUser(null);
      } finally {
        setIsAuthLoading(false);
      }
    };
    void bootstrap();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // ── auth submit ────────────────────────────────────────────────────────────
  const handleAuthSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setAuthError("");
    try {
      if (isRegisterMode) await register({ email, password, full_name: fullName });
      const loggedIn = await login({ email, password });
      setUser(loggedIn);
      await loadThreadsForUser();
    } catch (error) {
      setAuthError(error instanceof Error ? error.message : "Authentication failed");
    }
  };

  const handleLogout = async () => {
    await logout();
    setUser(null);
    setThreads([]);
    setActiveThreadId(null);
    setInput("");
  };

  // ── thread management ──────────────────────────────────────────────────────
  const handleNewThread = async () => {
    try {
      const meta = await createThreadApi("New Thread");
      const thread: Thread = { ...meta, messages: [] };
      setThreads((prev) => [thread, ...prev]);
      setActiveThreadId(thread.id);
      setInput("");
    } catch { /* silently ignore */ }
  };

  const handleDeleteThread = async (threadId: string) => {
    try {
      await deleteThreadApi(threadId);
      setThreads((prev) => {
        const next = prev.filter((t) => t.id !== threadId);
        if (activeThreadId === threadId) setActiveThreadId(next[0]?.id ?? null);
        return next;
      });
    } catch { /* silently ignore */ }
  };

  const startRename = (thread: Thread) => {
    setRenamingId(thread.id);
    setRenameValue(thread.title);
  };

  const commitRename = async (threadId: string) => {
    const trimmed = renameValue.trim();
    if (!trimmed) { setRenamingId(null); return; }
    try {
      const updated = await renameThreadApi(threadId, trimmed);
      setThreads((prev) => prev.map((t) => (t.id === threadId ? { ...t, title: updated.title } : t)));
    } catch { /* silently ignore */ }
    finally { setRenamingId(null); }
  };

  const handleRenameKeyDown = (event: KeyboardEvent<HTMLInputElement>, threadId: string) => {
    if (event.key === "Enter") void commitRename(threadId);
    if (event.key === "Escape") setRenamingId(null);
  };

  // ── chat submit ────────────────────────────────────────────────────────────
  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!input.trim() || isSending || !activeThread) return;

    const userMessage = makeMessage("user", input.trim());
    const threadId = activeThread.id;

    setThreads((prev) =>
      prev.map((t) => (t.id === threadId ? { ...t, messages: [...t.messages, userMessage] } : t))
    );
    setInput("");
    setIsSending(true);

    try {
      const response = await sendChatMessage({ message: userMessage.content, thread_id: threadId });
      setThreads((prev) =>
        prev.map((t) => {
          if (t.id !== threadId) return t;
          return {
            ...t,
            title: response.thread_title ?? t.title,
            messages: [...t.messages, makeMessage("assistant", response.reply)],
          };
        })
      );
    } catch (error) {
      const msg = error instanceof Error ? error.message : "Unknown error";
      setThreads((prev) =>
        prev.map((t) =>
          t.id === threadId
            ? { ...t, messages: [...t.messages, makeMessage("assistant", `Error: ${msg}`)] }
            : t
        )
      );
    } finally {
      setIsSending(false);
    }
  };

  // ── loading ────────────────────────────────────────────────────────────────
  if (isAuthLoading) return <div className="chat-shell loading">Loading session...</div>;

  // ── login / register screen ───────────────────────────────────────────────
  if (!user) {
    return (
      <div className="chat-shell auth-shell">
        <div className="auth-layout">
          <section className="auth-hero" aria-hidden="true">
            <p className="auth-badge">✦ Amzur Secure Workspace</p>
            <h1>Welcome to Amzur AI Chatbot</h1>
            <p className="auth-subtitle">
              Collaborate smarter with fast responses, persistent context, and a clean threaded chat experience.
            </p>
            <div className="auth-pills">
              <span>⚡ Fast Replies</span>
              <span>🧵 Smart Threads</span>
              <span>🔒 Protected Access</span>
            </div>
          </section>

          <section>
            <header>
              <h1>{isRegisterMode ? "Create Employee Account" : "Employee Login"}</h1>
              <p>Use your @amzur.com email to continue.</p>
            </header>

            <form onSubmit={handleAuthSubmit} className="auth-form">
              {isRegisterMode && (
                <label className="field">
                  <span>Full Name</span>
                  <input type="text" value={fullName} onChange={(e) => setFullName(e.target.value)} placeholder="Your full name" required />
                </label>
              )}
              <label className="field">
                <span>Work Email</span>
                <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@amzur.com" required />
              </label>
              <label className="field">
                <span>Password</span>
                <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Minimum 8 characters" minLength={8} required />
              </label>

              {authError && <p className="error-text">{authError}</p>}

              <button type="submit" disabled={!canSubmitAuth}>
                {isRegisterMode ? "✨ Register + Login" : "🚀 Login"}
              </button>
              <button type="button" className="secondary" onClick={() => { setIsRegisterMode((p) => !p); setAuthError(""); }}>
                {isRegisterMode ? "Have an account? Login" : "New employee? Register"}
              </button>
            </form>

            <div className="auth-divider"><span>or</span></div>
            <button type="button" className="google-btn" onClick={loginWithGoogle}>
              <img src="https://www.gstatic.com/firebasejs/ui/2.0.0/images/auth/google.svg" alt="" width={18} height={18} />
              Continue with Google
            </button>
          </section>
        </div>
      </div>
    );
  }

  // ── main chat ──────────────────────────────────────────────────────────────
  return (
    <div className="chat-shell">
      <header>
        <h1>Amzur AI Chatbot</h1>
        <p>Signed in as <strong>{user.email}</strong></p>
        <button type="button" className="logout" onClick={handleLogout}>Logout</button>
      </header>

      <div className="chat-body">
        <aside className="threads-panel">
          <button type="button" className="new-thread" onClick={handleNewThread}>✨ New Thread</button>
          <div className="thread-list">
            {threads.map((thread) => (
              <div key={thread.id} className={`thread-item ${thread.id === activeThreadId ? "active" : ""}`}>
                {renamingId === thread.id ? (
                  <input
                    className="thread-rename-input"
                    autoFocus
                    value={renameValue}
                    onChange={(e) => setRenameValue(e.target.value)}
                    onBlur={() => void commitRename(thread.id)}
                    onKeyDown={(e) => handleRenameKeyDown(e, thread.id)}
                  />
                ) : (
                  <button type="button" className="thread-label" onClick={() => setActiveThreadId(thread.id)}>
                    🧵 {thread.title}
                  </button>
                )}
                <div className="thread-actions">
                  <button type="button" title="Rename" className="thread-action-btn" onClick={() => startRename(thread)}>✏️</button>
                  <button type="button" title="Delete" className="thread-action-btn danger" onClick={() => void handleDeleteThread(thread.id)}>🗑️</button>
                </div>
              </div>
            ))}
          </div>
        </aside>

        <section className="chat-main">
          <section className="messages" aria-live="polite">
            {messages.length === 0 ? (
              <div className="empty-state">Ask anything to start chatting.</div>
            ) : (
              messages.map((message) => (
                <article key={message.id} className={`bubble ${message.role}`}>
                  <span className="bubble-emoji">{message.role === "user" ? "🧑‍💻" : "🤖"}</span>
                  <span>{message.content}</span>
                </article>
              ))
            )}
            <div ref={messagesEndRef} />
          </section>

          <form onSubmit={handleSubmit} className="composer">
            <textarea value={input} onChange={(e) => setInput(e.target.value)} placeholder="Type your message..." rows={3} />
            <button type="submit" disabled={isSending || !input.trim()}>
              {isSending ? "Thinking..." : "🚀 Send"}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
