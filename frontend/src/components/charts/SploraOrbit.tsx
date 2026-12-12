import { useMemo, useState } from "react";
import * as d3 from "d3";
import { motion } from "framer-motion";
import { Activity, Cpu, FileText, Globe, Link2 } from "lucide-react";
import { AnimatedNumber } from "@/components/ui/MotionPrimitives";
import { cn } from "@/lib/utils";

export interface OrbitPillar {
  key: "technical" | "content" | "performance" | "links" | "indexability";
  label: string;
  score: number | null;
  weight: number;
  summary: string;
  color: string;
}

interface SploraOrbitProps {
  overallScore: number | null;
  pillars: {
    technical: number | null;
    content: number | null;
    performance: number | null;
    links: number | null;
    indexability: number | null;
  };
  onSelectPillar?: (key: OrbitPillar["key"]) => void;
}

const PILLAR_META: Omit<OrbitPillar, "score">[] = [
  {
    key: "technical",
    label: "Technical",
    weight: 22,
    summary: "HTTPS, TLS, security headers, mobile viewport & crawl depth",
    color: "#5146D8",
  },
  {
    key: "content",
    label: "Content",
    weight: 25,
    summary: "Title tags, meta descriptions, H1 hierarchy, word count & social tags",
    color: "#8367EE",
  },
  {
    key: "performance",
    label: "Performance",
    weight: 20,
    summary: "TTFB, total latency, payload size, compression & asset counts",
    color: "#0EA5E9",
  },
  {
    key: "links",
    label: "Links & Schema",
    weight: 15,
    summary: "Internal link equity, broken links, image alt text & JSON-LD",
    color: "#10B981",
  },
  {
    key: "indexability",
    label: "Indexability",
    weight: 18,
    summary: "HTTP status codes, canonicals, robots.txt, XML sitemap & directives",
    color: "#F59E0B",
  },
];

const ICONS = {
  technical: Cpu,
  content: FileText,
  performance: Activity,
  links: Link2,
  indexability: Globe,
};

