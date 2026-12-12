import { cn } from "@/lib/utils";

interface SploraLogoProps {
  className?: string;
  showText?: boolean;
  compact?: boolean;
}

export function SploraLogo({ className, showText = true, compact = false }: SploraLogoProps) {
  return (
    <div className={cn("inline-flex items-center gap-2.5 select-none", className)}>
      <svg
        width={compact ? 28 : 34}
        height={compact ? 28 : 34}
        viewBox="0 0 40 40"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        className="shrink-0"
        aria-label="Splora360 Orbital Logo"
      >
        <defs>
          <linearGradient id="sploraGrad" x1="4" y1="4" x2="36" y2="36" gradientUnits="userSpaceOnUse">
            <stop offset="0%" stopColor="#5146D8" />
            <stop offset="100%" stopColor="#8367EE" />
          </linearGradient>
        </defs>
        <rect x="2" y="2" width="36" height="36" rx="10" fill="url(#sploraGrad)" />
        {/* 360 outer orbital arc */}
        <circle
          cx="20"
          cy="20"
          r="11.5"
          stroke="rgba(255,255,255,0.35)"
          strokeWidth="1.5"
          strokeDasharray="48 16"
          strokeLinecap="round"
        />
        {/* Tilted ellipse representing search exploration */}
        <ellipse
          cx="20"
          cy="20"
          rx="12.5"
          ry="5.5"
          transform="rotate(-28 20 20)"
          stroke="#FFFFFF"
          strokeWidth="1.75"
        />
        {/* Core search lens */}
        <circle cx="20" cy="20" r="3.6" fill="#FFFFFF" />
        {/* Orbiting intelligence node */}
        <circle cx="30.5" cy="14" r="2.2" fill="#EDEBFC" />
      </svg>
      {showText && (
        <div className="leading-none">
          <span className="font-display font-bold text-[17px] tracking-tight text-ink">
            Splora<span className="text-indigo">360</span>
          </span>
          {!compact && (
            <p className="text-[10px] font-medium tracking-wide text-muted mt-0.5">
              Search Beyond Limits.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
