"use client";
import { useEffect, useRef, useState } from "react";
import { CarrierShell } from "@/components/CarrierShell";
import { CityCombobox } from "@/components/CityCombobox";
import { aiApi, ApiError } from "@/lib/api";

type Msg = { role: "user" | "assistant"; content: string };

export default function AdvisorPage() {
  const [messages, setMessages] = useState<Msg[]>([]);
  const [input, setInput] = useState("");
  const [origin, setOrigin] = useState("Fort Worth, TX");
  const [equipment, setEquipment] = useState("Any");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    aiApi
      .advisorHistory()
      .then((d) => setMessages(d.messages || []))
      .catch((err) => setError(err instanceof ApiError ? err.message : "Couldn't load the advisor."));
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send() {
    const text = input.trim();
    if (!text) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", content: text }]);
    setLoading(true);
    setError(null);
    try {
      const res = await aiApi.advisorMessage(text, origin, equipment);
      setMessages(res.messages);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "The advisor didn't respond. Try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <CarrierShell>
      <h1 className="text-2xl font-bold mb-1 font-heading">AI Advisor</h1>
      <p className="text-white/50 text-sm mb-6">
        Ask about lanes, rates, or which loads are worth taking — grounded in true net profitability, not just gross.
      </p>

      <div className="flex gap-3 mb-4">
        <div className="flex-1">
          <CityCombobox value={origin} onChange={setOrigin} placeholder="Your location" />
        </div>
        <select className="input-field w-40" value={equipment} onChange={(e) => setEquipment(e.target.value)}>
          {["Any", "Dry Van", "Reefer", "Flatbed", "Step Deck"].map((eq) => (
            <option key={eq}>{eq}</option>
          ))}
        </select>
      </div>

      <div className="card p-5 h-[50vh] overflow-y-auto flex flex-col gap-3 mb-4">
        {messages.length === 0 && <p className="text-white/40 text-sm">Loading conversation…</p>}
        {messages.map((m, i) => (
          <div key={i} className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap ${
            m.role === "user" ? "bg-amber text-ink-950 self-end" : "bg-ink-800 self-start"
          }`}>
            {m.content}
          </div>
        ))}
        {loading && <div className="text-white/40 text-sm self-start">Thinking…</div>}
        <div ref={bottomRef} />
      </div>

      {error && <div className="card border-red-500/30 p-4 mb-4 text-red-400 text-sm">{error}</div>}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
        className="flex gap-3"
      >
        <input
          className="input-field flex-1"
          placeholder="Ask the advisor…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
        />
        <button className="btn-primary" disabled={loading}>
          Send
        </button>
      </form>
    </CarrierShell>
  );
}
