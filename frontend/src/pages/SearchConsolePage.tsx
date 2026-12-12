import { useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { BarChart3, ExternalLink, FileDown, Upload } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Badge, Button, Card, EmptyState, ErrorBanner, ProvenanceBadge } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { downloadCsvTemplate, formatNumber } from "@/lib/utils";
import { useUIStore } from "@/stores/uiStore";

export function SearchConsolePage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { data: gsc } = useQuery({
    queryKey: ["gsc-summary", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/gsc/summary`),
    enabled: !!activeProjectId,
  });

  const { data: oauth } = useQuery({
    queryKey: ["gsc-oauth", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/gsc/auth-url`),
    enabled: !!activeProjectId,
  });

  const { data: opps } = useQuery({
    queryKey: ["gsc-opportunities", activeProjectId, gsc?.has_data],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/gsc/opportunities`),
    enabled: !!activeProjectId && !!gsc?.has_data,
  });

  const importCsv = useMutation({
    mutationFn: async (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return apiFetch(`/projects/${activeProjectId}/gsc/import-csv`, {
        method: "POST",
        body: fd,
      });
    },
    onSuccess: () => {
      setError(null);
      qc.invalidateQueries({ queryKey: ["gsc-summary", activeProjectId] });
    },
    onError: (e: any) => setError(e.message),
  });

  if (!activeProjectId) {
    return (
      <EmptyState
        icon={BarChart3}
        title="Select a project"
        description="Import Google Search Console CSV exports or connect via free Google OAuth2 credentials."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">Google Search Console</h1>
          <p className="text-xs text-muted mt-1">
            Import authentic GSC Performance CSV exports or connect via Google Search Console OAuth2
          </p>
        </div>

        <div className="flex items-center gap-2">
          <input
            ref={fileRef}
            type="file"
            accept=".csv"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) importCsv.mutate(f);
            }}
          />
          {oauth?.configured && oauth.auth_url && (
            <a href={oauth.auth_url} target="_blank" rel="noreferrer">
              <Button variant="secondary">
                Connect Google OAuth <ExternalLink className="w-3.5 h-3.5" />
              </Button>
            </a>
          )}
          <Button
            variant="secondary"
            onClick={() =>
              downloadCsvTemplate("splora360-gsc-template.csv", "Query,Page,Date,Clicks,Impressions,CTR,Position")
            }
          >
            <FileDown className="w-4 h-4" />
            CSV Template
          </Button>
          <Button onClick={() => fileRef.current?.click()} disabled={importCsv.isPending}>
            <Upload className="w-4 h-4" />
            {importCsv.isPending ? "Importing..." : "Import GSC CSV"}
          </Button>
        </div>
      </div>

      {error && <ErrorBanner message={error} />}

      {!gsc?.has_data ? (
        <EmptyState
          icon={BarChart3}
          title="No Search Console metrics imported"
          description={
            oauth?.message ||
            "Export Queries.csv or Pages.csv from Google Search Console and upload it here for real Clicks, Impressions, CTR, and Average Position analytics."
          }
          action={<Button onClick={() => fileRef.current?.click()}>Upload GSC CSV</Button>}
        />
      ) : (
        <>
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            {[
              { label: "Total Clicks", val: formatNumber(gsc.total_clicks) },
              { label: "Total Impressions", val: formatNumber(gsc.total_impressions) },
              { label: "Average CTR", val: `${gsc.avg_ctr}%` },
              { label: "Average Position", val: `${gsc.avg_position}` },
            ].map((kpi) => (
              <Card key={kpi.label} className="p-4">
                <div className="flex justify-between items-center">
                  <span className="text-xs text-muted">{kpi.label}</span>
                  <ProvenanceBadge provenance="measured" />
                </div>
                <p className="font-display font-bold text-2xl text-ink tabular-nums mt-2">{kpi.val}</p>
              </Card>
            ))}
          </div>

          {gsc.daily_series?.length > 0 && (
            <Card className="p-5">
              <h2 className="font-display font-bold text-sm text-ink mb-4">Clicks & Impressions Trend</h2>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={gsc.daily_series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                    <XAxis dataKey="date" tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                    <YAxis tick={{ fontSize: 11, fill: "var(--text-secondary)" }} />
                    <Tooltip />
                    <Line type="monotone" dataKey="clicks" stroke="#5146D8" strokeWidth={2.2} />
                    <Line type="monotone" dataKey="impressions" stroke="#8367EE" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
          )}

          <Card className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-border bg-surface-muted/60 text-muted">
                    <th className="py-2.5 px-4">Query / Page</th>
                    <th className="py-2.5 px-4">Clicks</th>
                    <th className="py-2.5 px-4">Impressions</th>
                    <th className="py-2.5 px-4">CTR</th>
                    <th className="py-2.5 px-4">Position</th>
                  </tr>
                </thead>
                <tbody>
                  {(gsc.top_queries?.length ? gsc.top_queries : gsc.top_pages).map((row: any) => (
                    <tr key={row.id} className="border-b border-border/60 last:border-0">
                      <td className="py-2.5 px-4 font-medium text-ink">
                        {row.query || row.page || "—"}
                      </td>
                      <td className="py-2.5 px-4 font-mono tabular-nums">{formatNumber(row.clicks)}</td>
                      <td className="py-2.5 px-4 font-mono tabular-nums">{formatNumber(row.impressions)}</td>
                      <td className="py-2.5 px-4 font-mono tabular-nums">{row.ctr}%</td>
                      <td className="py-2.5 px-4 font-mono tabular-nums">{row.position}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          {opps?.has_data && opps.opportunities?.length > 0 && (
            <Card className="overflow-hidden">
              <div className="px-5 py-4 border-b border-border flex items-center justify-between">
                <div>
                  <h2 className="font-display font-bold text-sm text-ink">
                    Striking Distance Click Opportunities (Positions 4–20)
                  </h2>
                  <p className="text-xs text-muted">
                    High-impression keywords closest to breaking top-3 results — prioritize Title/Meta CTR rewrites
                  </p>
                </div>
                <ProvenanceBadge provenance="estimated" />
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-border bg-surface-muted/60 text-muted">
                      <th className="py-2.5 px-4">Query / Page</th>
                      <th className="py-2.5 px-4">Position</th>
                      <th className="py-2.5 px-4">Impressions</th>
                      <th className="py-2.5 px-4">Current CTR</th>
                      <th className="py-2.5 px-4">Est. Click Gain</th>
                    </tr>
                  </thead>
                  <tbody>
                    {opps.opportunities.slice(0, 15).map((o: any, idx: number) => (
                      <tr key={idx} className="border-b border-border/60 last:border-0">
                        <td className="py-2.5 px-4 font-medium text-ink">{o.query}</td>
                        <td className="py-2.5 px-4 font-mono tabular-nums">{o.position}</td>
                        <td className="py-2.5 px-4 font-mono tabular-nums">{formatNumber(o.impressions)}</td>
                        <td className="py-2.5 px-4 font-mono tabular-nums">{o.ctr}%</td>
                        <td className="py-2.5 px-4">
                          <Badge variant="success">+{formatNumber(o.estimated_gain_clicks)} clicks</Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
