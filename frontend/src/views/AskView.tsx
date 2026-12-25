import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import ToolTrace from "../components/ToolTrace";
import type { AskResponse, Health } from "../types";

const SUGGESTIONS = [
  "Did the Oat Drink promotion work?",
  "Any unusual weeks?",
  "Which products are growing fastest?",
  "What kinds of customers do we have?",
  "Repeat rate for Plant-based Mince",
];

export default function AskView({ health }: { health: Health | null }) {
  const [question, setQuestion] = useState("");
  const [answers, setAnswers] = useState<AskResponse[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [useClaude, setUseClaude] = useState(true);
  const input = useRef<HTMLInputElement>(null);
  const llm = !!health?.llm_available;

  useEffect(() => {
    api.askHistory(10).then(setAnswers).catch(() => {});
  }, []);

  const submit = async (q: string) => {
    const text = q.trim();
    if (text.length < 3 || busy) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.ask(text, !(llm && useClaude));
      setAnswers((a) => [r, ...a]);
      setQuestion("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      input.current?.focus();
    }
  };

  return (
    <>
      <section className="lede">
        <p><b>Ask about the products and customers in plain English.</b> Every figure in an answer comes from the same statistics as the dashboard, and you can see each lookup.</p>
        <p className="meta">
          {llm ? `Answers by Claude (${health?.model}) using read-only analytics tools` : "Answers by the built-in question router. Set ANTHROPIC_API_KEY on the backend to use Claude"}
        </p>
      </section>

      <form className="ask" onSubmit={(e) => { e.preventDefault(); void submit(question); }}>
        <label htmlFor="q" className="sr-only">Your question</label>
        <input id="q" ref={input} value={question} onChange={(e) => setQuestion(e.target.value)}
               placeholder="e.g. Did the Greek Yogurt promotion work?" maxLength={500} autoComplete="off" />
        <button className="primary" disabled={busy || question.trim().length < 3}>{busy ? "Asking…" : "Ask"}</button>
      </form>
      <div className="ask-options">
        <div className="chips" aria-label="Example questions">
          {SUGGESTIONS.map((s) => <button key={s} className="chip" onClick={() => void submit(s)} disabled={busy}>{s}</button>)}
        </div>
        {llm && (
          <label className="check">
            <input type="checkbox" checked={useClaude} onChange={(e) => setUseClaude(e.target.checked)} /> Use Claude
          </label>
        )}
      </div>
      {error && <p className="error" role="alert">{error}</p>}

      <ol className="answers" aria-live="polite">
        {answers.map((a) => (
          <li key={a.id} className="answer">
            <p className="q">{a.question}</p>
            <p className="a">{a.answer}</p>
            {a.ungrounded_numbers.length > 0 && (
              <p className="warn" role="note">
                ▲ Check these figures: {a.ungrounded_numbers.join(", ")} {a.ungrounded_numbers.length === 1 ? "doesn't" : "don't"} appear in the data that was looked up.
              </p>
            )}
            <div className="answer-meta">
              <span>{a.mode === "claude" ? `Claude · ${a.model}` : "Question router"}</span>
              <ToolTrace trace={a.trace} />
            </div>
          </li>
        ))}
      </ol>
      {!answers.length && <p className="muted">No questions yet. Try one of the examples.</p>}
    </>
  );
}
