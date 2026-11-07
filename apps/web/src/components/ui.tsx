import type { ReactNode } from "react";
import { statusTone } from "../lib/format";

export function Badge({ status, label }: { status: string; label: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium font-mono ${statusTone(status)}`}
    >
      <span className="w-1.5 h-1.5 rounded-full bg-current opacity-80" />
      {label}
    </span>
  );
}

export function Loading({ text = "Memuat…" }: { text?: string }) {
  return (
    <div className="py-8 flex flex-col items-center justify-center gap-2 text-zinc-400 text-base">
      <div className="w-5 h-5 border-2 border-amber-500/30 border-t-amber-400 rounded-full animate-spin" />
      <p>{text}</p>
    </div>
  );
}

export function ErrorBox({
  message,
  onRetry,
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div className="rounded-xl border border-rose-500/30 bg-rose-950/30 p-4 text-base backdrop-blur">
      <p className="font-medium text-rose-300 flex items-center gap-2">
        <svg
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="2"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="w-5 h-5 shrink-0 text-rose-400"
          aria-hidden="true"
        >
          <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
          <line x1="12" y1="9" x2="12" y2="13" />
          <line x1="12" y1="17" x2="12.01" y2="17" />
        </svg>
        <span>Terjadi kesalahan</span>
      </p>
      <p className="mt-1.5 text-rose-200/90 font-mono text-sm break-words">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 inline-flex items-center justify-center min-h-[44px] rounded-lg bg-rose-600 px-4 py-2 text-sm font-medium text-white hover:bg-rose-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#18181c] transition-colors cursor-pointer"
        >
          Coba lagi
        </button>
      )}
    </div>
  );
}

export function EmptyState({ text }: { text: string }) {
  return (
    <div className="rounded-xl border border-dashed border-[#28282e] bg-[#141417]/60 p-8 text-center text-base text-zinc-400">
      <svg
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.75"
        strokeLinecap="round"
        strokeLinejoin="round"
        className="w-8 h-8 mx-auto mb-2.5 text-zinc-500"
        aria-hidden="true"
      >
        <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" />
      </svg>
      <p>{text}</p>
    </div>
  );
}

export function Section({
  title,
  subtitle,
  actions,
  children,
  variant = "default",
}: {
  title: string;
  subtitle?: string;
  actions?: ReactNode;
  children: ReactNode;
  variant?: "default" | "hero";
}) {
  const isHero = variant === "hero";
  return (
    <section
      className={`rounded-xl border border-[#28282e] bg-[#18181c] shadow-sm ${
        isHero ? "p-6 sm:p-7" : "p-5"
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2
            className={`font-semibold tracking-tight text-white ${
              isHero ? "text-xl sm:text-2xl" : "text-lg"
            }`}
          >
            {title}
          </h2>
          {subtitle && (
            <p className="mt-1 text-sm text-zinc-400">{subtitle}</p>
          )}
        </div>
        {actions}
      </div>
      <div className={isHero ? "mt-5" : "mt-4"}>{children}</div>
    </section>
  );
}

export const inputClass =
  "rounded-lg border border-[#28282e] bg-[#111113] px-3.5 py-2.5 min-h-[44px] text-base text-zinc-100 placeholder:text-zinc-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#18181c] transition-all";

export const buttonPrimary =
  "inline-flex items-center justify-center gap-2 rounded-lg bg-amber-600 px-4 py-2.5 min-h-[44px] text-base font-medium text-white shadow-sm hover:bg-amber-500 active:bg-amber-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#18181c] disabled:opacity-50 transition-all cursor-pointer disabled:cursor-not-allowed";

export const buttonSecondary =
  "inline-flex items-center justify-center gap-2 rounded-lg border border-[#28282e] bg-[#18181c] px-4 py-2.5 min-h-[44px] text-base font-medium text-zinc-200 hover:bg-[#222227] active:bg-[#28282e] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#18181c] disabled:opacity-50 transition-all cursor-pointer disabled:cursor-not-allowed";

export const buttonDanger =
  "inline-flex items-center justify-center gap-2 rounded-lg bg-rose-600 px-4 py-2.5 min-h-[44px] text-base font-medium text-white shadow-sm hover:bg-rose-500 active:bg-rose-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-400 focus-visible:ring-offset-2 focus-visible:ring-offset-[#18181c] disabled:opacity-50 transition-all cursor-pointer disabled:cursor-not-allowed";
