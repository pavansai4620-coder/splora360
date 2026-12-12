import React, { useState } from "react";
import { Check, Copy } from "lucide-react";

function renderInline(text: string): React.ReactNode[] {
  const parts = text.split(/(\*\*[^*]+\*\*|`[^`]+`)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-ink">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code
          key={idx}
          className="px-1.5 py-0.5 rounded bg-surface border border-border font-mono text-[11px] text-indigo"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function CodeBlock({ code, lang }: { code: string; lang: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="my-2 rounded-lg border border-border bg-bg overflow-hidden">
      <div className="flex items-center justify-between px-3 py-1.5 border-b border-border bg-surface-muted/60 text-[10px] font-mono text-muted">
        <span>{lang || "code"}</span>
        <button
          type="button"
          onClick={() => {
            navigator.clipboard.writeText(code);
            setCopied(true);
            setTimeout(() => setCopied(false), 1500);
          }}
          className="inline-flex items-center gap-1 hover:text-ink"
        >
          {copied ? <Check className="w-3 h-3 text-success" /> : <Copy className="w-3 h-3" />}
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      <pre className="p-3 overflow-x-auto text-[11px] font-mono text-ink leading-relaxed">
        <code>{code}</code>
      </pre>
    </div>
  );
}

export function MarkdownRenderer({ content }: { content: string }) {
  const blocks: React.ReactNode[] = [];
  const lines = content.split("\n");
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    if (line.trim().startsWith("```")) {
      const lang = line.trim().slice(3).trim();
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      blocks.push(<CodeBlock key={`cb-${i}`} code={codeLines.join("\n")} lang={lang} />);
      i++;
      continue;
    }

    if (line.startsWith("### ")) {
      blocks.push(
        <h4 key={i} className="font-display font-bold text-sm text-ink mt-3 mb-1">
          {renderInline(line.slice(4))}
        </h4>
      );
    } else if (line.startsWith("## ")) {
      blocks.push(
        <h3 key={i} className="font-display font-bold text-base text-ink mt-3 mb-1">
          {renderInline(line.slice(3))}
        </h3>
      );
    } else if (line.trim().startsWith("- ") || line.trim().startsWith("* ")) {
      const indent = line.startsWith("  ") ? "ml-4" : "";
      blocks.push(
        <div key={i} className={`flex items-start gap-2 my-0.5 ${indent}`}>
          <span className="text-indigo mt-1 text-[10px]">●</span>
          <span className="leading-relaxed">{renderInline(line.trim().slice(2))}</span>
        </div>
      );
    } else if (/^\d+\.\s/.test(line.trim())) {
      const m = line.trim().match(/^(\d+\.)\s+(.*)$/);
      if (m) {
        blocks.push(
          <div key={i} className="flex items-start gap-2 my-1">
            <span className="font-mono font-semibold text-indigo shrink-0">{m[1]}</span>
            <span className="leading-relaxed">{renderInline(m[2])}</span>
          </div>
        );
      }
    } else if (line.trim() === "") {
      blocks.push(<div key={i} className="h-1.5" />);
    } else {
      blocks.push(
        <p key={i} className="leading-relaxed my-0.5">
          {renderInline(line)}
        </p>
      );
    }
    i++;
  }

  return <div className="text-xs text-ink space-y-0.5">{blocks}</div>;
}
