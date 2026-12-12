import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Gauge, Laptop, Smartphone, Zap } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Badge, Button, Card, EmptyState, Input, ProvenanceBadge } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { toast } from "@/stores/toastStore";
import { useUIStore } from "@/stores/uiStore";

export function PerformancePage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const qc = useQueryClient();
  const [psiUrl, setPsiUrl] = useState("");
  const [strategy, setStrategy] = useState<"mobile" | "desktop">("mobile");

  const { data: overview } = useQuery({
    queryKey: ["project-overview", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/overview`),
    enabled: !!activeProjectId,
  });

  const jobId = overview?.latest_completed_crawl?.id;

  const { data: pages = [] } = useQuery({
    queryKey: ["crawl-pages-perf", jobId],
    queryFn: () => apiFetch<any[]>(`/crawls/${jobId}/pages`),
    enabled: !!jobId,
  });

  const { data: psiHistory = [] } = useQuery({
    queryKey: ["pagespeed-history", activeProjectId],
    queryFn: () => apiFetch<any[]>(`/projects/${activeProjectId}/pagespeed`),
    enabled: !!activeProjectId,
  });

  const runPsiMutation = useMutation({
    mutationFn: () =>
      apiFetch<any>(`/projects/${activeProjectId}/pagespeed`, {
        method: "POST",
        body: JSON.stringify({ target_url: psiUrl.trim() || null, strategy }),
      }),
    onSuccess: () => {
      toast.success("Lighthouse / Core Web Vitals captured");
      qc.invalidateQueries({ queryKey: ["pagespeed-history", activeProjectId] });
    },
    onError: (e: any) => toast.error("PageSpeed Insights failed", e.message),
  });

  if (!jobId) {
    return (
      <EmptyState
        icon={Gauge}
        title="No performance measurements yet"
        description="Run a site crawl to measure TTFB, total response latency, HTML payload weight, HTTP compression, and asset counts."
      />
    );
  }

  const avgTtfb =
    pages.filter((p) => p.ttfb_ms !== null).reduce((acc, p) => acc + p.ttfb_ms, 0) /
      Math.max(1, pages.filter((p) => p.ttfb_ms !== null).length);
  const avgResp =
    pages.filter((p) => p.response_time_ms !== null).reduce((acc, p) => acc + p.response_time_ms, 0) /
      Math.max(1, pages.filter((p) => p.response_time_ms !== null).length);
  const avgKb =
    pages.reduce((acc, p) => acc + p.html_bytes / 1024, 0) / Math.max(1, pages.length);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">Website Performance Analysis</h1>
          <p className="text-xs text-muted mt-1">
            Measured server response timings, payload sizes, compression, and script/CSS footprints
          </p>
        </div>
        <ProvenanceBadge provenance="measured" />
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="p-5">
          <p className="text-xs text-muted">Average TTFB</p>
          <p className="font-display font-bold text-2xl text-ink tabular-nums mt-1">
            {Math.round(avgTtfb)} ms
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-muted">Average Total Latency</p>
          <p className="font-display font-bold text-2xl text-ink tabular-nums mt-1">
            {Math.round(avgResp)} ms
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-muted">Average HTML Payload</p>
          <p className="font-display font-bold text-2xl text-ink tabular-nums mt-1">
            {avgKb.toFixed(1)} KB
          </p>
        </Card>
      </div>

      <Card className="p-5">
        <h2 className="font-display font-bold text-sm text-ink mb-4">
          TTFB vs Total Response Time per Page (ms)
        </h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={pages.slice(0, 15)}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
              <XAxis dataKey="path" tick={{ fontSize: 10, fill: "var(--text-secondary)" }} />
              <YAxis tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
              <Tooltip />
              <Bar dataKey="ttfb_ms" name="TTFB (ms)" fill="#5146D8" radius={[4, 4, 0, 0]} />
              <Bar dataKey="response_time_ms" name="Total (ms)" fill="#8367EE" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {/* Google PageSpeed Insights / Core Web Vitals */}
      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <Zap className="w-4 h-4 text-indigo" />
              <h2 className="font-display font-bold text-sm text-ink">
                Google Core Web Vitals & Lighthouse (PageSpeed Insights API)
              </h2>
            </div>
            <p className="text-xs text-muted mt-0.5">
              Measures real LCP, CLS, INP, FCP, and all 4 Lighthouse scores using Google&apos;s free PageSpeed v5 API.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant={strategy === "mobile" ? "primary" : "secondary"}
              onClick={() => setStrategy("mobile")}
            >
              <Smartphone className="w-3.5 h-3.5" /> Mobile
            </Button>
            <Button
              size="sm"
              variant={strategy === "desktop" ? "primary" : "secondary"}
              onClick={() => setStrategy("desktop")}
            >
              <Laptop className="w-3.5 h-3.5" /> Desktop
            </Button>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-2">
          <Input
            value={psiUrl}
            onChange={(e) => setPsiUrl(e.target.value)}
            placeholder={overview?.project?.base_url || "https://example.com (defaults to homepage)"}
          />
          <Button onClick={() => runPsiMutation.mutate()} disabled={runPsiMutation.isPending}>
            {runPsiMutation.isPending ? "Running Lighthouse..." : "Measure Core Web Vitals"}
          </Button>
        </div>

        {psiHistory.length > 0 && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
              {[
                { label: "Lighthouse Performance", val: psiHistory[0].perf_score },
                { label: "Accessibility", val: psiHistory[0].accessibility_score },
                { label: "Best Practices", val: psiHistory[0].best_practices_score },
                { label: "Lighthouse SEO", val: psiHistory[0].seo_score },
              ].map((m) => (
                <div key={m.label} className="rounded-xl border border-border bg-surface-muted/40 p-3">
                  <p className="text-[11px] text-muted">{m.label}</p>
                  <p className="font-display font-bold text-2xl text-ink tabular-nums mt-0.5">
                    {m.val ?? "N/A"}
                  </p>
                </div>
              ))}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border bg-surface-muted/60 text-muted">
                    <th className="py-2 px-3">URL</th>
                    <th className="py-2 px-3">Strategy</th>
                    <th className="py-2 px-3">LCP</th>
                    <th className="py-2 px-3">CLS</th>
                    <th className="py-2 px-3">INP</th>
                    <th className="py-2 px-3">FCP</th>
                    <th className="py-2 px-3">Perf Score</th>
                  </tr>
                </thead>
                <tbody>
                  {psiHistory.slice(0, 6).map((s: any) => (
                    <tr key={s.id} className="border-b border-border/60 last:border-0">
                      <td className="py-2 px-3 font-mono text-indigo truncate max-w-[200px]">{s.url}</td>
                      <td className="py-2 px-3 uppercase">{s.strategy}</td>
                      <td className="py-2 px-3 font-mono tabular-nums">{s.lcp_ms ? `${Math.round(s.lcp_ms)} ms` : "N/A"}</td>
                      <td className="py-2 px-3 font-mono tabular-nums">{s.cls ?? "N/A"}</td>
                      <td className="py-2 px-3 font-mono tabular-nums">{s.inp_ms ? `${Math.round(s.inp_ms)} ms` : "N/A"}</td>
                      <td className="py-2 px-3 font-mono tabular-nums">{s.fcp_ms ? `${Math.round(s.fcp_ms)} ms` : "N/A"}</td>
                      <td className="py-2 px-3 font-mono font-bold tabular-nums">{s.perf_score ?? "N/A"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Card>

      <Card className="overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-border bg-surface-muted/60 text-muted">
                <th className="py-2.5 px-4">Path</th>
                <th className="py-2.5 px-4">TTFB</th>
                <th className="py-2.5 px-4">Response</th>
                <th className="py-2.5 px-4">HTML Size</th>
                <th className="py-2.5 px-4">Scripts / CSS</th>
                <th className="py-2.5 px-4">Compression</th>
              </tr>
            </thead>
            <tbody>
              {pages.map((p) => (
                <tr key={p.id} className="border-b border-border/60 last:border-0">
                  <td className="py-2.5 px-4 font-mono text-indigo">{p.path}</td>
                  <td className="py-2.5 px-4 font-mono tabular-nums">
                    {p.ttfb_ms !== null ? `${p.ttfb_ms} ms` : "N/A"}
                  </td>
                  <td className="py-2.5 px-4 font-mono tabular-nums">
                    {p.response_time_ms !== null ? `${p.response_time_ms} ms` : "N/A"}
                  </td>
                  <td className="py-2.5 px-4 font-mono tabular-nums">
                    {(p.html_bytes / 1024).toFixed(1)} KB
                  </td>
                  <td className="py-2.5 px-4 font-mono tabular-nums">
                    {p.script_count} JS / {p.stylesheet_count} CSS
                  </td>
                  <td className="py-2.5 px-4">
                    <Badge variant={p.has_compression ? "success" : "warning"}>
                      {p.has_compression ? "gzip/br" : "None"}
                    </Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
