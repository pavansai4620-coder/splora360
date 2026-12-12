import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, KeyRound, Layers, Sparkles, Trash2 } from "lucide-react";

import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  ProvenanceBadge,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { toast } from "@/stores/toastStore";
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

  const { data: cannibal } = useQuery({
    queryKey: ["cannibalization", activeProjectId],
    queryFn: () => apiFetch<any>(`/projects/${activeProjectId}/cannibalization`),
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
    onSuccess: () => {
      toast.success("Keywords updated");
      qc.invalidateQueries({ queryKey: ["keywords", activeProjectId] });
    },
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
        description="Choose a project to extract measured on-page keywords and detect keyword cannibalization."
      />
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-ink">Keyword Discovery & Cannibalization</h1>
          <p className="text-xs text-muted mt-1">
            TF-IDF extraction + free autocomplete + automated cannibalization & duplicate clustering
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

      <Tabs defaultValue="keywords">
        <TabsList>
          <TabsTrigger value="keywords">Keywords ({keywords.length})</TabsTrigger>
          <TabsTrigger value="cannibalization">
            <Layers className="w-3.5 h-3.5 inline mr-1" />
            Cannibalization ({cannibal?.cannibalization_groups?.length || 0})
          </TabsTrigger>
        </TabsList>

        <TabsContent value="keywords" className="mt-4">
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
                            {!kw.in_title && !kw.in_h1 && !kw.in_meta && <span className="text-muted">—</span>}
                          </div>
                        </td>
                        <td className="py-2.5 px-4 font-mono text-muted">{kw.search_volume ?? "N/A"}</td>
                        <td className="py-2.5 px-4 font-mono text-muted">{kw.cpc ?? "N/A"}</td>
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
        </TabsContent>

        <TabsContent value="cannibalization" className="mt-4 space-y-5">
          {!cannibal?.has_crawl ? (
            <Card className="p-8 text-center text-xs text-muted">
              Complete a site crawl to detect keyword cannibalization and near-duplicate pages.
            </Card>
          ) : (
            <>
              <div className="space-y-3">
                <h2 className="font-display font-bold text-sm text-ink">
                  Competing Title / H1 / URL Topic Clusters
                </h2>
                {cannibal.cannibalization_groups.length === 0 ? (
                  <Card className="p-6 text-xs text-muted">No competing keyword intent clusters detected.</Card>
                ) : (
                  cannibal.cannibalization_groups.map((grp: any) => (
                    <Card key={grp.topic} className="p-4 space-y-2">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <AlertTriangle className="w-4 h-4 text-warning" />
                          <span className="font-display font-bold text-sm text-ink">“{grp.topic}”</span>
                        </div>
                        <Badge variant="warning">{grp.competing_count} competing pages</Badge>
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
                        {grp.pages.map((p: any) => (
                          <div key={p.page_id} className="p-2.5 rounded-lg bg-surface-muted/70 text-xs">
                            <p className="font-mono text-indigo truncate">{p.path}</p>
                            <p className="text-ink truncate mt-0.5">{p.title || "(No title)"}</p>
                          </div>
                        ))}
                      </div>
                    </Card>
                  ))
                )}
              </div>

              {cannibal.near_duplicates?.length > 0 && (
                <Card className="p-5">
                  <h2 className="font-display font-bold text-sm text-ink mb-3">
                    Near-Duplicate Body Copy (&ge; 78% similarity)
                  </h2>
                  <div className="space-y-2 text-xs">
                    {cannibal.near_duplicates.map((dup: any, idx: number) => (
                      <div key={idx} className="flex items-center justify-between p-2.5 rounded-lg bg-surface-muted">
                        <div className="font-mono truncate">
                          <span className="text-indigo">{dup.path_a}</span> ↔{" "}
                          <span className="text-indigo">{dup.path_b}</span>
                        </div>
                        <Badge variant="error">{dup.similarity}% match</Badge>
                      </div>
                    ))}
                  </div>
                </Card>
              )}
            </>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
