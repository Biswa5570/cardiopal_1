import React from "react";
import { cn, formatLabel } from "@/lib/utils";

export function Card({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <div className={cn("rounded-xl border border-slate-200/80 bg-white shadow-sm", className)}>
      {children}
    </div>
  );
}

export function CardHeader({ className, children }: { className?: string; children: React.ReactNode }) {
  return <div className={cn("border-b border-slate-100 px-5 py-3.5", className)}>{children}</div>;
}

export function CardTitle({ className, children }: { className?: string; children: React.ReactNode }) {
  return <h3 className={cn("text-sm font-semibold text-clinical-navy", className)}>{children}</h3>;
}

export function CardContent({ className, children }: { className?: string; children: React.ReactNode }) {
  return <div className={cn("p-5", className)}>{children}</div>;
}

export function Button({
  variant = "primary",
  size = "md",
  className,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "outline" | "danger" | "ghost";
  size?: "sm" | "md" | "lg";
}) {
  const variants: Record<string, string> = {
    primary: "bg-teal-600 text-white hover:bg-teal-700 shadow-sm",
    secondary: "bg-slate-800 text-white hover:bg-slate-900 shadow-sm",
    outline: "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50",
    danger: "bg-red-600 text-white hover:bg-red-700 shadow-sm",
    ghost: "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
  };
  const sizes: Record<string, string> = {
    sm: "h-8 px-3 text-xs",
    md: "h-9 px-4 text-sm",
    lg: "h-10 px-5 text-sm",
  };

  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-1.5 rounded-lg font-medium transition-colors disabled:pointer-events-none disabled:opacity-50",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function PriorityBadge({ priority }: { priority?: string | null }) {
  const styles: Record<string, string> = {
    critical: "bg-red-100 text-red-800 border-red-200",
    high: "bg-amber-100 text-amber-800 border-amber-200",
    medium: "bg-cyan-100 text-cyan-800 border-cyan-200",
    low: "bg-slate-100 text-slate-700 border-slate-200",
  };
  const key = (priority || "medium").toLowerCase();
  return (
    <span className={cn("inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium", styles[key] || styles.medium)}>
      {formatLabel(key)}
    </span>
  );
}

export function StatusBadge({ status }: { status?: string | null }) {
  const styles: Record<string, string> = {
    completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
    approved: "bg-emerald-50 text-emerald-700 border-emerald-200",
    running: "bg-cyan-50 text-cyan-700 border-cyan-200",
    analyzing: "bg-cyan-50 text-cyan-700 border-cyan-200",
    awaiting_review: "bg-amber-50 text-amber-800 border-amber-200",
    pending_review: "bg-amber-50 text-amber-800 border-amber-200",
    requires_review: "bg-amber-50 text-amber-800 border-amber-200",
    data_requested: "bg-amber-50 text-amber-800 border-amber-200",
    pending: "bg-slate-100 text-slate-700 border-slate-200",
    ingested: "bg-slate-100 text-slate-700 border-slate-200",
    waiting: "bg-slate-100 text-slate-600 border-slate-200",
    failed: "bg-red-50 text-red-700 border-red-200",
    rejected: "bg-red-50 text-red-700 border-red-200",
  };
  const key = (status || "pending").toLowerCase();
  return (
    <span className={cn("inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium", styles[key] || styles.pending)}>
      {formatLabel(key)}
    </span>
  );
}

export function ProvenanceBadge({
  kind,
}: {
  kind: "ai" | "ehr" | "reference" | "human" | "simulated";
}) {
  const map = {
    ai: { label: "AI-Generated", cls: "bg-indigo-50 text-indigo-700 border-indigo-200" },
    ehr: { label: "Retrieved EHR", cls: "bg-cyan-50 text-cyan-800 border-cyan-200" },
    reference: { label: "Clinical Reference", cls: "bg-teal-50 text-teal-800 border-teal-200" },
    human: { label: "Human-Entered", cls: "bg-emerald-50 text-emerald-800 border-emerald-200" },
    simulated: { label: "Simulated Action", cls: "bg-amber-50 text-amber-800 border-amber-200" },
  };
  const item = map[kind];
  return (
    <span className={cn("inline-flex items-center rounded border px-1.5 py-0.5 text-[11px] font-medium", item.cls)}>
      {item.label}
    </span>
  );
}

export function LoadingSkeleton({ rows = 4 }: { rows?: number }) {
  return (
    <div className="space-y-3 animate-pulse">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="h-12 rounded-lg bg-slate-200/70" />
      ))}
    </div>
  );
}

export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-8 text-center">
      <p className="text-sm font-semibold text-slate-800">{title}</p>
      <p className="mt-1 text-xs text-slate-500">{description}</p>
    </div>
  );
}
