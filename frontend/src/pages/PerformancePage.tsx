import { useQuery } from "@tanstack/react-query";
import { Gauge } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Badge, Card, EmptyState, ProvenanceBadge } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { useUIStore } from "@/stores/uiStore";

export function PerformancePage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);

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
