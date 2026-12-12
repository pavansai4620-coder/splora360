import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { KeyRound, Sparkles, Trash2 } from "lucide-react";

import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  ProvenanceBadge,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { useUIStore } from "@/stores/uiStore";

export function KeywordsPage() {
  const activeProjectId = useUIStore((s) => s.activeProjectId);
  const qc = useQueryClient();
  const [seeds, setSeeds] = useState("");

  const { data: keywords = [] } = useQuery({
    queryKey: ["keywords", activeProjectId],
    queryFn: () => apiFetch<any[]>(`/projects/${activeProjectId}/keywords`),
    enabled: !!activeProjectId,
  });

  const discover = useMutation({
    mutationFn: () =>
      apiFetch(`/projects/${activeProjectId}/keywords/discover`, {
        method: "POST",
        body: JSON.stringify({
          seed_keywords: seeds
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          include_autocomplete: true,
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["keywords", activeProjectId] }),
  });

  const removeKw = useMutation({
    mutationFn: (id: number) =>
      apiFetch(`/projects/${activeProjectId}/keywords/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["keywords", activeProjectId] }),
  });

  if (!activeProjectId) {
    return (
      <EmptyState
        icon={KeyRound}
        title="Select a project"
        description="Choose a project to extract measured on-page keywords and expand free autocomplete suggestions."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">Keyword Discovery & Research</h1>
          <p className="text-xs text-muted mt-1">
            TF-IDF extraction from crawled pages + free public autocomplete suggestions. Search volume & CPC require paid APIs and are shown honestly as N/A.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Input
            className="w-64"
            placeholder="Seed keywords (comma separated)"
            value={seeds}
            onChange={(e) => setSeeds(e.target.value)}
          />
          <Button onClick={() => discover.mutate()} disabled={discover.isPending}>
            <Sparkles className="w-4 h-4" />
            {discover.isPending ? "Discovering..." : "Discover Keywords"}
          </Button>
        </div>
      </div>

      {keywords.length === 0 ? (
        <EmptyState
          icon={KeyRound}
          title="No keywords discovered yet"
          description="Click Discover Keywords to analyze your latest crawl with TF-IDF and query free public autocomplete suggestions."
          action={<Button onClick={() => discover.mutate()}>Extract Keywords</Button>}
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-surface-muted/60 text-muted">
                  <th className="py-2.5 px-4">Keyword</th>
                  <th className="py-2.5 px-4">Source</th>
                  <th className="py-2.5 px-4">Freq</th>
                  <th className="py-2.5 px-4">TF-IDF</th>
                  <th className="py-2.5 px-4">Placement</th>
                  <th className="py-2.5 px-4">Search Vol</th>
                  <th className="py-2.5 px-4">CPC</th>
                  <th className="py-2.5 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {keywords.map((kw) => (
                  <tr key={kw.id} className="border-b border-border/60 last:border-0">
                    <td className="py-2.5 px-4 font-semibold text-ink">{kw.keyword}</td>
                    <td className="py-2.5 px-4">
                      <ProvenanceBadge provenance={kw.source} />
                    </td>
                    <td className="py-2.5 px-4 font-mono tabular-nums">{kw.frequency}</td>
                    <td className="py-2.5 px-4 font-mono tabular-nums">{kw.tf_idf_score ?? "—"}</td>
                    <td className="py-2.5 px-4">
                      <div className="flex gap-1">
                        {kw.in_title && <Badge variant="indigo">Title</Badge>}
                        {kw.in_h1 && <Badge variant="success">H1</Badge>}
                        {kw.in_meta && <Badge variant="info">Meta</Badge>}
                        {!kw.in_title && !kw.in_h1 && !kw.in_meta && (
                          <span className="text-muted">—</span>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 px-4 font-mono text-muted">
                      {kw.search_volume ?? "N/A"}
                    </td>
                    <td className="py-2.5 px-4 font-mono text-muted">
                      {kw.cpc ?? "N/A"}
                    </td>
                    <td className="py-2.5 px-4 text-right">
                      <button
                        type="button"
                        onClick={() => removeKw.mutate(kw.id)}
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
      )}
    </div>
  );
}