export function SploraOrbit({ overallScore, pillars, onSelectPillar }: SploraOrbitProps) {
  const [selectedKey, setSelectedKey] = useState<OrbitPillar["key"]>("technical");
  const [hoveredKey, setHoveredKey] = useState<OrbitPillar["key"] | null>(null);

  const items: OrbitPillar[] = useMemo(
    () =>
      PILLAR_META.map((m) => ({
        ...m,
        score: pillars[m.key],
      })),
    [pillars]
  );

  const activeKey = hoveredKey || selectedKey;
  const activePillar = items.find((i) => i.key === activeKey) || items[0];

  const size = 290;
  const cx = size / 2;
  const cy = size / 2;
  const innerR = 72;
  const maxOuterR = 122;
  const stepAngle = (2 * Math.PI) / items.length;
  const padAngle = 0.09;

  const arcs = useMemo(() => {
    return items.map((item, idx) => {
      const startAngle = idx * stepAngle - Math.PI / 2 + padAngle / 2;
      const endAngle = (idx + 1) * stepAngle - Math.PI / 2 - padAngle / 2;
      const val = item.score ?? 0;
      const fillOuter = innerR + ((maxOuterR - innerR) * Math.max(12, val)) / 100;

      const trackGen = d3
        .arc<unknown>()
        .innerRadius(innerR)
        .outerRadius(maxOuterR)
        .startAngle(startAngle)
        .endAngle(endAngle)
        .cornerRadius(8);

      const valGen = d3
        .arc<unknown>()
        .innerRadius(innerR)
        .outerRadius(fillOuter)
        .startAngle(startAngle)
        .endAngle(endAngle)
        .cornerRadius(8);

      const midAngle = (startAngle + endAngle) / 2;
      const dotR = maxOuterR + 13;
      const dotX = cx + Math.sin(midAngle) * dotR;
      const dotY = cy - Math.cos(midAngle) * dotR;

      return {
        item,
        trackPath: trackGen({}) || "",
        valPath: valGen({}) || "",
        dotX,
        dotY,
      };
    });
  }, [items]);

  const ActiveIcon = ICONS[activePillar.key];

  return (
    <div className="grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
      <div className="md:col-span-6 flex items-center justify-center relative">
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          className="overflow-visible select-none"
          role="img"
          aria-label="Splora Orbit 5-Pillar SEO Visualization"
        >
          {/* Rotating outer orbital ring */}
          <motion.circle
            cx={cx}
            cy={cy}
            r={maxOuterR + 13}
            fill="none"
            stroke="currentColor"
            className="text-indigo/25"
            strokeWidth={1.2}
            strokeDasharray="6 6"
            animate={{ rotate: 360 }}
            transition={{ repeat: Infinity, duration: 48, ease: "linear" }}
            style={{ originX: `${cx}px`, originY: `${cy}px` }}
          />
          {/* Inner core ring */}
          <circle
            cx={cx}
            cy={cy}
            r={innerR - 9}
            fill="none"
            stroke="currentColor"
            className="text-border"
            strokeWidth={1}
          />

          <g transform={`translate(${cx},${cy})`}>
            {arcs.map(({ item, trackPath, valPath }) => {
              const isActive = item.key === activeKey;
              return (
                <g
                  key={item.key}
                  className="cursor-pointer"
                  onMouseEnter={() => setHoveredKey(item.key)}
                  onMouseLeave={() => setHoveredKey(null)}
                  onClick={() => {
                    setSelectedKey(item.key);
                    onSelectPillar?.(item.key);
                  }}
                >
                  <path
                    d={trackPath}
                    fill="currentColor"
                    className={cn(
                      "transition-colors duration-150",
                      isActive ? "text-lavender" : "text-surface-muted"
                    )}
                  />
                  <motion.path
                    d={valPath}
                    fill={item.color}
                    initial={{ opacity: 0.7 }}
                    animate={{
                      opacity: isActive ? 1 : 0.78,
                      scale: isActive ? 1.03 : 1,
                    }}
                    transition={{ type: "spring", stiffness: 260, damping: 22 }}
                  />
                </g>
              );
            })}
          </g>

          {/* Orbital satellite indicator dots */}
          {arcs.map(({ item, dotX, dotY }) => {
            const isActive = item.key === activeKey;
            return (
              <circle
                key={`dot-${item.key}`}
                cx={dotX}
                cy={dotY}
                r={isActive ? 5 : 3.2}
                fill={isActive ? item.color : "var(--border-subtle)"}
                className="transition-all duration-150 cursor-pointer"
                onMouseEnter={() => setHoveredKey(item.key)}
                onMouseLeave={() => setHoveredKey(null)}
                onClick={() => {
                  setSelectedKey(item.key);
                  onSelectPillar?.(item.key);
                }}
              />
            );
          })}
        </svg>

        {/* Central 360 readout */}
        <div className="absolute inset-0 flex flex-col items-center justify-center pointer-events-none">
          <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-muted">
            Splora Score
          </span>
          <span className="font-display font-extrabold text-3xl text-ink tabular-nums mt-0.5">
            <AnimatedNumber value={overallScore} decimals={1} fallback="—" />
          </span>
          <span className="text-[11px] font-mono text-muted">
            {overallScore !== null && overallScore !== undefined ? "/ 100" : "No crawl"}
          </span>
        </div>
      </div>

      {/* Interactive Segment Breakdown */}
      <div className="md:col-span-6 space-y-2.5">
        <div className="p-3.5 rounded-xl bg-lavender/65 dark:bg-lavender/35 border border-indigo/15">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span
                className="w-7 h-7 rounded-lg flex items-center justify-center text-white"
                style={{ backgroundColor: activePillar.color }}
              >
                <ActiveIcon className="w-4 h-4" />
              </span>
              <div>
                <p className="text-xs font-semibold text-ink">{activePillar.label}</p>
                <p className="text-[11px] text-muted">Weight {activePillar.weight}%</p>
              </div>
            </div>
            <span className="font-mono font-bold text-xl text-ink tabular-nums">
              {activePillar.score !== null ? `${activePillar.score}` : "N/A"}
            </span>
          </div>
          <p className="text-xs text-muted mt-2 leading-relaxed">{activePillar.summary}</p>
        </div>

        <div className="space-y-1.5">
          {items.map((item) => {
            const isActive = item.key === activeKey;
            return (
              <button
                key={item.key}
                type="button"
                onMouseEnter={() => setHoveredKey(item.key)}
                onMouseLeave={() => setHoveredKey(null)}
                onClick={() => {
                  setSelectedKey(item.key);
                  onSelectPillar?.(item.key);
                }}
                className={cn(
                  "w-full flex items-center justify-between px-3 py-2 rounded-lg text-left transition border",
                  isActive
                    ? "bg-surface border-indigo/30 shadow-sm"
                    : "bg-transparent border-transparent hover:bg-surface-muted"
                )}
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <span
                    className="w-2.5 h-2.5 rounded-full shrink-0"
                    style={{ backgroundColor: item.color }}
                  />
                  <span className="text-xs font-medium text-ink truncate">{item.label}</span>
                </div>
                <div className="flex items-center gap-3">
                  <div className="w-20 h-1.5 rounded-full bg-surface-muted overflow-hidden">
                    <div
                      className="h-full rounded-full transition-all duration-300"
                      style={{
                        width: `${item.score ?? 0}%`,
                        backgroundColor: item.color,
                      }}
                    />
                  </div>
                  <span className="font-mono text-xs font-semibold text-ink tabular-nums w-9 text-right">
                    {item.score !== null ? item.score : "N/A"}
                  </span>
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
