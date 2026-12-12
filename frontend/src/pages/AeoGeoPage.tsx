import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Bot,
  CheckCircle2,
  Copy,
  Download,
  FileCode2,
  ShieldCheck,
  Sparkles,
  XCircle,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { MarkdownRenderer } from "@/components/ui/MarkdownRenderer";
import {
  AnimatedNumber,
  BentoCard,
  SlideOverDrawer,
} from "@/components/ui/MotionPrimitives";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  ProvenanceBadge,
  Skeleton,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { toast } from "@/stores/toastStore";
import { useUIStore } from "@/stores/uiStore";

interface CheckItem {
  label: string;
  passed: boolean;
  detail: string;
}

export function AeoGeoPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const [selectedPage, setSelectedPage] = useState<any | null>(null);
  const [aiResult, setAiResult] = useState<any | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["project-aeo-geo", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/aeo-geo`),
    enabled: !!activeProjectId,
  });

  const aiOptimizeMutation = useMutation({
    mutationFn: (page: any) =>
      apiFetch<any>(`/crawls/${data.crawl_id}/pages/${page.page_id}/aeo-geo-ai`, {
        method: "POST",
      }),
    onSuccess: (res) => setAiResult(res),
    onError: (e: any) => toast.error("AI optimizer failed", e.message),
  });

  if (!activeProjectId || (!isLoading && !data?.has_crawl)) {
    return (
      <EmptyState
        icon={Sparkles}
        title="Run a site crawl to unlock AEO · SEO · GEO Intelligence"
        description="Splora360 evaluates every crawled page deterministically for Search Engines (SEO), Answer Engines (AEO), Generative AI Citations (GEO), and E-E-A-T trust."
      />
    );
  }

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-28 w-full" />
        <Skeleton className="h-72 w-full" />
      </div>
    );
  }

  const scoreBars = [
    { name: "SEO (Classic)", score: data.seo_score, fill: "#5146D8" },
    { name: "AEO (Answer)", score: data.aeo_score, fill: "#8367EE" },
    { name: "GEO (Generative)", score: data.geo_score, fill: "#0EA5E9" },
    { name: "E-E-A-T Trust", score: data.eeat_score, fill: "#10B981" },
  ];

  const handleCopyLlms = () => {
    navigator.clipboard.writeText(data.llms_txt.recommended_template || "");
    toast.success("Copied /llms.txt template", "Upload this file to your website root (/llms.txt).");
  };

  const handleDownloadLlms = () => {
    const blob = new Blob([data.llms_txt.recommended_template || ""], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "llms.txt";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="font-display text-2xl font-bold text-ink">AEO · SEO · GEO Score</h1>
            <ProvenanceBadge provenance="measured" />
          </div>
          <p className="text-xs text-muted mt-1">
            Deterministic readiness across Classic Search, Featured Snippets / Voice (AEO), AI Search Citations (GEO), and E-E-A-T Trust
          </p>
        </div>
        <div className="flex items-center gap-2 rounded-xl border border-indigo/20 bg-lavender px-4 py-2">
          <span className="text-xs font-medium text-indigo">Combined Visibility Index</span>
          <span className="font-display text-xl font-bold text-indigo tabular-nums">
            <AnimatedNumber value={data.combined_score} decimals={1} />
          </span>
          <span className="text-xs text-indigo/70">/100</span>
        </div>
      </div>

      {/* 4 Score Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {scoreBars.map((item, idx) => (
          <BentoCard key={item.name} delay={idx * 0.05} className="p-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-muted">{item.name}</span>
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: item.fill }}
              />
            </div>
            <div className="mt-2 flex items-baseline gap-1.5">
              <span className="font-display text-3xl font-bold text-ink tabular-nums">
                <AnimatedNumber value={item.score} decimals={1} />
              </span>
              <span className="text-xs text-muted">/100</span>
            </div>
            <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-surface-muted">
              <div
                className="h-full rounded-full transition-all duration-700"
                style={{ width: `${Math.min(100, item.score || 0)}%`, backgroundColor: item.fill }}
              />
            </div>
          </BentoCard>
        ))}
      </div>

      {/* Chart + AI Crawler Access Matrix */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-5 p-5">
          <h2 className="font-display text-sm font-bold text-ink mb-4">
            4-Pillar Visibility Comparison
          </h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={scoreBars}>
                <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                <XAxis dataKey="name" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                <Tooltip />
                <Bar dataKey="score" radius={[6, 6, 0, 0]}>
                  {scoreBars.map((entry) => (
                    <Cell key={entry.name} fill={entry.fill} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-7 p-5">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h2 className="font-display text-sm font-bold text-ink">AI Crawler Access Matrix (robots.txt)</h2>
              <p className="text-xs text-muted">Evaluated live against your domain&apos;s robots.txt directives</p>
            </div>
            <Bot className="w-4 h-4 text-indigo" />
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {Object.entries(data.ai_crawlers || {}).map(([botName, info]: [string, any]) => (
              <div
                key={botName}
                className="flex items-center justify-between rounded-lg border border-border px-3 py-2.5 bg-surface-muted/40"
              >
                <div>
                  <p className="font-mono text-xs font-semibold text-ink">{botName}</p>
                  <p className="text-[11px] text-muted">{info.description}</p>
                </div>
                <Badge variant={info.allowed ? "success" : "error"}>
                  {info.status === "explicitly_allowed"
                    ? "Explicit Allow"
                    : info.allowed
                      ? "Allowed"
                      : "Blocked"}
                </Badge>
              </div>
            ))}
          </div>
        </Card>
      </div>

      {/* Checklist Trio */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        {[
          { title: "AEO Checks (Featured Snippets)", items: data.aeo_checks as CheckItem[], icon: Sparkles },
          { title: "GEO Checks (AI Citations)", items: data.geo_checks as CheckItem[], icon: FileCode2 },
          { title: "E-E-A-T Trust Signals", items: data.eeat_checks as CheckItem[], icon: ShieldCheck },
        ].map((grp) => (
          <Card key={grp.title} className="p-5 space-y-3">
            <div className="flex items-center gap-2">
              <grp.icon className="w-4 h-4 text-indigo" />
              <h3 className="font-display text-sm font-bold text-ink">{grp.title}</h3>
            </div>
            <div className="space-y-2.5">
              {grp.items.map((chk) => (
                <div key={chk.label} className="flex items-start gap-2.5 text-xs">
                  {chk.passed ? (
                    <CheckCircle2 className="w-4 h-4 text-success shrink-0 mt-0.5" />
                  ) : (
                    <XCircle className="w-4 h-4 text-warning shrink-0 mt-0.5" />
                  )}
                  <div>
                    <p className="font-semibold text-ink">{chk.label}</p>
                    <p className="text-muted text-[11px]">{chk.detail}</p>
                  </div>
                </div>
              ))}
            </div>
          </Card>
        ))}
      </div>

      {/* /llms.txt Checker & Auto-Generator */}
      <Card className="p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="font-display text-sm font-bold text-ink">/llms.txt AI Discovery File</h2>
              <Badge variant={data.llms_txt.found ? "success" : "warning"}>
                {data.llms_txt.found ? "Detected on Domain" : "Missing — Template Ready"}
              </Badge>
            </div>
            <p className="text-xs text-muted mt-0.5">
              Auto-generated Markdown directory built from your highest-scoring crawled URLs for ChatGPT, Claude & Perplexity.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button size="sm" variant="secondary" onClick={handleCopyLlms}>
              <Copy className="w-3.5 h-3.5" /> Copy llms.txt
            </Button>
            <Button size="sm" onClick={handleDownloadLlms}>
              <Download className="w-3.5 h-3.5" /> Download llms.txt
            </Button>
          </div>
        </div>
        <pre className="max-h-56 overflow-auto rounded-lg border border-border bg-surface-muted p-3 font-mono text-xs text-ink whitespace-pre-wrap">
          {data.llms_txt.content_preview || data.llms_txt.recommended_template}
        </pre>
      </Card>

      {/* Page-by-Page Readiness Table */}
      <Card className="overflow-hidden">
        <div className="px-5 py-4 border-b border-border flex items-center justify-between">
          <div>
            <h2 className="font-display text-sm font-bold text-ink">Page-by-Page AEO & GEO Readiness</h2>
            <p className="text-xs text-muted">Lowest-readiness pages shown first — click AI Optimize for FAQPage JSON-LD & direct-answer snippets</p>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="bg-surface-muted text-muted border-b border-border">
              <tr>
                <th className="text-left px-4 py-2.5 font-semibold">Page</th>
                <th className="text-right px-4 py-2.5 font-semibold">SEO</th>
                <th className="text-right px-4 py-2.5 font-semibold">AEO</th>
                <th className="text-right px-4 py-2.5 font-semibold">GEO</th>
                <th className="text-right px-4 py-2.5 font-semibold">Questions</th>
                <th className="text-right px-4 py-2.5 font-semibold">Stats</th>
                <th className="text-right px-4 py-2.5 font-semibold">FAQ Schema</th>
                <th className="text-right px-4 py-2.5 font-semibold">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {(data.page_readiness || []).map((row: any) => (
                <tr key={row.page_id} className="hover:bg-surface-muted/40">
                  <td className="px-4 py-2.5 max-w-[260px]">
                    <p className="font-mono font-medium text-ink truncate">{row.path}</p>
                    <p className="text-[11px] text-muted truncate">{row.title || "Untitled"}</p>
                  </td>
                  <td className="px-4 py-2.5 text-right tabular-nums">{row.seo_score ?? "—"}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums font-semibold text-indigo">{row.aeo_score}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums font-semibold text-info">{row.geo_score}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums">{row.question_headings}</td>
                  <td className="px-4 py-2.5 text-right tabular-nums">{row.stats_mentions}</td>
                  <td className="px-4 py-2.5 text-right">
                    <Badge variant={row.has_faq_schema ? "success" : "neutral"}>
                      {row.has_faq_schema ? "Yes" : "No"}
                    </Badge>
                  </td>
                  <td className="px-4 py-2.5 text-right">
                    <Button
                      size="sm"
                      variant="lavender"
                      onClick={() => {
                        setSelectedPage(row);
                        setAiResult(null);
                        aiOptimizeMutation.mutate(row);
                      }}
                    >
                      <Sparkles className="w-3 h-3" /> AI Optimize
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Gemini AEO/GEO Optimizer Drawer */}
      <SlideOverDrawer
        open={!!selectedPage}
        onClose={() => setSelectedPage(null)}
        title={selectedPage ? `AEO & GEO Optimizer — ${selectedPage.path}` : "AEO & GEO Optimizer"}
        subtitle="Generates a 45-word AI citation snippet, question H2s, and copy-paste FAQPage JSON-LD."
      >
        {aiOptimizeMutation.isPending ? (
          <div className="space-y-3">
            <Skeleton className="h-6 w-2/3" />
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-32 w-full" />
          </div>
        ) : aiResult?.error ? (
          <div className="rounded-lg border border-error/30 bg-error/10 p-3 text-xs text-error">
            {aiResult.error}
          </div>
        ) : aiResult?.response ? (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <Badge variant="indigo">
                {aiResult.provider} · {aiResult.model}
              </Badge>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  navigator.clipboard.writeText(aiResult.response);
                  toast.success("Copied AI optimization output");
                }}
              >
                <Copy className="w-3.5 h-3.5" /> Copy
              </Button>
            </div>
            <MarkdownRenderer content={aiResult.response} />
          </div>
        ) : null}
      </SlideOverDrawer>
    </div>
  );
}
