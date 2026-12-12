"use client";

import { useEffect, useState } from "react";

const AUTH_URL = "http://localhost:4000";
const AGENT_URL = "http://localhost:8000";

const field = "w-full rounded border border-gray-400 bg-transparent p-2";
const button = "rounded px-4 py-2 disabled:opacity-50";

async function post(path, body) {
  const res = await fetch(`${AGENT_URL}${path}`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
    throw new Error(detail || "Request failed");
  }
  return data;
}

export default function Home() {
  const [userEmail, setUserEmail] = useState(null);
  const [to, setTo] = useState("");
  const [prompt, setPrompt] = useState("");
  const [draft, setDraft] = useState(null);
  const [feedback, setFeedback] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch(`${AUTH_URL}/me`, { credentials: "include" })
      .then((res) => (res.ok ? res.json() : null))
      .then((me) => setUserEmail(me?.data.email ?? null))
      .catch(() => setError("Cannot reach the server on port 4000"));
  }, []);

  const run = async (path, body) => {
    setBusy(true);
    setError("");
    try {
      const data = await post(path, body);
      setDraft(data);
      setFeedback("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  const createDraft = (event) => {
    event.preventDefault();
    run("/agent/draft", { to, prompt });
  };

  const decide = (action) =>
    run("/agent/resume", {
      thread_id: draft.thread_id,
      action,
      subject: draft.subject,
      body: draft.body,
      feedback,
    });

  const startOver = () => {
    setDraft(null);
    setError("");
  };

  const pending = draft?.status === "awaiting_approval";

  return (
    <main className="mx-auto flex w-full max-w-xl flex-col gap-4 p-6">
      <h1 className="text-2xl font-semibold">Email agent</h1>

      {userEmail ? (
        <p>Signed in as {userEmail}</p>
      ) : (
        <a className="underline" href={`${AUTH_URL}/auth/google`}>
          Sign in with Google
        </a>
      )}

      {!draft && (
        <form onSubmit={createDraft} className="flex flex-col gap-3">
          <label>
            Send to
            <input
              type="email"
              required
              value={to}
              onChange={(e) => setTo(e.target.value)}
              placeholder="someone@example.com"
              className={field}
            />
          </label>
          <label>
            What should the email say?
            <textarea
              required
              rows={4}
              maxLength={4000}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="Ask for a meeting on Friday to review the project"
              className={field}
            />
          </label>
          <button disabled={busy || !userEmail} className={`${button} bg-blue-600 text-white`}>
            {busy ? "Writing..." : "Draft email"}
          </button>
        </form>
      )}

      {pending && (
        <section className="flex flex-col gap-3">
          <h2 className="text-lg font-semibold">Review before sending</h2>
          <p>To: {draft.to}</p>
          <label>
            Subject
            <input
              value={draft.subject}
              disabled={busy}
              onChange={(e) => setDraft({ ...draft, subject: e.target.value })}
              className={field}
            />
          </label>
          <label>
            Message
            <textarea
              rows={10}
              value={draft.body}
              disabled={busy}
              onChange={(e) => setDraft({ ...draft, body: e.target.value })}
              className={field}
            />
          </label>

          {draft.error && <p className="text-red-600">{draft.error}</p>}

          <div className="flex gap-3">
            <button
              onClick={() => decide("approve")}
              disabled={busy || !draft.subject.trim() || !draft.body.trim()}
              className={`${button} bg-green-700 text-white`}
            >
              Approve and send
            </button>
            <button onClick={() => decide("reject")} disabled={busy} className={`${button} border border-gray-400`}>
              Reject
            </button>
          </div>

          <div className="flex gap-3">
            <input
              value={feedback}
              disabled={busy}
              maxLength={4000}
              onChange={(e) => setFeedback(e.target.value)}
              placeholder="Ask for a change, e.g. make it shorter"
              className={field}
            />
            <button
              onClick={() => decide("revise")}
              disabled={busy || !feedback.trim()}
              className={`${button} border border-gray-400`}
            >
              Revise
            </button>
          </div>
          {busy && <p>Working...</p>}
        </section>
      )}

      {draft && !pending && (
        <p>{draft.status === "sent" ? `Email sent to ${draft.to}.` : "Cancelled. Nothing was sent."}</p>
      )}

      {draft && (
        <button onClick={startOver} disabled={busy} className="self-start underline">
          Start a new email
        </button>
      )}

      {error && <p className="text-red-600">{error}</p>}
    </main>
  );
}
