import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatNumber(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "N/A";
  return new Intl.NumberFormat("en-US").format(val);
}

export function formatMs(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "N/A";
  return `${Math.round(val)} ms`;
}

export function scoreColor(score: number | null | undefined): string {
  if (score === null || score === undefined) return "text-muted";
  if (score >= 80) return "text-success";
  if (score >= 55) return "text-warning";
  return "text-error";
}

export function downloadCsvTemplate(filename: string, headers: string): void {
  const blob = new Blob([`${headers}\n`], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
