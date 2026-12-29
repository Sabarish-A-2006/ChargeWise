import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Bot, Send, Sparkles, X } from "lucide-react";
import { apiFetch } from "../../lib/api";
import type { AssistantResponse } from "../../lib/types";
import { Button } from "../ui/Button";

interface ChatMessage {
  role: "user" | "assistant";
  text: string;
  sources?: string[];
  followups?: string[];
}

export function AssistantDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      role: "assistant",
      text: "Ask me about your connected device's real battery health, cycle count, voltage, remaining runtime, overnight habits, or ML model status. Every answer comes strictly from your actual telemetry.",
      followups: [
        "Show my battery health, cycles, and voltage",
        "How much time is remaining?",
        "What is the status of the ML model?",
        "How often am I charging overnight?",
      ],
    },
  ]);

  const ask = async (question: string) => {
    const trimmed = question.trim();
    if (!trimmed || loading) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    setLoading(true);
    try {
      const res = await apiFetch<AssistantResponse>("/api/assistant/ask", {
        method: "POST",
        body: JSON.stringify({ question: trimmed }),
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.answer,
          sources: res.data_sources_used,
          followups: res.suggested_followups,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { role: "assistant", text: err instanceof Error ? err.message : "Could not reach assistant." },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex justify-end">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="absolute inset-0 bg-black/50 backdrop-blur-xs"
            onClick={onClose}
          />
          <motion.aside
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ type: "spring", stiffness: 320, damping: 32 }}
            className="cw-mobile-drawer relative z-10 flex h-full w-full max-w-md flex-col border-l border-[var(--cw-border-strong)] bg-[var(--cw-card)] shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-[var(--cw-border)] px-5 py-4">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--cw-accent-soft)] text-[var(--cw-accent)]">
                  <Sparkles className="h-4 w-4" />
                </div>
                <div>
                  <h3 className="font-display text-sm font-semibold text-[var(--cw-text)]">AI Charging Assistant</h3>
                  <p className="text-[11px] text-[var(--cw-text-secondary)]">Grounded in your ChargeWise telemetry</p>
                </div>
              </div>
              <button
                onClick={onClose}
                className="rounded-lg p-1.5 text-[var(--cw-text-secondary)] hover:bg-[var(--cw-bg-secondary)] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="flex-1 space-y-4 overflow-y-auto p-5">
              {messages.map((m, idx) => (
                <div key={idx} className={m.role === "user" ? "flex justify-end" : "flex flex-col gap-2 items-start"}>
                  <div
                    className={
                      m.role === "user"
                        ? "max-w-[85%] rounded-2xl rounded-br-sm bg-[var(--cw-accent)] px-3.5 py-2.5 text-sm font-medium text-[var(--cw-accent-contrast)]"
                        : "max-w-[92%] rounded-2xl rounded-bl-sm border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)] px-3.5 py-3 text-sm leading-relaxed text-[var(--cw-text)] whitespace-pre-wrap"
                    }
                  >
                    {m.role === "assistant" && (
                      <div className="mb-1 flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--cw-accent-2)]">
                        <Bot className="h-3 w-3" /> Assistant
                      </div>
                    )}
                    {m.text.replace(/\*\*/g, "")}
                  </div>
                  {m.sources && m.sources.length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {m.sources.map((s) => (
                        <span
                          key={s}
                          className="rounded-full bg-[var(--cw-bg-secondary)] px-2 py-0.5 text-[10px] font-mono text-[var(--cw-text-secondary)]"
                        >
                          {s}
                        </span>
                      ))}
                    </div>
                  )}
                  {m.followups && idx === messages.length - 1 && (
                    <div className="mt-1 flex flex-wrap gap-1.5">
                      {m.followups.map((f) => (
                        <button
                          key={f}
                          onClick={() => ask(f)}
                          className="rounded-full border border-[var(--cw-border-strong)] bg-[var(--cw-card)] px-2.5 py-1 text-[11px] text-[var(--cw-text-secondary)] hover:border-[var(--cw-accent)]/50 hover:text-[var(--cw-text)] transition cursor-pointer"
                        >
                          {f}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ))}
              {loading && (
                <div className="flex items-center gap-2 text-xs text-[var(--cw-text-secondary)]">
                  <Sparkles className="h-3.5 w-3.5 animate-pulse text-[var(--cw-accent)]" /> Querying your telemetry...
                </div>
              )}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                ask(input);
              }}
              className="flex items-center gap-2 border-t border-[var(--cw-border)] p-4"
            >
              <input
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Ask about ETA, habits, model metrics..."
                className="h-10 flex-1 rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)] px-3.5 text-sm text-[var(--cw-text)] focus:border-[var(--cw-accent)] focus:outline-none"
              />
              <Button type="submit" size="icon" disabled={!input.trim() || loading}>
                <Send className="h-4 w-4" />
              </Button>
            </form>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
}
