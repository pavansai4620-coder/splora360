import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Swords, Trash2 } from "lucide-react";
import {
  Legend,
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";

import { Badge, Button, Card, EmptyState, ErrorBanner, Input } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { useUIStore } from "@/stores/uiStore";

export function CompetitorsPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const qc = useQueryClient();
  const [url, setUrl] = useState("");
  const [error, setError] = useState<string | null>(null);

  const { data: overview } = useQuery({
    queryKey: ["project-overview", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/overview`),
    enabled: !!activeProjectId,
  });

  const { data: competitors = [] } = useQuery({
    queryKey: ["competitors", activeProjectId],
    queryFn: () => apiFetch<any[]>(`/projects/${activeProjectId}/competitors`),
    enabled: !!activeProjectId,
  });

  const { data: gapMatrix } = useQuery({
    queryKey: ["competitor-gap", activeProjectId, competitors.length],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/competitor-gap`),
    enabled: !!activeProjectId && competitors.length > 0,
  });

  const addComp = useMutation({
    mutationFn: () =>
      apiFetch(`/projects/${activeProjectId}/competitors`, {
        method: "POST",
        body: JSON.stringify({ competitor_url: url, max_pages: 8 }),
      }),
    onSuccess: () => {
      setUrl("");
      setError(null);
      qc.invalidateQueries({ queryKey: ["competitors", activeProjectId] });
    },
    onError: (e: any) => setError(e.message),
  });

  const removeComp = useMutation({
    mutationFn: (id: number) =>
      apiFetch(`/projects/${activeProjectId}/competitors/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["competitors", activeProjectId] }),
  });

  if (!activeProjectId) {
    return (
      <EmptyState
        icon={Swords}
        title="Select a project"
        description="Choose a project to crawl and benchmark competitor websites side by side."
      />
    );
  }

  const mine = overview?.latest_completed_crawl;
  const topComp = competitors.find((c) => c.status === "completed");

  const radarData = [
    { pillar: "Technical", ours: mine?.technical_score ?? 0, comp: topComp?.technical_score ?? 0 },
    { pillar: "Content", ours: mine?.content_score ?? 0, comp: topComp?.content_score ?? 0 },
    { pillar: "Performance", ours: mine?.performance_score ?? 0, comp: topComp?.performance_score ?? 0 },
    { pillar: "Links", ours: mine?.links_score ?? 0, comp: topComp?.links_score ?? 0 },
    { pillar: "Indexability", ours: mine?.indexability_score ?? 0, comp: topComp?.indexability_score ?? 0 },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">Competitor Comparison</h1>
          <p className="text-xs text-muted mt-1">
            Live-crawl competitor domains using the exact same 47-rule Splora360 scoring engine
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Input
            className="w-64"
            placeholder="https://competitor.com"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
          />
          <Button onClick={() => addComp.mutate()} disabled={addComp.isPending || !url}>
            {addComp.isPending ? "Crawling..." : "Analyze Competitor"}
          </Button>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {competitors.length === 0 ? (
        <EmptyState
          icon={Swords}
          title="No competitor benchmarks yet"
          description="Enter a public competitor URL above to run an instant comparative SEO audit."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <Card className="lg:col-span-5 p-5">
            <h2 className="font-display font-bold text-sm text-ink mb-2">
              5-Pillar Radar Benchmark
            </h2>
            <p className="text-xs text-muted mb-3">
              {overview?.project?.domain} vs {topComp?.competitor_domain || "Competitor"}
            </p>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <RadarChart data={radarData}>
                  <PolarGrid stroke="var(--border-subtle)" />
                  <PolarAngleAxis dataKey="pillar" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                  <Radar name="Your Site" dataKey="ours" stroke="#5146D8" fill="#5146D8" fillOpacity={0.28} />
                  {topComp && (
                    <Radar
                      name={topComp.competitor_domain}
                      dataKey="comp"
                      stroke="#10B981"
                      fill="#10B981"
                      fillOpacity={0.22}
                    />
                  )}
                  <Legend />
                  <Tooltip />
                </RadarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="lg:col-span-7 overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border bg-surface-muted/60 text-muted">
                    <th className="py-2.5 px-4">Competitor</th>
                    <th className="py-2.5 px-4">Overall</th>
                    <th className="py-2.5 px-4">Pages</th>
                    <th className="py-2.5 px-4">Avg Words</th>
                    <th className="py-2.5 px-4">Avg Speed</th>
                    <th className="py-2.5 px-4 text-right">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {competitors.map((c) => (
                    <tr key={c.id} className="border-b border-border/60 last:border-0">
                      <td className="py-3 px-4">
                        <p className="font-semibold text-ink">{c.competitor_domain}</p>
                        <Badge variant={c.status === "completed" ? "success" : "error"} className="mt-1">
                          {c.status}
                        </Badge>
                      </td>
                      <td className="py-3 px-4 font-mono font-bold text-indigo tabular-nums">
                        {c.overall_score ?? "—"}
                      </td>
                      <td className="py-3 px-4 font-mono tabular-nums">{c.pages_analyzed}</td>
                      <td className="py-3 px-4 font-mono tabular-nums">{c.avg_word_count ?? "N/A"}</td>
                      <td className="py-3 px-4 font-mono tabular-nums">
                        {c.avg_response_ms !== null ? `${c.avg_response_ms} ms` : "N/A"}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <button
                          type="button"
                          onClick={() => removeComp.mutate(c.id)}
                          className="p-1 text-muted hover:text-error"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {gapMatrix?.ready && (
        <Card className="p-5 space-y-3">
          <div>
            <h2 className="font-display font-bold text-sm text-ink">Multi-Competitor Schema & Tech Gap Matrix</h2>
            <p className="text-xs text-muted mt-0.5">
              JSON-LD Schema.org types detected on competitor pages that are currently missing on your domain
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {gapMatrix.missing_schemas.length === 0 ? (
              <Badge variant="success">Zero Schema.org gaps against crawled competitors</Badge>
            ) : (
              gapMatrix.missing_schemas.map((sc: string) => (
                <Badge key={sc} variant="warning">Missing Schema: {sc}</Badge>
              ))
            )}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
            {gapMatrix.competitor_details.map((cd: any) => (
              <div key={cd.domain} className="rounded-lg border border-border p-3 text-xs space-y-1">
                <p className="font-semibold text-ink">{cd.domain}</p>
                <p className="text-muted">Schemas: {(cd.schema_types || []).join(", ") || "None detected"}</p>
                <p className="text-muted">Tech: {(cd.tech_stack || []).join(", ") || "None detected"}</p>
              </div>
            ))}
          </div>
        </Card>
      )}
    </div>
  );
}
