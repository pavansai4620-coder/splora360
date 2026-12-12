import * as React from "react";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import * as TabsPrimitive from "@radix-ui/react-tabs";
import { AlertCircle, CheckCircle2, Info, Sparkles, X } from "lucide-react";
import { cn } from "@/lib/utils";

/* ---------- Button ---------- */
export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "lavender";
  size?: "sm" | "md" | "lg";
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "primary", size = "md", ...props }, ref) => {
    const variants: Record<string, string> = {
      primary:
        "bg-indigo text-white hover:bg-indigo-hover shadow-sm focus-visible:ring-2 focus-visible:ring-indigo/40",
      secondary:
        "bg-surface text-ink border border-border hover:bg-surface-muted",
      lavender:
        "bg-lavender text-indigo hover:bg-indigo/15 font-semibold",
      ghost: "text-muted hover:text-ink hover:bg-surface-muted",
      danger: "bg-error text-white hover:bg-error/90",
    };
    const sizes: Record<string, string> = {
      sm: "h-8 px-3 text-xs rounded-lg gap-1.5",
      md: "h-9 px-4 text-sm rounded-lg gap-2",
      lg: "h-11 px-5 text-sm rounded-xl gap-2",
    };
    return (
      <button
        ref={ref}
        className={cn(
          "inline-flex items-center justify-center font-medium transition-all duration-150 disabled:opacity-50 disabled:pointer-events-none active:scale-[0.99]",
          variants[variant],
          sizes[size],
          className
        )}
        {...props}
      />
    );
  }
);
Button.displayName = "Button";

/* ---------- Card ---------- */
export function Card({
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "bg-surface border border-border rounded-xl shadow-card",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

/* ---------- Input ---------- */
export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => (
  <input
    ref={ref}
    className={cn(
      "w-full h-9 px-3 rounded-lg border border-border bg-surface text-sm text-ink placeholder:text-muted/70 focus:outline-none focus:ring-2 focus:ring-indigo/25 focus:border-indigo transition",
      className
    )}
    {...props}
  />
));
Input.displayName = "Input";

/* ---------- Badge & Provenance Badge ---------- */
export function Badge({
  variant = "neutral",
  className,
  children,
}: {
  variant?: "neutral" | "indigo" | "success" | "warning" | "error" | "info";
  className?: string;
  children: React.ReactNode;
}) {
  const styles: Record<string, string> = {
    neutral: "bg-surface-muted text-muted border-border",
    indigo: "bg-lavender text-indigo border-indigo/20",
    success: "bg-success/10 text-success border-success/25",
    warning: "bg-warning/10 text-warning border-warning/25",
    error: "bg-error/10 text-error border-error/25",
    info: "bg-info/10 text-info border-info/25",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium border",
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

export function ProvenanceBadge({
  provenance,
}: {
  provenance: "measured" | "estimated" | "partial_import" | "unavailable" | string;
}) {
  if (provenance === "measured" || provenance === "measured_onpage" || provenance === "csv_import" || provenance === "gsc_api") {
    return (
      <Badge variant="success" className="text-[10px] uppercase tracking-wider">
        <CheckCircle2 className="w-2.5 h-2.5" />
        Measured
      </Badge>
    );
  }
  if (provenance === "estimated" || provenance === "estimated_autocomplete") {
    return (
      <Badge variant="indigo" className="text-[10px] uppercase tracking-wider">
        <Sparkles className="w-2.5 h-2.5" />
        Estimated
      </Badge>
    );
  }
  if (provenance === "partial_import" || provenance === "user_import") {
    return (
      <Badge variant="info" className="text-[10px] uppercase tracking-wider">
        <Info className="w-2.5 h-2.5" />
        Partial
      </Badge>
    );
  }
  return (
    <Badge variant="neutral" className="text-[10px] uppercase tracking-wider">
      N/A
    </Badge>
  );
}

/* ---------- Dialog (Radix) ---------- */
export const Dialog = DialogPrimitive.Root;
export const DialogTrigger = DialogPrimitive.Trigger;
export function DialogContent({
  title,
  description,
  children,
  className,
}: {
  title: string;
  description?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <DialogPrimitive.Portal>
      <DialogPrimitive.Overlay className="fixed inset-0 z-50 bg-ink/40 backdrop-blur-[2px]" />
      <DialogPrimitive.Content
        className={cn(
          "fixed left-1/2 top-1/2 z-50 w-[94vw] max-w-lg -translate-x-1/2 -translate-y-1/2 rounded-xl border border-border bg-surface p-6 shadow-elevated focus:outline-none",
          className
        )}
      >
        <div className="flex items-start justify-between gap-4 mb-4">
          <div>
            <DialogPrimitive.Title className="font-display text-lg font-bold text-ink">
              {title}
            </DialogPrimitive.Title>
            {description && (
              <DialogPrimitive.Description className="text-xs text-muted mt-1">
                {description}
              </DialogPrimitive.Description>
            )}
          </div>
          <DialogPrimitive.Close className="rounded-lg p-1 text-muted hover:text-ink hover:bg-surface-muted">
            <X className="w-4 h-4" />
          </DialogPrimitive.Close>
        </div>
        {children}
      </DialogPrimitive.Content>
    </DialogPrimitive.Portal>
  );
}

/* ---------- Tabs (Radix) ---------- */
export const Tabs = TabsPrimitive.Root;
export function TabsList({ className, ...props }: React.ComponentPropsWithoutRef<typeof TabsPrimitive.List>) {
  return (
    <TabsPrimitive.List
      className={cn(
        "inline-flex items-center gap-1 p-1 rounded-xl bg-surface-muted border border-border",
        className
      )}
      {...props}
    />
  );
}
export function TabsTrigger({ className, ...props }: React.ComponentPropsWithoutRef<typeof TabsPrimitive.Trigger>) {
  return (
    <TabsPrimitive.Trigger
      className={cn(
        "px-3 py-1.5 text-xs font-medium rounded-lg text-muted transition data-[state=active]:bg-surface data-[state=active]:text-indigo data-[state=active]:shadow-sm",
        className
      )}
      {...props}
    />
  );
}
export const TabsContent = TabsPrimitive.Content;

/* ---------- Empty / Error / Loading ---------- */
export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: React.ElementType;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <Card className="p-10 text-center flex flex-col items-center justify-center border-dashed">
      <div className="w-12 h-12 rounded-xl bg-lavender text-indigo flex items-center justify-center mb-3">
        <Icon className="w-6 h-6" />
      </div>
      <h3 className="font-display font-semibold text-base text-ink">{title}</h3>
      <p className="text-sm text-muted max-w-md mt-1 mb-5">{description}</p>
      {action}
    </Card>
  );
}

export function ErrorBanner({ message }: { message: string }) {
  return (
    <div className="flex items-center gap-2.5 px-4 py-3 rounded-xl border border-error/30 bg-error/10 text-error text-sm">
      <AlertCircle className="w-4 h-4 shrink-0" />
      <span>{message}</span>
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("animate-pulse rounded-lg bg-surface-muted", className)} />;
}
