import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { AlertTriangle, ShieldCheck } from "lucide-react";

import { SploraLogo } from "@/components/brand/SploraLogo";
import { SploraOrbit } from "@/components/charts/SploraOrbit";
import { AnimatedNumber } from "@/components/ui/MotionPrimitives";
import { Badge, Card, Skeleton } from "@/components/ui/primitives";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export function ShareReportPage() {
  const { token } = useParams<{ token: string }>();
  const [data, setData] = useState<any | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!token) return;
    fetch(`${API_BASE}/share/${token}`)
      .then(async (res) => {
        if (!res.ok) throw new Error("Share link is invalid or has been revoked.");
        return res.json();
      })
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [token]);

  if (loading) {
    return (
      <div className="max-w-5xl mx-auto p-6 space-y-4">
        <Skeleton className="h-20 w-full" />
        <Skeleton className="h-80 w-full" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-canvas p-6">
        <Card className="max-w-md w-full p-8 text-center space-y-3">
          <AlertTriangle className="w-8 h-8 text-warning mx-auto" />
          <h1 className="font-display text-lg font-bold text-ink">Report Link Unavailable</h1>
          <p className="text-xs text-muted">{error || "Unable to load shared report."}</p>
        </Card>
      </div>
    );
  }

  const accent = data.project.brand_color || "#5146D8";
  const crawl = data.crawl;

  return (
    <div className="min-h-screen bg-canvas py-8 px-4">
      <div className="max-w-5xl mx-auto space-y-6">
        <div
          className="rounded-2xl p-6 text-white shadow-elevated flex flex-wrap items-center justify-between gap-4"
          style={{ background: `linear-gradient(135deg, ${accent}, #171B35)` }}
        >
          <div>
            <p className="text-xs uppercase tracking-wider opacity-80">Shared Client SEO Intelligence Report</p>
            <h1 className="font-display text-2xl font-bold mt-1">{data.project.name}</h1>
            <p className="text-xs opacity-85 font-mono mt-1">{data.project.base_url}</p>
          </div>
          <div className="bg-white/10 backdrop-blur rounded-xl px-4 py-2 flex items-center gap-2">
            <SploraLogo compact showText={false} />
            <span className="text-xs font-semibold">Verified Read-Only Audit</span>
          </div>
        </div>

        {!crawl ? (
          <Card className="p-8 text-center text-sm text-muted">
            No completed crawl data is available for this project yet.
          </Card>
        ) : (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              {[
                { label: "SEO Score", val: crawl.overall_score },
                { label: "AEO (Answer Engine)", val: crawl.aeo_score },
                { label: "GEO (Generative AI)", val: crawl.geo_score },
                { label: "E-E-A-T Trust", val: crawl.eeat_score },
              ].map((s) => (
                <Card key={s.label} className="p-5">
                  <p className="text-xs text-muted">{s.label}</p>
                  <p className="font-display text-3xl font-bold text-ink mt-1 tabular-nums">
                    <AnimatedNumber value={s.val} decimals={1} />
                  </p>
                </Card>
              ))}
            </div>

            <Card className="p-5">
              <SploraOrbit
                overallScore={crawl.overall_score}
                pillars={{
                  technical: crawl.technical_score,
                  content: crawl.content_score,
                  performance: crawl.performance_score,
                  links: crawl.links_score,
                  indexability: crawl.indexability_score,
                }}
              />
            </Card>

            <Card className="p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h2 className="font-display text-sm font-bold text-ink flex items-center gap-2">
                  <ShieldCheck className="w-4 h-4 text-indigo" /> Priority Findings ({data.top_issues.length})
                </h2>
                <Badge variant="neutral">{crawl.pages_crawled} pages crawled</Badge>
              </div>
              <div className="divide-y divide-border">
                {data.top_issues.map((iss: any, idx: number) => (
                  <div key={idx} className="py-2.5 flex items-start justify-between gap-3 text-xs">
                    <div>
                      <p className="font-semibold text-ink">{iss.title}</p>
                      <p className="font-mono text-muted text-[11px]">{iss.affected_url || "Site-wide"}</p>
                    </div>
                    <Badge variant={iss.severity === "critical" || iss.severity === "high" ? "error" : "warning"}>
                      {iss.severity}
                    </Badge>
                  </div>
                ))}
              </div>
            </Card>
          </>
        )}
      </div>
    </div>
  );
}
