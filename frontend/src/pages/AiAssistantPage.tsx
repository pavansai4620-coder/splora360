import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { Bot, Copy, FileText, Radar, RefreshCw, Send, Sparkles } from "lucide-react";

import { MarkdownRenderer } from "@/components/ui/MarkdownRenderer";
import { Badge, Button, Card, EmptyState, ErrorBanner, Input, Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { toast } from "@/stores/toastStore";
import { useUIStore } from "@/stores/uiStore";

interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

export function AiAssistantPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const [prompt, setPrompt] = useState("");
  const [selectedModel, setSelectedModel] = useState("");
  const [messages, setMessages] = useState<ChatTurn[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [briefTopic, setBriefTopic] = useState("");
  const [briefResult, setBriefResult] = useState<any | null>(null);
  const [sovInput, setSovInput] = useState("");
  const [sovResult, setSovResult] = useState<any | null>(null);

  const {
    data: status,
    isFetching: checkingStatus,
    refetch: recheckOllama,
  } = useQuery({
    queryKey: ["ollama-status"],
    queryFn: () => apiFetch<any>("/ai/status"),
    staleTime: 0,
    refetchInterval: (q) => (q.state.data?.available ? false : 5000),
  });

  const sendChat = useMutation({
    mutationFn: (text: string) =>
      apiFetch<any>(`/projects/${activeProjectId}/ai/chat`, {
        method: "POST",
        body: JSON.stringify({ prompt: text, model: selectedModel || undefined }),
      }),
    onSuccess: (res) => {
      if (res.error) {
        setError(res.error);
      } else if (res.response) {
        setError(null);
        setMessages((prev) => [...prev, { role: "assistant", content: res.response }]);
      }
    },
    onError: (e: any) => setError(e.message),
  });

  const runQuickFocus = useMutation({
    mutationFn: (focus: string) =>
      apiFetch<any>(`/projects/${activeProjectId}/ai/analyze`, {
        method: "POST",
        body: JSON.stringify({ focus, model: selectedModel || undefined }),
      }),
    onSuccess: (res, focus) => {
      if (res.error) {
        setError(res.error);
      } else if (res.response) {
        setError(null);
        setMessages((prev) => [
          ...prev,
          { role: "user", content: `Run ${focus.replace("_", " ")} analysis` },
          { role: "assistant", content: res.response },
        ]);
      }
    },
  });

  const generateBrief = useMutation({
    mutationFn: () =>
      apiFetch<any>(`/projects/${activeProjectId}/ai/content-brief`, {
        method: "POST",
        body: JSON.stringify({ target_topic: briefTopic.trim() }),
      }),
    onSuccess: (res) => setBriefResult(res),
    onError: (e: any) => setError(e.message),
  });

  const runSov = useMutation({
    mutationFn: () =>
      apiFetch<any>(`/projects/${activeProjectId}/ai/share-of-voice`, {
        method: "POST",
        body: JSON.stringify({
          queries: sovInput
            .split("\n")
            .map((l) => l.trim())
            .filter(Boolean)
            .slice(0, 6),
        }),
      }),
    onSuccess: (res) => setSovResult(res),
    onError: (e: any) => setError(e.message),
  });

  if (!activeProjectId) {
    return (
      <EmptyState
        icon={Bot}
        title="Select a project"
        description="Choose a project to ask Splora360 AI for SEO insights grounded in measured crawl data."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">AI SEO Assistant</h1>
          <p className="text-xs text-muted mt-1">
            Cloud LLM (Gemini/Groq), Local Ollama, or 24/7 Built-in SEO Engine · Grounded strictly in measured crawl findings
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Badge variant={status?.provider === "builtin" ? "indigo" : "success"}>
            {status?.provider === "cloud_llm"
              ? `Cloud LLM Online (${status.default_model})`
              : status?.provider === "ollama"
              ? `Ollama Online (${status.models?.length || 1} models)`
              : "Built-in SEO Engine (24/7 Cloud)"}
          </Badge>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => recheckOllama()}
            disabled={checkingStatus}
            title="Re-check AI provider connection"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${checkingStatus ? "animate-spin" : ""}`} />
            Refresh
          </Button>
          {status?.models?.length > 0 && (
            <select
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="h-9 px-3 rounded-lg border border-border bg-surface text-xs"
            >
              {status.models.map((m: string) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {status?.provider === "builtin" && (
        <Card className="p-4 border-indigo/25 bg-lavender/45 text-xs text-ink">
          <span className="font-semibold text-indigo">24/7 Cloud Mode Active: </span>
          {status?.message}
        </Card>
      )}

      {error && <ErrorBanner message={error} />}

      <Tabs defaultValue="chat" className="space-y-4">
        <TabsList>
          <TabsTrigger value="chat">AI SEO Chat</TabsTrigger>
          <TabsTrigger value="brief">Content Brief Architect</TabsTrigger>
          <TabsTrigger value="sov">AI Share-of-Voice Probe</TabsTrigger>
        </TabsList>

        <TabsContent value="chat" className="space-y-4">
          <div className="flex flex-wrap gap-2">
            {[
              { key: "full_audit", label: "Prioritized Action Plan" },
              { key: "meta_rewrites", label: "Suggest Title & Meta Rewrites" },
              { key: "content_gaps", label: "Content & Keyword Gaps" },
              { key: "technical_fixes", label: "Developer Technical Fixes" },
            ].map((btn) => (
              <Button
                key={btn.key}
                variant="lavender"
                size="sm"
                onClick={() => runQuickFocus.mutate(btn.key)}
                disabled={runQuickFocus.isPending}
              >
                <Sparkles className="w-3.5 h-3.5" />
                {btn.label}
              </Button>
            ))}
          </div>

          <Card className="p-5 space-y-4">
            <div className="min-h-[300px] max-h-[480px] overflow-y-auto space-y-3 pr-1">
              {messages.length === 0 ? (
                <div className="h-64 flex flex-col items-center justify-center text-center text-xs text-muted">
                  <Bot className="w-8 h-8 text-indigo/60 mb-2" />
                  <p>Ask anything about your crawled pages, audit failures, or title optimizations.</p>
                </div>
              ) : (
                messages.map((m, idx) => (
                  <div
                    key={idx}
                    className={`p-4 rounded-xl text-xs leading-relaxed relative group ${
                      m.role === "user"
                        ? "bg-lavender text-ink ml-auto max-w-[80%]"
                        : "bg-surface-muted/75 border border-border text-ink mr-auto max-w-[94%]"
                    }`}
                  >
                    {m.role === "assistant" ? (
                      <>
                        <button
                          type="button"
                          onClick={() => {
                            navigator.clipboard.writeText(m.content);
                            toast.success("Copied AI response");
                          }}
                          className="absolute top-2.5 right-2.5 opacity-0 group-hover:opacity-100 transition p-1.5 rounded-lg bg-surface border border-border text-muted hover:text-ink"
                          title="Copy response"
                        >
                          <Copy className="w-3.5 h-3.5" />
                        </button>
                        <MarkdownRenderer content={m.content} />
                      </>
                    ) : (
                      <span>{m.content}</span>
                    )}
                  </div>
                ))
              )}
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (!prompt.trim()) return;
                const txt = prompt.trim();
                setMessages((prev) => [...prev, { role: "user", content: txt }]);
                setPrompt("");
                sendChat.mutate(txt);
              }}
              className="flex gap-2 pt-2 border-t border-border"
            >
              <Input
                value={prompt}
                onChange={(e) => setPrompt(e.target.value)}
                placeholder="Ask Splora360 AI about titles, broken links, slow pages, or SEO action plan..."
                disabled={sendChat.isPending}
              />
              <Button type="submit" disabled={sendChat.isPending || !prompt.trim()}>
                <Send className="w-4 h-4" />
                {sendChat.isPending ? "Thinking..." : "Send"}
              </Button>
            </form>
          </Card>
        </TabsContent>

        {/* Content Brief Architect */}
        <TabsContent value="brief" className="space-y-4">
          <Card className="p-5 space-y-4">
            <div>
              <h2 className="font-display text-sm font-bold text-ink flex items-center gap-2">
                <FileText className="w-4 h-4 text-indigo" /> Topic Cluster & AEO/GEO Content Brief Architect
              </h2>
              <p className="text-xs text-muted mt-0.5">
                Combines your measured TF-IDF keywords with AI generation to produce SEO Title, Meta, H2/H3 outline, and FAQPage questions.
              </p>
            </div>
            <div className="flex flex-col sm:flex-row gap-2">
              <Input
                value={briefTopic}
                onChange={(e) => setBriefTopic(e.target.value)}
                placeholder="Enter target topic (e.g. Technical SEO Checklist for SaaS)"
              />
              <Button
                onClick={() => generateBrief.mutate()}
                disabled={generateBrief.isPending || briefTopic.trim().length < 2}
              >
                {generateBrief.isPending ? "Generating Brief..." : "Generate Content Brief"}
              </Button>
            </div>
            {briefResult?.response && (
              <div className="rounded-xl border border-border bg-surface-muted/40 p-4 space-y-3">
                <div className="flex items-center justify-between">
                  <Badge variant="indigo">
                    {briefResult.provider} · {briefResult.model}
                  </Badge>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      navigator.clipboard.writeText(briefResult.response);
                      toast.success("Copied Content Brief");
                    }}
                  >
                    <Copy className="w-3.5 h-3.5" /> Copy Brief
                  </Button>
                </div>
                <MarkdownRenderer content={briefResult.response} />
              </div>
            )}
          </Card>
        </TabsContent>

        {/* AI Share-of-Voice Probe */}
        <TabsContent value="sov" className="space-y-4">
          <Card className="p-5 space-y-4">
            <div>
              <h2 className="font-display text-sm font-bold text-ink flex items-center gap-2">
                <Radar className="w-4 h-4 text-indigo" /> AI Share-of-Voice Prompt Monitor
              </h2>
              <p className="text-xs text-muted mt-0.5">
                Tests up to 6 buyer-intent prompts (one per line) against your configured AI model to check whether your brand or domain is cited.
              </p>
            </div>
            <textarea
              rows={4}
              value={sovInput}
              onChange={(e) => setSovInput(e.target.value)}
              placeholder={"Top digital marketing agencies in Chennai\nBest technical SEO audit service\nHow to improve GEO citation score"}
              className="w-full rounded-lg border border-border bg-surface p-3 text-xs text-ink placeholder:text-muted/70 focus:outline-none focus:ring-2 focus:ring-indigo/25"
            />
            <Button
              onClick={() => runSov.mutate()}
              disabled={runSov.isPending || !sovInput.trim()}
            >
              {runSov.isPending ? "Probing Prompts..." : "Run Share-of-Voice Check"}
            </Button>

            {sovResult && (
              <div className="space-y-3 pt-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="indigo">Share of Voice: {sovResult.share_of_voice_pct}%</Badge>
                  <Badge variant="neutral">
                    Cited in {sovResult.cited_count} / {sovResult.queries_tested} prompts
                  </Badge>
                </div>
                <div className="space-y-2">
                  {sovResult.results.map((r: any, idx: number) => (
                    <div key={idx} className="rounded-lg border border-border p-3 text-xs space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-ink">{r.query}</span>
                        <Badge variant={r.cited ? "success" : "warning"}>
                          {r.cited ? "Brand Cited" : "Not Mentioned"}
                        </Badge>
                      </div>
                      <p className="text-muted text-[11px]">{r.excerpt}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
