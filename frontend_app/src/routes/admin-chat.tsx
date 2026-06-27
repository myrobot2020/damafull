import { createFileRoute } from "@tanstack/react-router";
import { useState, useRef, useEffect } from "react";
import { postDamaQuery, type DamaChunk } from "@/lib/damaApi";
import { Bot, User, ShieldCheck, Zap, Database, CreditCard } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Card } from "@/components/ui/card";
import { ScrollArea } from "@/components/ui/scroll-area";

export const Route = createFileRoute("/admin-chat")({
  component: AdminChatPage,
});

type Message = {
  role: "user" | "bot";
  content: string;
  chunks?: DamaChunk[];
};

function AdminChatPage() {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "bot",
      content: "Platform Governance Agent Engaged. I have access to GCP costs, Sutta processing status, and User metrics. How can I assist your audit today?",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userQuery = input.trim();
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: userQuery }]);
    setLoading(true);

    try {
      const response = await postDamaQuery(userQuery);
      setMessages((prev) => [
        ...prev,
        {
          role: "bot",
          content: response.answer,
          chunks: response.chunks,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "bot",
          content: "Critical failure in platform query: " + (err instanceof Error ? err.message : String(err)),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-screen bg-slate-950 text-slate-100 font-sans">
      {/* Header */}
      <header className="p-4 border-b border-slate-800 flex items-center justify-between bg-slate-900/50 backdrop-blur-md">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-indigo-600 rounded-lg shadow-lg shadow-indigo-500/20">
            <ShieldCheck className="w-6 h-6 text-white" />
          </div>
          <div>
            <h1 className="text-lg font-bold tracking-tight">DAMA Platform Chat</h1>
            <p className="text-xs text-slate-400 font-mono">Governance & Cloud Intelligence</p>
          </div>
        </div>
        <div className="flex gap-4 items-center">
           <div className="flex items-center gap-2 px-3 py-1 bg-slate-800 rounded-full text-xs font-mono">
              <Zap className="w-3 h-3 text-yellow-400" />
              <span>Diamond Tier</span>
           </div>
        </div>
      </header>

      {/* Chat Area */}
      <ScrollArea className="flex-1 p-4" ref={scrollRef}>
        <div className="max-w-3xl mx-auto space-y-6 pb-20">
          {messages.map((m, i) => (
            <div
              key={i}
              className={`flex gap-4 ${m.role === "user" ? "flex-row-reverse" : "flex-row"}`}
            >
              <div className={`p-2 rounded-full h-10 w-10 flex items-center justify-center shrink-0 shadow-md ${
                m.role === "user" ? "bg-indigo-600" : "bg-slate-800 border border-slate-700"
              }`}>
                {m.role === "user" ? <User size={20} /> : <Bot size={20} />}
              </div>
              <div className={`flex flex-col gap-2 max-w-[80%] ${m.role === "user" ? "items-end" : "items-start"}`}>
                <div className={`p-4 rounded-2xl shadow-sm ${
                  m.role === "user"
                    ? "bg-indigo-600 text-white rounded-tr-none"
                    : "bg-slate-900 border border-slate-800 rounded-tl-none text-slate-200"
                }`}>
                  <p className="text-sm leading-relaxed whitespace-pre-wrap">{m.content}</p>
                </div>

                {/* System Stats Visualization (if chunk detected) */}
                {m.chunks?.some(c => c.source === "system_registry") && (
                   <div className="grid grid-cols-2 gap-2 w-full mt-2">
                      <Card className="bg-slate-900/50 border-slate-800 p-3 flex items-center gap-3">
                         <Database className="w-4 h-4 text-emerald-400" />
                         <div>
                            <p className="text-[10px] text-slate-500 uppercase">Registry</p>
                            <p className="text-xs font-bold text-emerald-400">Grounded</p>
                         </div>
                      </Card>
                      <Card className="bg-slate-900/50 border-slate-800 p-3 flex items-center gap-3">
                         <CreditCard className="w-4 h-4 text-amber-400" />
                         <div>
                            <p className="text-[10px] text-slate-500 uppercase">Billing</p>
                            <p className="text-xs font-bold text-amber-400">Projected</p>
                         </div>
                      </Card>
                   </div>
                )}
              </div>
            </div>
          ))}
          {loading && (
            <div className="flex gap-4 animate-pulse">
              <div className="p-2 rounded-full h-10 w-10 bg-slate-800 border border-slate-700 shrink-0" />
              <div className="p-4 rounded-2xl bg-slate-900 border border-slate-800 rounded-tl-none w-32" />
            </div>
          )}
        </div>
      </ScrollArea>

      {/* Input Area */}
      <div className="p-4 border-t border-slate-800 bg-slate-900/80 backdrop-blur-md">
        <form onSubmit={handleSubmit} className="max-w-3xl mx-auto flex gap-3">
          <Input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Query costs, sutta status, or user metrics..."
            className="flex-1 bg-slate-950 border-slate-800 text-slate-100 focus:ring-indigo-500"
          />
          <Button type="submit" disabled={loading} className="bg-indigo-600 hover:bg-indigo-500 shadow-lg shadow-indigo-500/20">
            {loading ? "Analyzing..." : "Query Platform"}
          </Button>
        </form>
        <p className="text-center text-[10px] text-slate-500 mt-4 uppercase tracking-widest font-semibold">
          Secure Administrative Session • DAMA-492316
        </p>
      </div>
    </div>
  );
}
